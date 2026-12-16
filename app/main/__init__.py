from flask import Blueprint

bp = Blueprint("main", __name__)

# Import after creating bp so the route decorators can register their views.
from app.main import routes as routes  # noqa: E402
