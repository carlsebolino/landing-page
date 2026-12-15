import re
from pathlib import Path

from flask import current_app

from app.main import bp


@bp.get("/")
def index() -> dict[str, str]:
    return {"name": current_app.config["APP_NAME"]}


@bp.get("/healthz")
def health() -> tuple[dict[str, str], int, dict[str, str]]:
    """Report only the immutable package marker, never runtime configuration."""
    headers = {"Cache-Control": "no-store"}
    marker = Path(current_app.root_path).parent / "build-id.txt"
    try:
        value = marker.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        value = ""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        return {"status": "unavailable"}, 503, headers
    return {"build": value}, 200, headers
