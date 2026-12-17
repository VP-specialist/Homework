"""HTML-маршруты для работы с коллекцией игр."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from services.errors import ValidationError
from services.games import (
    CreateGameService, DeleteGameService, GetGameService,
    ListCategoriesService, ListGamesService, UpdateGameService,
    parse_game_filters, validate_game_data,
)

from .auth import check_csrf, get_user, login_required

games = Blueprint("games", __name__)


@games.get("/")
@login_required
def index():
    user = get_user()
    filters = parse_game_filters(request.args)
    items = ListGamesService(user["id"], filters).execute()
    categories = ListCategoriesService().execute()
    return render_template(
        "index.html",
        games=items,
        categories=categories,
        search=filters["search"],
        sort=filters["sort"],
        category_id=filters["category_raw"],
        favorite=filters["favorite_raw"],
        min_price=filters["min_price_raw"],
        max_price=filters["max_price_raw"],
    )


@games.route("/games/add", methods=["GET", "POST"])
@login_required
def add_game():
    categories = ListCategoriesService().execute()
    if request.method == "GET":
        return render_template("add_game.html", heading="Новая игра", categories=categories)

    check_csrf()
    user = get_user()
    try:
        CreateGameService(user["id"], request.form).execute()
    except ValidationError as error:
        _, raw, _ = validate_game_data(request.form, lambda cid: False)
        return (
            render_template(
                "add_game.html",
                heading="Новая игра",
                errors=str(error).split("\n"),
                categories=categories,
                **raw,
            ),
            400,
        )

    flash("Игра добавлена.", "success")
    return redirect(url_for("games.index"))


@games.get("/games/<int:game_id>")
@login_required
def show_game(game_id):
    user = get_user()
    game = GetGameService(game_id, user["id"]).execute()
    return render_template("show_game.html", game=game)


@games.route("/games/<int:game_id>/edit", methods=["GET", "POST"])
@login_required
def edit_game(game_id):
    user = get_user()
    game = GetGameService(game_id, user["id"]).execute()
    categories = ListCategoriesService().execute()

    if request.method == "GET":
        return render_template(
            "edit_game.html",
            game=game,
            heading="Редактирование игры",
            categories=categories,
            name=game["name"],
            purchase_price=game["purchase_price"],
            rating=game["rating"],
            favorite=bool(game["favorite"]),
            category_id=str(game["category_id"] or ""),
        )

    check_csrf()
    try:
        UpdateGameService(game_id, user["id"], request.form).execute()
    except ValidationError as error:
        _, raw, _ = validate_game_data(request.form, lambda cid: False)
        return (
            render_template(
                "edit_game.html",
                game=game,
                heading="Редактирование игры",
                categories=categories,
                errors=str(error).split("\n"),
                **raw,
            ),
            400,
        )

    flash("Изменения сохранены.", "success")
    return redirect(url_for("games.show_game", game_id=game_id))


@games.post("/games/<int:game_id>/delete")
@login_required
def delete_game(game_id):
    check_csrf()
    user = get_user()
    DeleteGameService(game_id, user["id"]).execute()
    flash("Игра удалена.", "success")
    return redirect(url_for("games.index"))
