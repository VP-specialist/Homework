"""Общие фикстуры для тестирования Games Collection."""

import logging
import sqlite3
from secrets import token_urlsafe

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from database import get_db, init_db


@pytest.fixture(scope="session")
def password_hash():
    return generate_password_hash("TestPassword123")


@pytest.fixture
def app(tmp_path, password_hash):
    application = create_app({
        "TESTING": True,
        "DATABASE": tmp_path / "test.sqlite3",
        "LOG_FILE": tmp_path / "test.log",
        "SECRET_KEY": "only-for-local-tests",
    })
    with application.app_context():
        init_db()
        connection = get_db()
        connection.executemany(
            "INSERT INTO users (id, username, password_hash, role) VALUES (?, ?, ?, ?)",
            [
                (1, "alice", password_hash, "user"),
                (2, "bob", password_hash, "user"),
            ],
        )
        strategy_id = connection.execute(
            "SELECT id FROM categories WHERE name = ?", ("Стратегии",)
        ).fetchone()["id"]
        rpg_id = connection.execute(
            "SELECT id FROM categories WHERE name = ?", ("Ролевые",)
        ).fetchone()["id"]

        connection.executemany(
            """INSERT INTO games (id, name, purchase_price, rating, favorite, user_id, category_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                (1, "Civilization VI", 1999, 9, 1, 1, strategy_id),
                (2, "The Witcher 3", 1499, 10, 0, 1, rpg_id),
                (3, "Factorio", 1200, 8, 1, 2, strategy_id),
            ],
        )
        connection.commit()

    yield application

    for handler in application.logger.handlers[:]:
        if isinstance(handler, logging.FileHandler):
            application.logger.removeHandler(handler)
            handler.close()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    connection = sqlite3.connect(app.config["DATABASE"])
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    yield connection
    connection.close()


@pytest.fixture
def csrf_headers():
    def headers_for(test_client):
        with test_client.session_transaction() as sess:
            token = sess.get("csrf_token")
            if not token:
                token = token_urlsafe(32)
                sess["csrf_token"] = token
        return {"X-CSRF-Token": token}

    return headers_for


@pytest.fixture
def authenticated_client(client, csrf_headers):
    response = client.post(
        "/login",
        data={"username": "alice", "password": "TestPassword123"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 302
    return client


@pytest.fixture
def bob_client(app):
    test_client = app.test_client()
    with test_client.session_transaction() as sess:
        sess["user_id"] = 2
    return test_client
