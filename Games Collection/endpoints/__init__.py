"""Регистрация HTTP-маршрутов Games Collection."""

from .auth import auth as auth_blueprint
from .games import games as games_blueprint


def register_endpoints(app):
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(games_blueprint)
