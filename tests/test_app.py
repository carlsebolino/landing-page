"""Check the Flask application without starting a network server."""

import tempfile
from pathlib import Path

import pytest
from flask import Flask
from werkzeug.test import Client

from app import create_app
from config import Config


class TestingConfig(Config):
    TESTING = True
    APP_NAME = "Isolated test application"


@pytest.fixture
def app() -> Flask:
    return create_app(TestingConfig)


def test_factory_registers_blueprints(app: Flask) -> None:
    assert app.testing
    assert "main" in app.blueprints
    assert "errors" in app.blueprints
    assert "main.index" in app.view_functions


def test_root_uses_configured_name(app: Flask) -> None:
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert f"<title>{TestingConfig.APP_NAME}</title>" in response.text
    assert '<main data-page="home">' in response.text


def test_factory_isolates_configuration(app: Flask) -> None:
    app.config["APP_NAME"] = "Changed in one instance"
    other = create_app()
    assert not other.testing
    assert other.config["APP_NAME"] == Config.APP_NAME


def test_missing_name_prevents_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(Config, "APP_NAME")
    with pytest.raises(ValueError, match="APP_NAME"):
        create_app()


@pytest.mark.parametrize("invalid_name", ["", "  ", 42])
def test_invalid_name_prevents_startup(
    monkeypatch: pytest.MonkeyPatch, invalid_name: object
) -> None:
    monkeypatch.setattr(Config, "APP_NAME", invalid_name)
    with pytest.raises(ValueError, match="APP_NAME"):
        create_app()


def test_wsgi_entry_point() -> None:
    from main import app as application

    response = Client(application).get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert f"<title>{Config.APP_NAME}</title>" in response.text
    assert '<main data-page="home">' in response.text


def test_health_only_exposes_a_valid_packaged_marker(app: Flask) -> None:
    with tempfile.TemporaryDirectory() as directory:
        app.root_path = str(Path(directory) / "app")
        Path(app.root_path).mkdir()
        marker = Path(directory) / "build-id.txt"
        client = app.test_client()
        unavailable = client.get("/healthz")
        assert unavailable.status_code == 503
        assert unavailable.get_json() == {"status": "unavailable"}
        assert unavailable.cache_control.no_store
        marker.write_text("bad marker")
        assert client.get("/healthz").status_code == 503
        marker.write_text("901\n")
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.get_json() == {"build": "901"}
        assert response.cache_control.no_store
