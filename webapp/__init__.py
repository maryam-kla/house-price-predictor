"""Flask web interface for the House Price Prediction System."""

from __future__ import annotations

import hmac
import logging
import os
import secrets
from pathlib import Path
from typing import Any

from flask import Flask, abort, jsonify, render_template, request, session
from markupsafe import Markup

from house_price.config import DATA_PATH, DB_PATH, LIMITS, LOCATIONS, MODEL_PATH, PROPERTY_TYPES
from house_price.database import Database
from house_price.services import HousePriceService
from house_price.utils import format_naira, percent, yes_no


def create_app(config: dict[str, Any] | None = None) -> Flask:
    """Application factory.

    ``config`` can override ``DB_PATH``, ``MODEL_PATH``, ``DATA_PATH``,
    ``SEED_DATA`` and any normal Flask setting (used by the tests).
    """
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB upload limit
        DB_PATH=str(DB_PATH),
        MODEL_PATH=str(MODEL_PATH),
        DATA_PATH=str(DATA_PATH),
        SEED_DATA=True,
        CSRF_ENABLED=True,
    )
    if config:
        app.config.update(config)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db = Database(app.config["DB_PATH"])
    service = HousePriceService(db, Path(app.config["MODEL_PATH"]), Path(app.config["DATA_PATH"]))
    if app.config["SEED_DATA"]:
        service.seed_if_empty()
    app.extensions["service"] = service

    app.jinja_env.filters["naira"] = format_naira
    app.jinja_env.filters["naira_compact"] = lambda v: format_naira(v, compact=True)
    app.jinja_env.filters["percent"] = percent
    app.jinja_env.filters["yes_no"] = yes_no

    @app.context_processor
    def inject_choices() -> dict[str, Any]:
        return {"LOCATIONS": LOCATIONS, "PROPERTY_TYPES": PROPERTY_TYPES, "YEAR_MAX": int(LIMITS["year_built"][1])}

    _register_csrf(app)

    from webapp.api import api_bp
    from webapp.routes import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    def wants_json() -> bool:
        return request.path.startswith("/api/")

    @app.errorhandler(404)
    def not_found(_err):
        if wants_json():
            return jsonify(error="Not found"), 404
        return render_template("error.html", code=404, message="That page does not exist."), 404

    @app.errorhandler(400)
    def bad_request(err):
        if wants_json():
            return jsonify(error="Bad request"), 400
        message = getattr(err, "description", None) or "The request could not be processed."
        return render_template("error.html", code=400, message=message), 400

    @app.errorhandler(413)
    def too_large(_err):
        return render_template("error.html", code=413, message="That file is too large (max 5 MB)."), 413

    @app.errorhandler(500)
    def server_error(_err):
        if wants_json():
            return jsonify(error="Internal server error"), 500
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    return app


def _csrf_token() -> str:
    """Return the session's CSRF token, creating one if needed."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _register_csrf(app: Flask) -> None:
    """Protect every HTML form POST against cross-site request forgery.

    Each form includes a hidden token tied to the user's session; a POST
    without the matching token is rejected. The JSON API is exempt because
    it does not use cookies for authentication.
    """

    @app.before_request
    def check_csrf() -> None:
        if not app.config.get("CSRF_ENABLED", True):
            return
        if request.method != "POST" or request.path.startswith("/api/"):
            return
        sent = request.form.get("csrf_token", "")
        expected = session.get("_csrf_token", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="Your session expired or the form was invalid. Please try again.")

    @app.context_processor
    def inject_csrf() -> dict[str, Any]:
        def csrf_field() -> Markup:
            return Markup(f'<input type="hidden" name="csrf_token" value="{_csrf_token()}">')

        return {"csrf_token": _csrf_token, "csrf_field": csrf_field}
