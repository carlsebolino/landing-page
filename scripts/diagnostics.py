"""Shared CI diagnostics. Only reviewed labels and reasons may reach the agent."""

import json
import socket
import ssl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPException

from scripts import validate_main_pr

SAFE_FIELDS = frozenset(
    [
        "results",
        "pullRequestId",
        "status",
        "mergeStatus",
        "targetRefName",
        "repository",
        "id",
        "lastMergeCommit",
        "commitId",
        "completionOptions",
        "mergeStrategy",
        "reviewers",
        "configuration",
        "isEnabled",
        "isBlocking",
        "type",
        "settings",
        "scope",
        "BUILD_SOURCEVERSION",
        "BUILD_REASON",
        "BUILD_SOURCEBRANCH",
        "BUILD_REPOSITORY_PROVIDER",
        "SYSTEM_JOBATTEMPT",
        "SYSTEM_STAGEATTEMPT",
        "BUILD_BUILDID",
        "DEV_DEFINITION_ID",
        "AGENT_TEMPDIRECTORY",
        "DEV_RUN",
        "REVIEWED_BUILD",
        "TRIGGER_ALIAS",
        "TRIGGER_DEFINITION",
        "TRIGGER_RUN",
        "TRIGGER_BRANCH",
        "TRIGGER_COMMIT",
        "STAGING_RUN",
        "STAGING_DEFINITION_ID",
        "PROMOTION_DEFINITION_ID",
        "ENVIRONMENT_ID",
        "STAGING_ENVIRONMENT_ID",
        "PRODUCTION_ENVIRONMENT_ID",
        "EVIDENCE_TTL_SECONDS",
        "APP_RESOURCE_GROUP",
        "APP_SERVICE_NAME",
        "STAGING_HOST",
        "PRODUCTION_HOST",
        "SYSTEM_DEFINITIONID",
        "SYSTEM_TEAMPROJECTID",
        "BUILD_REPOSITORY_ID",
        "BUILD_ARTIFACTSTAGINGDIRECTORY",
        "VALIDATOR_ORGANIZATION",
        "VALIDATOR_PROJECT_ID",
        "VALIDATOR_REPOSITORY_ID",
        "TTK_MAINTAINERS_ID",
        "SYSTEM_ACCESSTOKEN",
    ]
)


class CheckFailure(ValueError):
    """A reviewed reason. Never pass runtime strings, paths or response data."""


class VerificationError(ValueError):
    """A safe message that already identifies the failing operation."""


def failure_reason(error: Exception) -> str:
    # Never format raw exceptions, response data, URLs or arbitrary missing keys.
    if isinstance(error, CheckFailure):
        return str(error)
    if isinstance(error, validate_main_pr.LookupStatusError):
        return f"HTTP {error.status:d}"
    if isinstance(error, KeyError):
        key = error.args[0] if error.args else None
        if isinstance(key, str) and key in SAFE_FIELDS:
            return f"missing {key}"
        return "missing required field"
    if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError)):
        return "invalid response encoding or JSON"
    if isinstance(error, (TypeError, ValueError, OverflowError, RecursionError)):
        return "invalid metadata"
    return io_reason(error)


def io_reason(error: Exception) -> str:
    if isinstance(error, socket.gaierror):
        return "DNS lookup failed"
    if isinstance(error, ssl.SSLError):
        return "TLS connection failed"
    if isinstance(error, FileNotFoundError):
        return "required file missing"
    if isinstance(error, PermissionError):
        return "permission denied"
    if isinstance(error, subprocess.TimeoutExpired):
        return "command timed out"
    if isinstance(error, subprocess.CalledProcessError):
        return f"command exited with code {error.returncode:d}"
    if isinstance(error, TimeoutError):
        return "request timed out"
    if isinstance(error, subprocess.SubprocessError):
        return "subprocess failed"
    if isinstance(error, (OSError, HTTPException)):
        return "connection or I/O failure"
    return "unexpected tool failure"


@contextmanager
def diagnose(step: str, *, redact_exit: bool = False) -> Iterator[None]:
    try:
        yield
    except VerificationError:
        raise
    except SystemExit:
        if not redact_exit:
            raise
        raise VerificationError(f"{step} failed (tool rejected input).") from None
    except Exception as exc:  # noqa: BLE001 - redact even unexpected failures at the CLI boundary
        raise VerificationError(f"{step} failed ({failure_reason(exc)}).") from None
