"""Регистрация, вход, сессия и CSRF-защита."""

from functools import wraps
from secrets import compare_digest, token_urlsafe
from urllib.parse import urlparse

from flask import (
    Blueprint, abort, flash, g, make_response, redirect,
    render_template, request, session, url_for,
)

from services.accounts import (
    AuthenticateUserService, GetUserService, RegisterUserService,
)
from services.errors import ConflictError, ValidationError

auth = Blueprint("auth", __name__)


def get_user():
    if "current_user" not in g:
        user_id = session.get("user_id")
        g.current_user = None
        if user_id is not None:
            g.current_user = GetUserService(user_id).execute()
    return g.current_user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_user() is None:
            flash("Сначала войдите в аккаунт.", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = token_urlsafe(32)
    return session["csrf_token"]


def check_csrf():
    """Проверяет CSRF-токен из формы или заголовка X-CSRF-Token."""
    if request.method != "POST":
        return
    expected = session.get("csrf_token")
    supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    if not expected or not compare_digest(expected.encode(), supplied.encode()):
        abort(400, description="Токен формы отсутствует или устарел. Обновите страницу.")


def safe_next_url(target):
    if not target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return None
    return target if target.startswith("/") and not target.startswith("//") else None


@auth.route("/register", methods=["GET", "POST"])
def register():
    if get_user() is not None:
        return redirect(url_for("games.index"))

    if request.method == "GET":
        response = make_response(render_template("register.html"))
        response.headers["X-CSRF-Token"] = csrf_token()
        return response

    check_csrf()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    try:
        user_id = RegisterUserService(username, password).execute()
    except ValidationError as error:
        return render_template("register.html", errors=[str(error)], username=username), 400
    except ConflictError as error:
        return render_template("register.html", errors=[str(error)], username=username), 409

    session.clear()
    session["user_id"] = user_id
    flash("Аккаунт создан. Добро пожаловать!", "success")
    return redirect(url_for("games.index"))


@auth.route("/login", methods=["GET", "POST"])
def login():
    if get_user() is not None:
        return redirect(url_for("games.index"))

    if request.method == "GET":
        response = make_response(render_template("login.html", username=""))
        response.headers["X-CSRF-Token"] = csrf_token()
        return response

    check_csrf()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    try:
        user_id = AuthenticateUserService(username, password).execute()
    except ValidationError as error:
        return render_template("login.html", error=str(error), username=username), 400

    session.clear()
    session["user_id"] = user_id
    flash("Вы вошли в аккаунт.", "success")
    return redirect(safe_next_url(request.args.get("next")) or url_for("games.index"))


@auth.post("/logout")
@login_required
def logout():
    check_csrf()
    session.clear()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("auth.login"))
