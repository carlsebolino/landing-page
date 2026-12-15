from flask import current_app

from app.main import bp


@bp.get("/")
def index() -> dict[str, str]:
    return {"name": current_app.config["APP_NAME"]}
