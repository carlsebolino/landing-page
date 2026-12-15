# Dependency and security checks

Run these commands from the repository root with the project's CPython 3.12 x64
virtual environment active. On Windows use `.\.venv\Scripts\python.exe` in place of
`python` if needed. On Linux use `.venv/bin/python`.

## Install a reviewed environment

```text
python -m scripts.locks install dev
python -m scripts.secret_scan install
python scripts/check.py all
```

The installer uses the matching Windows or Linux file in [locks](../../locks/).
The development lock includes the runtime packages. For a runtime-only build, install
with `python -m scripts.locks install runtime` in a fresh environment. Never install
development tools in the deployment ZIP. Start CI from an empty environment
because pip can reuse already installed versions. The [dev build](../../pipelines/dev.yml)
packages the Linux runtime once. [Main](../../pipelines/main.yml) installs validation
tools separately and retests the pinned ZIP without changing its contents.

The project uses pip's resolver and installation report to keep setup on a single
package manager. These locks target the tested x64 platforms. A different Python ABI
or platform needs its own reviewed resolution. Installation allows only wheels from
PyPI with the saved SHA-256 hashes. For an offline install, set `PIP_NO_INDEX=1`
and point `PIP_FIND_LINKS` to a trusted local wheel directory. Audits require PyPI
advisory data. If the organization chooses a private feed, review the source policy
and regenerate the locks before using it.

## Update a dependency

1. Edit direct runtime requirements in [requirements.txt](../../requirements.txt) or
   developer tools in [requirements-dev.txt](../../requirements-dev.txt).
2. Run `python -m scripts.locks generate` once on Windows and once on Linux.
   Each run resolves the runtime first, then constrains the development environment to
   those versions. Regeneration may change transitive packages. Review the entire diff.
3. Repeat setup and the full check on both systems. Include the declarations and their
   lock changes in the same review. Never regenerate or upgrade during validation.
4. For drift, compare the declarations and lock diffs before regenerating. For a hash
   mismatch, stop and investigate the source and wheel. Never remove hash verification.

`python scripts/check.py dependencies` checks declaration and pin fingerprints,
shared versions, installed development pins and `pip check`. The fingerprints detect
accidental drift. Independent review of the files protects against intentional changes.

## Handle a blocked audit

`python scripts/check.py audit` checks each pinned set with pip-audit. Any known finding
blocks the run unless the exact package, version and advisory have a current exception.
An unavailable scanner, skipped package or incomplete result also blocks validation.

If the audit is incomplete, check access to PyPI and the installed development
lock. Retry `python scripts/check.py audit`. Expect a package count for **both**
sets and exit 0. Rerun `python scripts/check.py all` to confirm the entire sequence.
Keep the failed attempt and retry in the review record. A successful offline
install cannot supply current advisory data.

Prefer a reviewed update to a fixed version. If remediation must wait, propose an entry
in [audit-exceptions.json](../../audit-exceptions.json) with the following fields.

| Field | Required evidence |
| --- | --- |
| `package`, `version`, `id` | Exact normalized lock name, version and pip-audit advisory ID |
| `owner`, `approver` | Remediation owner and a different, independent security reviewer |
| `reason` | Risk, mitigation and reference to the approval and remediation work |
| `expires` | First invalid UTC date, written as YYYY-MM-DD |

Obtain independent approval before accepting an exception. The script checks the record
and expiry. Only protected review can establish who actually approved it. Expired records
block the run even after a fix, so remove them during remediation. No exceptions ship by
default.

## Check source for secrets

`python scripts/check.py secrets` uses [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1).
The installer verifies the pinned archive digest before writing the executable into the
virtual environment. Review both OS checksums before changing the version.

The scan covers locally available Git history and a temporary copy of tracked and
nonignored untracked files. Use a full checkout for complete history. The
[pre-commit hook](setup.md#enable-pre-commit-checks) scans staged files separately.
For a blocked scan, investigate locally with
Gitleaks redaction enabled. Keep values out of tickets and logs. Rotate exposed credentials
through the responsible owner. Test with synthetic markers only.

## Check a release ZIP

```text
python -m scripts.artifact path/to/release.zip --build-id RUN_ID --output build/runtime.cdx.json
```

Use the actual successful build ID. The command scans the existing ZIP with Gitleaks,
matches packaged Python distribution metadata to the Linux runtime lock and writes a
[CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/) inventory with the build ID and
ZIP SHA-256. It leaves the application package unchanged. Use a fresh report path for
each build and publish only after exit code 0. Keep the report outside the ZIP.
The inventory covers Python distributions with retained metadata. It does not establish
the origin of every file or cover the host operating system. Verify the trusted manifest
and test the exact package separately during release.

## Review maintenance signals

`python scripts/check.py maintenance` writes `build/maintenance.json`. Review differences
from current PyPI releases, withdrawn releases, inactive classifiers, last release dates,
runtime constraints, license metadata and direct import mismatches. A newer release alone
is advisory. This command never updates packages.

Check upstream deprecation notices, project activity, dynamic imports, CLI use and
license obligations manually. A release date alone cannot establish abandonment.
Confirm current patch and hosting support against the
[Python support schedule](https://devguide.python.org/versions/). Treat unavailable
lookups and missing license metadata as unresolved. No organization license allowlist
has been supplied.
