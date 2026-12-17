"""Unit-тесты отдельных функций и прикладных сервисов."""

import pytest

from endpoints.auth import safe_next_url
from services.accounts import (
    AuthenticateUserService, RegisterUserService,
    validate_password, validate_username,
)
from services.errors import (
    ConflictError, NotFoundError, PermissionDeniedError, ValidationError,
)
from services.games import GetGameService, parse_game_filters, validate_game_data


@pytest.mark.parametrize(
    ("username", "expected"),
    [
        ("abc", True),
        ("a" * 30, True),
        ("user_1.name-test", True),
        ("  alice  ", True),
        ("ab", False),
        ("a" * 31, False),
        ("user name", False),
        ("user@mail", False),
        ("", False),
        (None, False),
    ],
)
def test_validate_username(username, expected):
    assert validate_username(username) is expected


@pytest.mark.parametrize(
    ("password", "expected"),
    [
        ("12345678", True),
        ("StrongPass!1", True),
        ("a" * 128, True),
        ("1234567", False),
        ("a" * 129, False),
        ("        ", False),
        ("", False),
        (12345678, False),
    ],
)
def test_validate_password(password, expected):
    assert validate_password(password) is expected


@pytest.mark.parametrize(
    ("rating", "price", "name"),
    [
        ("1", "0", "A"),
        ("10", "5999", "X" * 100),
    ],
)
def test_validate_game_data_valid_boundaries(rating, price, name):
    form = {
        "name": f"  {name}  ",
        "purchase_price": price,
        "rating": rating,
        "category_id": "1",
        "favorite": "on",
    }
    errors, raw, clean = validate_game_data(form, lambda cid: cid == 1)
    assert errors == []
    assert clean["name"] == name
    assert clean["purchase_price"] == int(price)
    assert clean["rating"] == int(rating)
    assert clean["favorite"] == 1
    assert clean["category_id"] == 1
    assert raw["favorite"] is True


@pytest.mark.parametrize(
    ("overrides", "expected_fragment"),
    [
        ({"name": "   "}, "указать название"),
        ({"name": "X" * 101}, "длиннее 100"),
        ({"purchase_price": "-1"}, "отрицательной"),
        ({"purchase_price": "abc"}, "целым неотрицательным"),
        ({"rating": "0"}, "от 1 до 10"),
        ({"rating": "11"}, "от 1 до 10"),
        ({"rating": "ten"}, "целым числом"),
        ({"category_id": "999"}, "неизвестная категория"),
        ({"category_id": ""}, "Выберите категорию"),
    ],
)
def test_validate_game_data_invalid(overrides, expected_fragment):
    form = {
        "name": "Hades",
        "purchase_price": "500",
        "rating": "9",
        "category_id": "1",
    }
    form.update(overrides)
    errors, _, _ = validate_game_data(form, lambda cid: cid == 1)
    assert errors
    assert any(expected_fragment in msg for msg in errors)


def test_parse_game_filters_handles_valid_and_invalid_args():
    filters = parse_game_filters({
        "q": "  Witcher  ",
        "sort": "unknown_sort",
        "category": "abc",
        "favorite": "1",
        "min_price": "-10",
        "max_price": "2000",
    })
    assert filters["search"] == "Witcher"
    assert filters["sort"] == "oldest"
    assert filters["category_id"] is None
    assert filters["favorite"] == 1
    assert filters["min_price"] is None
    assert filters["max_price"] == 2000


def test_safe_next_url():
    assert safe_next_url("/games/add") == "/games/add"
    assert safe_next_url("https://evil.example/steal") is None
    assert safe_next_url("//evil.example") is None
    assert safe_next_url("") is None


def test_service_exceptions_with_pytest_raises(app):
    with app.app_context():
        with pytest.raises(ValidationError):
            RegisterUserService("ab", "short").execute()

        with pytest.raises(ConflictError):
            RegisterUserService("alice", "ValidPass123").execute()

        with pytest.raises(ValidationError):
            AuthenticateUserService("alice", "WrongPassword").execute()

        with pytest.raises(NotFoundError):
            GetGameService(9999, user_id=1).execute()

        with pytest.raises(PermissionDeniedError):
            GetGameService(3, user_id=1).execute()
