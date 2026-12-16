"""Exercise the site through its registered Flask routes."""

from pathlib import Path

import pytest
from flask import Flask, render_template, url_for

from app import create_app
from app.main.content import CHAPTERS, DOMAINS


@pytest.fixture
def app() -> Flask:
    return create_app()


def test_shared_shell(app: Flask) -> None:
    app.config["APP_NAME"] = "Research & Development"
    with app.test_request_context("/"):
        html = render_template("base.html")
        assert html.count(f'href="{url_for("main.index")}"') == 2
        assert html.count('aria-current="page"') == 1
        assert 'aria-current="page">Home</a>' in html
        assert html.count('rel="stylesheet"') == 1
        assert 'href="/static/css/site.css"' in html
        assert "<title>Research &amp; Development</title>" in html
        assert "_runtime" not in html
        assert ".dc.html" not in html
        assert "Signed in" not in html


def test_home_destinations(app: Flask) -> None:
    html = app.test_client().get("/").text
    assert "Sample figures" in html
    assert "Domain interviews are pending." in html
    assert "<script" not in html
    assert "aria-disabled" not in html
    for chapter in CHAPTERS:
        assert f'href="/story?chapter={chapter.number}"' in html
        assert chapter.title in html
    for domain in DOMAINS:
        assert f'href="/voices?domain={domain.slug}"' in html
        assert domain.question in html
    assert 'href="/contribute?type=idea"' in html
    assert 'href="/contribute?type=pov"' in html
    assert html.count('href="/progress"') == 3


@pytest.mark.parametrize(
    ("path", "poster"),
    [
        ("/", "4d10165597fe72e8b18aa32992a7cf17.jpg"),
        ("/story", "a33530ea165c1c00fb0c5717b8c69318.jpg"),
    ],
)
def test_vision_video(app: Flask, path: str, poster: str) -> None:
    with app.test_request_context(path):
        html = render_template("_vision_video.html")
    assert "controls" in html
    assert 'preload="none"' in html
    assert f'poster="/static/assets/images/{poster}"' in html
    assert 'src="/static/assets/video/f007c1f4446717e2f16b8ea8d0a77ad7.mp4"' in html


def test_static_assets(app: Flask) -> None:
    static = Path(app.root_path) / "static"
    client = app.test_client()
    with client.get("/static/css/site.css") as css:
        assert css.status_code == 200
        assert css.mimetype == "text/css"
        assert css.data.count(b"@font-face") == 4
    with client.get("/static/js/site.js") as script:
        assert script.status_code == 200
        assert script.mimetype in {"text/javascript", "application/javascript"}
    assets = [path for path in (static / "assets").rglob("*") if path.is_file()]
    assert len(assets) == 8
    for path in assets:
        with client.get(f"/static/{path.relative_to(static).as_posix()}") as response:
            assert response.status_code == 200
            assert response.content_length == path.stat().st_size


@pytest.mark.parametrize(
    ("path", "key", "default", "label"),
    [
        ("/story", "chapter", "1", "The story"),
        ("/voices", "domain", "finance", "Domain voices"),
        ("/progress", "view", "workstreams", "Progress"),
        ("/contribute", "type", "idea", "Contribute"),
    ],
)
def test_companion(app: Flask, path: str, key: str, default: str, label: str) -> None:
    client = app.test_client()
    response = client.get(path)
    assert response.status_code == 200
    html = response.text
    assert html == client.get(path, query_string={key: default}).text
    assert f'aria-current="page">{label}</a>' in html
    assert html.count('aria-current="page"') == 1
    assert html.count('aria-current="true"') == 1
    assert html.count('href="/"') == 2
    assert html.count('rel="stylesheet"') == 1
    assert html.count("<script") == 1
    assert 'defer src="/static/js/site.js"' in html
    assert "_runtime" not in html and ".dc.html" not in html
    for invalid in ("", "unknown", f"{default}&{key}={default}"):
        assert client.get(f"{path}?{key}={invalid}").status_code == 404
    assert client.post(path).status_code == 405


@pytest.mark.parametrize("number", [1, 2, 3, 4])
def test_chapter(app: Flask, number: int) -> None:
    html = app.test_client().get(f"/story?chapter={number}").text
    chapter = CHAPTERS[number - 1]
    assert f"<h1>{chapter.title}</h1>" in html
    assert f">{chapter.status}</span>" in html
    assert f'href="/voices?domain={chapter.voice}"' in html
    assert f'href="/story?chapter={(number - 2) % 4 + 1}">← Previous' in html
    assert f'href="/story?chapter={number % 4 + 1}">Next' in html
    assert ("<video" in html) == (number == 1)
    assert ("Video unavailable" in html) == (number != 1)


@pytest.mark.parametrize(
    ("domain", "chapter"),
    [("finance", 2), ("manufacturing", 2), ("customer", 3), ("lab-verification", 3)],
)
def test_domain(app: Flask, domain: str, chapter: int) -> None:
    html = app.test_client().get(f"/voices?domain={domain}").text
    assert f'href="/story?chapter={chapter}">Chapter {chapter}</a>' in html
    assert next(d.interview_question for d in DOMAINS if d.slug == domain) in html
    assert "Interview unavailable" in html and "<video" not in html
    assert 'href="/progress">Domain status:' in html


def test_progress_examples(app: Flask) -> None:
    client = app.test_client()
    work = client.get("/progress?view=workstreams").text
    pipeline = client.get("/progress?view=pipeline").text
    for html in (work, pipeline):
        assert "Sample figures" in html
        assert "progress.yml" not in html
        assert 'href="/contribute">Discuss' in html
    assert work.count("<table ") == 3
    assert work.count("<progress ") == 11
    assert 'value="55"' in work
    assert "At risk" in work and "Not started" in work
    assert "Proving value" not in work
    assert "<table " not in pipeline
    assert "Proving value" in pipeline
    assert pipeline.count("[Idea title]") == 2
    assert pipeline.count("[PoV name]") == 3


@pytest.mark.parametrize(
    ("kind", "label"),
    [
        ("idea", "Idea or use case"),
        ("pov", "PoV proposal"),
        ("suggestion", "Suggestion for this site"),
    ],
)
def test_contribute_preview(app: Flask, kind: str, label: str) -> None:
    html = app.test_client().get(f"/contribute?type={kind}").text
    assert f'aria-current="true">{label}</a>' in html
    assert "Preview only" in html
    assert '<button type="button" disabled>Send to the team</button>' in html
    assert "<form" not in html and 'type="submit"' not in html
    assert "Reference #" not in html and "Received" not in html and "email" not in html
    assert html.count("<textarea") == 2
    assert html.count("<input") == 1
    assert html.count("<option>") == len(DOMAINS) + 1
    for domain in DOMAINS:
        assert f"<option>{domain.name}</option>" in html
