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

Keep related routes together. When a separate feature needs its own Blueprint,
create a sibling package under `app/` and register it in the factory.
