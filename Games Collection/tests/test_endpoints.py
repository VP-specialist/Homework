"""Интеграционные тесты Flask-маршрутов, сессии, CSRF и состояния БД."""

import pytest


def test_unauthenticated_user_redirected_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    add_response = client.get("/games/add")
    assert add_response.status_code == 302
    assert "/login" in add_response.headers["Location"]


def test_index_get_shows_only_authenticated_users_games(authenticated_client):
    response = authenticated_client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Civilization VI" in html
    assert "The Witcher 3" in html
    assert "Factorio" not in html


@pytest.mark.parametrize(
    ("query", "present", "absent"),
    [
        ("?q=witcher", "The Witcher 3", "Civilization VI"),
        ("?favorite=1", "Civilization VI", "The Witcher 3"),
        ("?min_price=1600", "Civilization VI", "The Witcher 3"),
        ("?max_price=1500", "The Witcher 3", "Civilization VI"),
    ],
)
def test_index_search_and_filters(authenticated_client, query, present, absent):
    response = authenticated_client.get(f"/{query}")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert present in html
    assert absent not in html


def test_show_game_get_success(authenticated_client):
    response = authenticated_client.get("/games/1")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Civilization VI" in html
    assert "1999" in html


def test_show_nonexistent_game_returns_404(authenticated_client):
    response = authenticated_client.get("/games/9999")
    assert response.status_code == 404
    assert "Ошибка 404" in response.get_data(as_text=True)


def test_access_another_users_game_returns_403(authenticated_client, csrf_headers):
    get_response = authenticated_client.get("/games/3")
    assert get_response.status_code == 403
    assert "Ошибка 403" in get_response.get_data(as_text=True)

    delete_response = authenticated_client.post(
        "/games/3/delete",
        headers=csrf_headers(authenticated_client),
    )
    assert delete_response.status_code == 403


def test_login_success_sets_session_and_failure_returns_400(client, csrf_headers):
    bad_response = client.post(
        "/login",
        data={"username": "alice", "password": "WrongPassword"},
        headers=csrf_headers(client),
    )
    assert bad_response.status_code == 400
    assert "Неверное имя пользователя или пароль" in bad_response.get_data(as_text=True)
    with client.session_transaction() as sess:
        assert "user_id" not in sess

    ok_response = client.post(
        "/login",
        data={"username": "alice", "password": "TestPassword123"},
        headers=csrf_headers(client),
    )
    assert ok_response.status_code == 302
    with client.session_transaction() as sess:
        assert sess["user_id"] == 1


def test_logout_clears_user_session(authenticated_client, csrf_headers):
    response = authenticated_client.post(
        "/logout",
        headers=csrf_headers(authenticated_client),
    )
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    with authenticated_client.session_transaction() as sess:
        assert "user_id" not in sess


def test_register_creates_user_in_db(client, db, csrf_headers):
    response = client.post(
        "/register",
        data={"username": "charlie", "password": "StrongPassword1"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 302
    row = db.execute("SELECT id, username FROM users WHERE username = ?", ("charlie",)).fetchone()
    assert row is not None
    assert row["username"] == "charlie"
    with client.session_transaction() as sess:
        assert sess["user_id"] == row["id"]


def test_register_duplicate_username_returns_409(client, csrf_headers):
    dup_response = client.post(
        "/register",
        data={"username": "alice", "password": "StrongPassword1"},
        headers=csrf_headers(client),
    )
    assert dup_response.status_code == 409
    assert "уже занято" in dup_response.get_data(as_text=True)


def test_create_game_post_persists_in_db(authenticated_client, db, csrf_headers):
    category_id = db.execute(
        "SELECT id FROM categories WHERE name = ?", ("Экшены",)
    ).fetchone()["id"]
    response = authenticated_client.post(
        "/games/add",
        data={
            "name": "Hades",
            "purchase_price": "799",
            "rating": "10",
            "category_id": str(category_id),
            "favorite": "on",
        },
        headers=csrf_headers(authenticated_client),
    )
    assert response.status_code == 302

    row = db.execute("SELECT * FROM games WHERE name = ?", ("Hades",)).fetchone()
    assert row is not None
    assert row["purchase_price"] == 799
    assert row["rating"] == 10
    assert row["favorite"] == 1
    assert row["user_id"] == 1


def test_create_game_invalid_data_returns_400(authenticated_client, db, csrf_headers):
    before_count = db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    response = authenticated_client.post(
        "/games/add",
        data={
            "name": "",
            "purchase_price": "-50",
            "rating": "99",
            "category_id": "1",
        },
        headers=csrf_headers(authenticated_client),
    )
    assert response.status_code == 400
    assert "Нужно указать название игры" in response.get_data(as_text=True)
    after_count = db.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    assert after_count == before_count


def test_edit_game_post_updates_db(authenticated_client, db, csrf_headers):
    category_id = db.execute(
        "SELECT id FROM categories WHERE name = ?", ("Симуляторы",)
    ).fetchone()["id"]
    response = authenticated_client.post(
        "/games/1/edit",
        data={
            "name": "Civilization VI: Anthology",
            "purchase_price": "2499",
            "rating": "10",
            "category_id": str(category_id),
        },
        headers=csrf_headers(authenticated_client),
    )
    assert response.status_code == 302

    row = db.execute("SELECT * FROM games WHERE id = 1").fetchone()
    assert row["name"] == "Civilization VI: Anthology"
    assert row["purchase_price"] == 2499
    assert row["rating"] == 10
    assert row["favorite"] == 0


def test_delete_game_post_removes_from_db(authenticated_client, db, csrf_headers):
    response = authenticated_client.post(
        "/games/2/delete",
        headers=csrf_headers(authenticated_client),
    )
    assert response.status_code == 302
    row = db.execute("SELECT * FROM games WHERE id = 2").fetchone()
    assert row is None


def test_csrf_protection_rejects_post_without_token(authenticated_client):
    response = authenticated_client.post(
        "/games/add",
        data={
            "name": "Portal 2",
            "purchase_price": "300",
            "rating": "10",
            "category_id": "1",
        },
    )
    assert response.status_code == 400
