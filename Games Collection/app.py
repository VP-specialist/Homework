"""Фабрика приложения и общая конфигурация Flask."""

import logging
import os
from functools import partial
from pathlib import Path
from secrets import token_urlsafe

import click
from flask import Flask, render_template
from flask.logging import default_handler
from werkzeug.exceptions import HTTPException, default_exceptions

from database import close_db, init_db
from database.seed import seed_db
from endpoints import register_endpoints
from endpoints.auth import csrf_token, get_user
from services.errors import NotFoundError, PermissionDeniedError, ValidationError


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=Path(app.instance_path) / "games.sqlite3",
        SECRET_KEY=os.environ.get("GAMES_SECRET_KEY") or token_urlsafe(32),
        TESTING=False,
        LOG_FILE=Path(app.instance_path) / "games.log",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config is not None:
        app.config.update(test_config)

    for key in ("DATABASE", "LOG_FILE"):
        app.config[key] = Path(app.config[key]).resolve()
    app.config["DATABASE"].parent.mkdir(parents=True, exist_ok=True)
    app.config["LOG_FILE"].parent.mkdir(parents=True, exist_ok=True)

    app.logger = logging.Logger("games_collection", level=logging.INFO)
    app.logger.addHandler(default_handler)
    handler = logging.FileHandler(app.config["LOG_FILE"], encoding="utf-8", delay=True)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    app.logger.addHandler(handler)

    app.teardown_appcontext(close_db)
    register_endpoints(app)

    @app.cli.command("init-db")
    def init_db_command():
        init_db()
        click.echo("Схема базы данных готова.")

    @app.cli.command("seed-db")
    def seed_db_command():
        init_db()
        seed_db()
        click.echo("Демонстрационные записи добавлены.")

    @app.context_processor
    def inject_context():
        return {"current_user": get_user(), "csrf_token": csrf_token}

    @app.after_request
    def set_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        messages = {
            403: "Доступ к этой странице запрещён.",
            404: "Запрошенная страница или запись не найдена.",
            405: "Для этого маршрута выбран неподходящий HTTP-метод.",
            500: "Внутренняя ошибка приложения.",
        }
        message = error.description if error.code == 400 else messages.get(error.code, error.name)
        response = error.get_response()
        response.set_data(render_template("error.html", code=error.code, message=message))
        response.mimetype = "text/html"
        return response

    def handle_service_error(error, status):
        return handle_http_error(default_exceptions[status](description=str(error)))

    app.register_error_handler(ValidationError, partial(handle_service_error, status=400))
    app.register_error_handler(PermissionDeniedError, partial(handle_service_error, status=403))
    app.register_error_handler(NotFoundError, partial(handle_service_error, status=404))

    return app


if __name__ == "__main__":
    application = create_app()
    with application.app_context():
        init_db()
    application.run(debug=os.environ.get("FLASK_DEBUG") == "1")
