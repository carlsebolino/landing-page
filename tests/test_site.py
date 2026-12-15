"""Exercise the shared shell without adding a preview route."""

from pathlib import Path

import pytest
from flask import Flask, render_template, url_for

from app import create_app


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
    assets = [path for path in (static / "assets").rglob("*") if path.is_file()]
    assert len(assets) == 8
    for path in assets:
        with client.get(f"/static/{path.relative_to(static).as_posix()}") as response:
            assert response.status_code == 200
            assert response.content_length == path.stat().st_size
