"""Exercise packaging offline. The real Linux smoke test runs separately."""

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import pytest

from scripts import git_checks, locks, package

# Original export SHA-256 values recorded at the Phase 11A checkpoint.
ASSETS = {
    "1197aa7386f769dd5d65cde60d2d165c.woff2": "b10ca5615a33f0168b19609f3197cd9847adaa0529789dc47e51e018902e2c9f",
    "21fdcc40cb6fbae2e1373f9d412e1264.png": "70761f4b5366178046963d5313ccb7b4fd75e7dfed87e70ca7e9048826119ca6",
    "4d10165597fe72e8b18aa32992a7cf17.jpg": "5fe1da3610133c6766297d7a3cf063618980e650b0eea903439ce4603512a648",
    "58483fa866a835a58217263d2c52f290.woff2": "fe057fca44c4bcb11b72649b2f677a9e1685df914eca1abcfedb2d211818ee58",
    "5dfac36e81cfed0aeea083ebc00c0333.woff2": "91c240b8a4b1f37b367b4faca09f21cbf0328db31375b1ce2f75dbe938752830",
    "a33530ea165c1c00fb0c5717b8c69318.jpg": "6c49691fccaa4aa14f693a42cb0e17dd11ec0a95c69719e10bd8444833351455",
    "cf219d2999db756e1013be51cf666643.woff2": "fba23f82076e621e3dfa9080662029789199dccf5ceb3e576e047a967a5ec9c9",
    "f007c1f4446717e2f16b8ea8d0a77ad7.mp4": "54b62aaa4b36cf4ee317cba329d8384467f9ef33bf3d8ded2de343fc0ad9cb98",
}


