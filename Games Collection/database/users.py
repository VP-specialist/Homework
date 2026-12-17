"""Запросы к учётным записям."""

import sqlite3


class UsernameTakenError(Exception):
    """Учётная запись с таким именем пользователя уже существует."""


class UserRepository:
    def __init__(self, connection):
        self.connection = connection

    def get(self, user_id):
        return self.connection.execute(
            "SELECT id, username, role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

    def find_by_username(self, username):
        return self.connection.execute(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (username,),
        ).fetchone()

    def list(self):
        return self.connection.execute(
            "SELECT id, username, role FROM users ORDER BY id"
        ).fetchall()

    def create(self, username, password_hash, role="user"):
        try:
            cursor = self.connection.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, password_hash, role),
            )
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE":
                raise UsernameTakenError(username) from error
            raise

        return cursor.lastrowid
