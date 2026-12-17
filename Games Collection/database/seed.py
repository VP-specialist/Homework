"""Демонстрационные данные для учебной базы."""

from werkzeug.security import generate_password_hash

from . import get_db
from .games import GameRepository
from .users import UserRepository


def seed_db():
    db = get_db()
    users = UserRepository(db)
    games = GameRepository(db)

    demo_users = [
        ("alice", "DemoAlice123", "user"),
        ("bob", "DemoBob123", "user"),
        ("admin", "DemoAdmin123", "admin"),
    ]

    with db:
        user_ids = {}
        for username, password, role in demo_users:
            existing = users.find_by_username(username)
            if existing is None:
                user_ids[username] = users.create(
                    username, generate_password_hash(password), role=role
                )
            else:
                user_ids[username] = existing["id"]

        categories = {row["name"]: row["id"] for row in games.list_categories()}
        existing_alice = games.list_by_user(user_ids["alice"])
        if not existing_alice:
            games.create(
                user_ids["alice"],
                "Civilization VI",
                1999,
                9,
                1,
                categories.get("Стратегии"),
            )
            games.create(
                user_ids["alice"],
                "The Witcher 3",
                1499,
                10,
                1,
                categories.get("Ролевые"),
            )
            games.create(
                user_ids["bob"],
                "Factorio",
                1200,
                9,
                0,
                categories.get("Симуляторы"),
            )