@pytest.fixture
def checkout() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as local:
        for key in list(os.environ):
            if key.startswith("GIT_"):
                local.delenv(key)
        local.chdir(folder)
        git_checks.git("init", "-q")
        git_checks.git("config", "core.autocrlf", "false")
        shutil.copytree(
            locks.ROOT / "app", "app", ignore=shutil.ignore_patterns("__pycache__")
        )
        for name in (
            "main.py",
            "config.py",
            "requirements.txt",
            "locks/linux-runtime.txt",
        ):
            dest = Path(name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(locks.ROOT / name, dest)
        Path("app/templates/nested").mkdir()
        Path("app/templates/nested/help.html").write_bytes(b"Help")
        Path("app/static/assets/images/new #1.svg").write_bytes(b"<svg/>")
        Path("app/main/extra.py").write_bytes(b"value = 1\n")
        Path(".gitignore").write_bytes(b"ignored.*\n__pycache__/\n")
        for extra in (
            "index.html",
            "Story.dc.html",
            "_runtime/react.js",
            "assets/logo.png",
            "FrontEnd/README.md",
            "screenshots/home.png",
        ):
            Path(extra).parent.mkdir(exist_ok=True)
            Path(extra).touch()
        git_checks.git("add", ".")
        local.setattr(locks, "ROOT", Path(folder))
        yield Path(folder)


def fake_install(*args: str) -> None:
    assert {"--require-hashes", "--ignore-installed", "--no-compile"} <= set(args)
    assert args[args.index("-r") + 1] == str(locks.lock_path("linux", "runtime"))
    target = Path(args[args.index("--target") + 1])
    assert not target.exists()
    for name, version in locks.pins("linux", "runtime").items():
        info = target / f"{name}-{version}.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_text(f"Name: {name}\nVersion: {version}\n")
        (info / "RECORD").write_text(f"{info.name}/METADATA,,\n{info.name}/RECORD,,\n")
    (target / "bin").mkdir()
    (target / "bin/gunicorn").write_text("local launcher")


@pytest.fixture
def archive(checkout: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setattr(locks, "pip", fake_install)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "build" / "sample.zip"
        package.build(path, "local-7a")
        yield path


def test_extracts_only_runtime_and_app_at_zip_root(archive: Path) -> None:
    original = archive.read_bytes()

    def inspect(site: Path) -> None:
        assert {entry.name for entry in site.iterdir()} == {
            "app",
            "main.py",
            "config.py",
            "build-id.txt",
            ".python_packages",
        }
        assert (site / "app/main/routes.py").is_file()
        assert (site / "app/main/extra.py").is_file()
        assert (site / "app/templates/nested/help.html").read_bytes() == b"Help"
        assert (site / "app/static/assets/images/new #1.svg").read_bytes() == b"<svg/>"
        assert (site / "app/static/403.html").is_file()
        assert (site / "app/templates/base.html").is_file()
        for template in (
            "home",
            "story",
            "voices",
            "progress",
            "contribute",
            "_missing_video",
        ):
            assert (site / f"app/templates/{template}.html").is_file()
        assert (site / "app/static/css/site.css").is_file()
        assert (site / "app/static/js/site.js").is_file()
        digests = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (site / "app/static/assets").rglob("*")
            if path.is_file()
        }
        assert ASSETS.items() <= digests.items()
        assert not (site / package.PACKAGES / "bin").exists()
        assert (site / "build-id.txt").read_text() == "local-7a\n"

    with (
        patch.object(package, "smoke_test", side_effect=inspect) as smoke,
        patch.object(locks, "pip") as pip,
    ):
        package.verify(archive, "local-7a")
        smoke.assert_called_once()
        pip.assert_not_called()
    with pytest.raises(FileExistsError):
        package.build(archive, "another")
    assert archive.read_bytes() == original


def test_wrong_marker_rejected_before_launch(archive: Path) -> None:
    with patch.object(package, "smoke_test") as smoke:
        with pytest.raises(SystemExit, match="build marker"):
            package.verify(archive, "different")
        smoke.assert_not_called()


def test_extra_distribution_rejected_before_launch(archive: Path) -> None:
    with ZipFile(archive, "a") as changed:
        changed.writestr("dev-1.dist-info/METADATA", "Name: dev\nVersion: 1\n")
    with patch.object(package, "smoke_test") as smoke:
        with pytest.raises(SystemExit, match="runtime lock"):
            package.verify(archive, "local-7a")
        smoke.assert_not_called()


def test_metadata_alone_cannot_use_developer_install(
    archive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONPATH", str(locks.ROOT))
    with pytest.raises(subprocess.CalledProcessError):
        package.verify(archive, "local-7a")


@pytest.mark.parametrize(
    "system, marker", [("windows", "local-7a"), ("linux", "id\ninvalid")]
)
def test_rejects_unsupported_build(
    system: str, marker: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(locks, "system", lambda: system)
    monkeypatch.setattr(
        sys, "argv", ["package", "build", "sample.zip", "--build-id", marker]
    )
    with patch.object(package, "build") as build, pytest.raises(SystemExit) as error:
        package.main()
    assert error.value.code == 2
    build.assert_not_called()


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("missing", "Missing startup"),
        ("untracked", "Untracked"),
        ("ignored", "ignored"),
        ("hidden", "Unsafe application"),
        ("symlink", "regular tracked"),
        ("modified", "differ from the index"),
    ],
)
def test_bad_input_stops_before_install(
    checkout: Path, case: str, message: str
) -> None:
    name = "app/templates/base.html"
    if case == "missing":
        git_checks.git("rm", "-q", "-f", "main.py")
    elif case == "untracked":
        git_checks.git("rm", "--cached", "-q", "-f", name)
    elif case == "ignored":
        Path("app/static/css/ignored.css").touch()
    elif case == "hidden":
        Path("app/static/.env").touch()
        git_checks.git("add", "app")
    elif case == "symlink":
        oid = git_checks.git("rev-parse", ":" + name).decode().strip()
        git_checks.git("update-index", "--cacheinfo", "120000", oid, name)
    else:
        Path(name).write_bytes(b"changed")
    output = checkout / "bad.zip"
    with (
        patch.object(locks, "pip") as install,
        pytest.raises(SystemExit, match=message),
    ):
        package.build(output, "test")
    install.assert_not_called()
    assert not output.exists()


@pytest.mark.parametrize(
    "case", ["missing", "changed", "symlink", "duplicate", "extra", "runtime"]
)
def test_rejects_invalid_zip_before_extraction(archive: Path, case: str) -> None:
    path = archive.with_name("invalid.zip")
    target = "app/static/css/site.css"
    with ZipFile(archive) as src, ZipFile(path, "x") as dst:
        for item in src.infolist():
            if item.filename != target:
                dst.writestr(item.filename, src.read(item))
        if case != "missing":
            info = ZipInfo(target)
            if case == "symlink":
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
            dst.writestr(info, b"changed" if case == "changed" else src.read(target))
        if case == "duplicate":
            with pytest.warns(UserWarning, match="Duplicate name"):
                dst.writestr(target, b"duplicate")
        if case == "extra":
            dst.writestr("app/static/_runtime/support.js", b"unexpected")
        if case == "runtime":
            dst.writestr(package.PACKAGES.as_posix() + "/extra.py", b"unexpected")
    with (
        patch.object(ZipFile, "extractall") as extract,
        pytest.raises(SystemExit, match="ZIP entry"),
    ):
        package.verify(path, "local-7a")
    extract.assert_not_called()
