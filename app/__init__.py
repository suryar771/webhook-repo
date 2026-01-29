from flask import Flask

from .config import Settings
from .db import ensure_indexes, get_mongo_db
from .routes import bp as routes_bp


def create_app() -> Flask:
    """Flask application factory."""
    app = Flask(__name__)

    settings = Settings.from_env()
    app.config["SETTINGS"] = settings

    # Mongo connection is created lazily (on first use) but indexes are ensured at startup.
    db = get_mongo_db(settings)
    ensure_indexes(db)

    app.register_blueprint(routes_bp)
    return app

