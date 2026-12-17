"""Handle HTTP errors across Blueprints, including failures during routing."""

from flask import Blueprint, current_app, render_template
from werkzeug.exceptions import HTTPException
from werkzeug.wrappers import Response

bp = Blueprint("errors", __name__)


@bp.app_errorhandler(HTTPException)
def http_error(error: HTTPException) -> Response:
    # Keep protocol headers such as Allow, Retry-After and WWW-Authenticate.
    response = error.get_response()
    if response.status_code == 403:
        with current_app.open_resource("static/403.html") as page:
            response.set_data(page.read())
    else:
        response.set_data(
            render_template("error.html", code=response.status_code, name=error.name)
        )
    response.content_type = "text/html; charset=utf-8"
    return response
