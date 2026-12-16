import re
from collections.abc import Mapping
from pathlib import Path

from flask import abort, current_app, render_template, request

from app.main import bp
from app.main.content import (
    CHAPTERS,
    CONTRIBUTIONS,
    DOMAINS,
    OUTCOMES,
    PIPELINE,
    PROGRESS_SUMMARY,
    PROGRESS_VIEWS,
    RECENT_EXAMPLES,
    REVIEW_STEPS,
    WORKSTREAMS,
)


def selection[T](parameter: str, options: Mapping[str, T]) -> T:
    """Use the first option only when the selection is omitted."""
    values = request.args.getlist(parameter)
    if not values:
        return next(iter(options.values()))
    if len(values) != 1 or values[0] not in options:
        abort(404)
    return options[values[0]]


@bp.get("/")
def index() -> str:
    return render_template(
        "home.html",
        chapters=CHAPTERS,
        domains=DOMAINS,
        outcomes=OUTCOMES,
        progress=PROGRESS_SUMMARY,
    )


@bp.get("/story")
def story() -> str:
    current = selection("chapter", {str(c.number): c for c in CHAPTERS})
    index = CHAPTERS.index(current)
    return render_template(
        "story.html",
        chapters=CHAPTERS,
        current=current,
        previous=CHAPTERS[index - 1],
        following=CHAPTERS[(index + 1) % len(CHAPTERS)],
        voice=next(domain for domain in DOMAINS if domain.slug == current.voice),
    )


@bp.get("/voices")
def voices() -> str:
    current = selection("domain", {domain.slug: domain for domain in DOMAINS})
    return render_template("voices.html", domains=DOMAINS, current=current)


@bp.get("/progress")
def progress() -> str:
    return render_template(
        "progress.html",
        views=PROGRESS_VIEWS,
        current=selection("view", PROGRESS_VIEWS),
        groups=WORKSTREAMS,
        stages=PIPELINE,
    )


@bp.get("/contribute")
def contribute() -> str:
    return render_template(
        "contribute.html",
        choices=CONTRIBUTIONS,
        steps=REVIEW_STEPS,
        examples=RECENT_EXAMPLES,
        current=selection("type", CONTRIBUTIONS),
        domains=DOMAINS,
    )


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
