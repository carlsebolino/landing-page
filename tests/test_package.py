"""Exercise packaging offline. The real Linux smoke test runs separately."""

import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest

from scripts import locks, package


def fake_install(*args: str) -> None:
    assert {"--require-hashes", "--ignore-installed", "--no-compile"} <= set(args)
    assert args[args.index("-r") + 1] == str(locks.lock_path("linux", "runtime"))
    target = Path(args[args.index("--target") + 1])
    assert not target.exists()
    for name, version in locks.pins("linux", "runtime").items():
        info = target / f"{name}-{version}.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_text(f"Name: {name}\nVersion: {version}\n")
    (target / "bin").mkdir()
    (target / "bin/gunicorn").write_text("local launcher")


@pytest.fixture
def archive(monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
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
        assert all(
            path.suffix == ".py" for path in (site / "app").rglob("*") if path.is_file()
        )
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
