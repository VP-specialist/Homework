"""Учётные записи и аутентификация."""

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db
from database.users import UserRepository, UsernameTakenError

from .errors import ConflictError, ValidationError


def validate_username(username):
    if not isinstance(username, str):
        return False
    username = username.strip()
    if not (3 <= len(username) <= 30):
        return False
    return all(ch.isalnum() or ch in "_.-" for ch in username)


def validate_password(password):
    return (
        isinstance(password, str)
        and 8 <= len(password) <= 128
        and not password.isspace()
    )


class RegisterUserService:
    def __init__(self, username, password):
        self._username = username.strip() if isinstance(username, str) else ""
        self._password = password

    def execute(self):
        errors = []
        if not (3 <= len(self._username) <= 30):
            errors.append("Имя пользователя должно содержать от 3 до 30 символов.")
        if not self._username or not all(ch.isalnum() or ch in "_.-" for ch in self._username):
            errors.append(
                "В имени пользователя допустимы буквы, цифры, точка, дефис и подчёркивание."
            )
        if not validate_password(self._password):
            errors.append("Пароль должен содержать от 8 до 128 символов и не состоять из пробелов.")
        if errors:
            raise ValidationError(" ".join(errors))

        password_hash = generate_password_hash(self._password)
        try:
            with get_db() as db:
                user_id = UserRepository(db).create(self._username, password_hash)
        except UsernameTakenError as error:
            raise ConflictError("Такое имя пользователя уже занято.") from error

        current_app.logger.info("Регистрация user_id=%d", user_id)
        return user_id


class AuthenticateUserService:
    def __init__(self, username, password):
        self._username = username.strip() if isinstance(username, str) else ""
        self._password = password

    def execute(self):
        user = None
        if self._username and isinstance(self._password, str):
            user = UserRepository(get_db()).find_by_username(self._username)
        if user is None or not check_password_hash(user["password_hash"], self._password):
            current_app.logger.warning("Неудачная попытка входа")
            raise ValidationError("Неверное имя пользователя или пароль.")

        current_app.logger.info("Вход user_id=%d", user["id"])
        return user["id"]


class GetUserService:
    def __init__(self, user_id):
        self._user_id = user_id

    def execute(self):
        return UserRepository(get_db()).get(self._user_id)
