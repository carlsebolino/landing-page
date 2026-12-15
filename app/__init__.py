from flask import Flask

from config import Config


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    name = app.config.get("APP_NAME")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("APP_NAME must be a non-empty string")

    from app.main import bp as main_bp

    app.register_blueprint(main_bp)

    @app.template_test("registered_endpoint")
    def registered_endpoint(endpoint: str) -> bool:
        return endpoint in app.view_functions

    return app
