"""Application factory Flask untuk Generator Soal Main Yuk!"""

from __future__ import annotations

import logging
import os

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from backend.config import Config
from backend.extensions import cors, db, jwt
from backend.routes import ALL_BLUEPRINTS
from backend.seeds.seed_db import _ensure_schema_columns, seed_all


def _configure_logging(app: Flask) -> None:
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    app.logger.setLevel(level)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return (
            jsonify(
                {
                    "error": exc.description or exc.name,
                    "status_code": exc.code,
                }
            ),
            exc.code or 500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_exception(exc: Exception):
        app.logger.exception("Galat internal tidak tertangani: %s", exc)
        return (
            jsonify(
                {
                    "error": "Terjadi galat internal pada server. Silakan periksa log server.",
                    "status_code": 500,
                }
            ),
            500,
        )


def create_app(
    config_object: type[Config] = Config, *, auto_seed: bool = False
) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    _configure_logging(app)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app, resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", "*")}}
    )

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    _register_error_handlers(app)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "app": "Generator Soal Main Yuk!"}), 200

    if auto_seed:
        seed_all(app)
    else:
        with app.app_context():
            _ensure_schema_columns()

    return app


if __name__ == "__main__":
    application = create_app(auto_seed=True)
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    application.run(host="0.0.0.0", port=port, debug=debug)
