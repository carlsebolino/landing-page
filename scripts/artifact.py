"""Inspect an existing Linux deployment ZIP. Never build or modify it."""

import argparse
import hashlib
import json
import re
from email.parser import BytesHeaderParser
from pathlib import Path
from zipfile import ZipFile

from scripts.locks import ROOT, pins
from scripts.secret_scan import scan


def inventory(artifact: Path) -> dict[str, str]:
    packages: dict[str, str] = {}
    with ZipFile(artifact) as archive:
        if archive.testzip() is not None:
            raise SystemExit("Corrupt deployment ZIP")
        for member in archive.infolist():
            if not member.filename.endswith(".dist-info/METADATA"):
                continue
            meta = BytesHeaderParser().parsebytes(archive.read(member))
            name = re.sub(r"[-_.]+", "-", str(meta["Name"]).lower())
            if name in packages:
                raise SystemExit("Duplicate distribution in ZIP")
            packages[name] = str(meta["Version"])
    if packages != pins("linux", "runtime"):
        raise SystemExit(
            "Packaged distribution metadata differs from the Linux runtime lock"
        )
    return packages


def inspect_zip(artifact: Path, build_id: str, output: Path) -> None:
    if artifact.resolve() == output.resolve() or not build_id.strip():
        raise SystemExit("Supply a build ID and a separate SBOM path")
    with artifact.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    scan("dir", artifact.resolve(), "--max-archive-depth=3")
    packages = inventory(artifact)
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": artifact.name,
                "version": build_id,
                "hashes": [{"alg": "SHA-256", "content": digest}],
            }
        },
        "components": [
            {
                "type": "library",
                "name": name,
                "version": version,
                "purl": f"pkg:pypi/{name}@{version}",
            }
            for name, version in sorted(packages.items())
        ],
    }
    with artifact.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise SystemExit("Artifact changed during the scan")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(bom, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(packages)} runtime distributions. SBOM: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--build-id", required=True)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "build" / "runtime.cdx.json"
    )
    args = parser.parse_args()
    inspect_zip(args.zip, args.build_id, args.output)
