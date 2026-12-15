# Application structure

The root entry point [`main.py`](../../main.py) calls
[`create_app()`](../../app/__init__.py) and exposes the Flask instance as `app`.
Running the file directly starts the local development server.
The factory loads [`Config`](../../config.py) and requires a nonblank string for
`APP_NAME`. Invalid configuration raises `ValueError` before the factory registers
the [`main` Blueprint](../../app/main/__init__.py).

The Blueprint imports [its routes](../../app/main/routes.py) after creating `bp`.
The root route reads the project name from `current_app.config` and returns JSON.
Static file serving is disabled.

`GET /healthz` reads the non-secret `build-id.txt` beside `main.py` and returns
the packaged build ID with caching disabled. A missing or invalid marker returns
503 by design in an unpackaged checkout. Slot probes require both the expected
root response and the pinned build ID. Neither route needs a database or login.

Keep related routes together. When a separate feature needs its own Blueprint,
create a sibling package under `app/` and register it in the factory.
