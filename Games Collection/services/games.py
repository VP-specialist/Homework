"""Логика работы с коллекцией игр."""

from database import get_db
from database.games import SORT_SQL, GameRepository

from .errors import NotFoundError, PermissionDeniedError, ValidationError


def validate_game_data(form, category_exists):
    """Проверяет и нормализует данные формы игры."""
    name = form.get("name", "").strip()
    price_raw = form.get("purchase_price", "").strip()
    rating_raw = form.get("rating", "").strip()
    category_raw = form.get("category_id", "").strip()
    favorite = "favorite" in form
    errors = []

    if not name:
        errors.append("Нужно указать название игры.")
    elif len(name) > 100:
        errors.append("Название не должно быть длиннее 100 символов.")

    price = None
    try:
        price = int(price_raw)
        if price < 0:
            errors.append("Цена не может быть отрицательной.")
    except ValueError:
        errors.append("Цена должна быть целым неотрицательным числом.")

    rating = None
    try:
        rating = int(rating_raw)
        if not 1 <= rating <= 10:
            errors.append("Оценка должна быть от 1 до 10.")
    except ValueError:
        errors.append("Оценка должна быть целым числом от 1 до 10.")

    category_id = None
    try:
        category_id = int(category_raw)
        if not category_exists(category_id):
            errors.append("Выбрана неизвестная категория.")
    except ValueError:
        errors.append("Выберите категорию.")

    raw = {
        "name": name,
        "purchase_price": price_raw,
        "rating": rating_raw,
        "favorite": favorite,
        "category_id": category_raw,
    }
    clean = {
        "name": name,
        "purchase_price": price,
        "rating": rating,
        "favorite": int(favorite),
        "category_id": category_id,
    }
    return errors, raw, clean


def parse_game_filters(args):
    """Разбирает параметры фильтрации и сортировки списка игр."""
    search = args.get("q", "").strip()
    sort = args.get("sort", "oldest")
    if sort not in SORT_SQL:
        sort = "oldest"

    category_raw = args.get("category", "").strip()
    category_id = None
    if category_raw:
        try:
            category_id = int(category_raw)
        except ValueError:
            category_raw = ""

    favorite_raw = args.get("favorite", "").strip()
    favorite = int(favorite_raw) if favorite_raw in ("0", "1") else None
    if favorite is None:
        favorite_raw = ""

    min_price_raw = args.get("min_price", "").strip()
    min_price = None
    if min_price_raw:
        try:
            parsed = int(min_price_raw)
            if parsed >= 0:
                min_price = parsed
            else:
                min_price_raw = ""
        except ValueError:
            min_price_raw = ""

    max_price_raw = args.get("max_price", "").strip()
    max_price = None
    if max_price_raw:
        try:
            parsed = int(max_price_raw)
            if parsed >= 0:
                max_price = parsed
            else:
                max_price_raw = ""
        except ValueError:
            max_price_raw = ""

    return {
        "search": search,
        "sort": sort,
        "category_id": category_id,
        "category_raw": category_raw,
        "favorite": favorite,
        "favorite_raw": favorite_raw,
        "min_price": min_price,
        "min_price_raw": min_price_raw,
        "max_price": max_price,
        "max_price_raw": max_price_raw,
    }


class ListCategoriesService:
    def execute(self):
        return GameRepository(get_db()).list_categories()


class ListGamesService:
    def __init__(self, user_id, filters):
        self._user_id = user_id
        self._filters = filters

    def execute(self):
        return GameRepository(get_db()).list_by_user(
            user_id=self._user_id,
            search=self._filters["search"],
            sort=self._filters["sort"],
            category_id=self._filters["category_id"],
            favorite=self._filters["favorite"],
            min_price=self._filters["min_price"],
            max_price=self._filters["max_price"],
        )


class GetGameService:
    def __init__(self, game_id, user_id):
        self._game_id = game_id
        self._user_id = user_id

    def execute(self):
        game = GameRepository(get_db()).get(self._game_id)
        if game is None:
            raise NotFoundError("Запрошенная игра не найдена.")
        if game["user_id"] != self._user_id:
            raise PermissionDeniedError("У вас нет доступа к этой записи.")
        return game


class CreateGameService:
    def __init__(self, user_id, form):
        self._user_id = user_id
        self._form = form

    def execute(self):
        repo = GameRepository(get_db())
        errors, raw, clean = validate_game_data(self._form, repo.category_exists)
        if errors:
            raise ValidationError("\n".join(errors))

        with get_db():
            game_id = repo.create(
                user_id=self._user_id,
                name=clean["name"],
                purchase_price=clean["purchase_price"],
                rating=clean["rating"],
                favorite=clean["favorite"],
                category_id=clean["category_id"],
            )
        return game_id


class UpdateGameService:
    def __init__(self, game_id, user_id, form):
        self._game_id = game_id
        self._user_id = user_id
        self._form = form

    def execute(self):
        repo = GameRepository(get_db())
        game = GetGameService(self._game_id, self._user_id).execute()
        errors, raw, clean = validate_game_data(self._form, repo.category_exists)
        if errors:
            raise ValidationError("\n".join(errors))

        with get_db():
            repo.update(
                game_id=game["id"],
                name=clean["name"],
                purchase_price=clean["purchase_price"],
                rating=clean["rating"],
                favorite=clean["favorite"],
                category_id=clean["category_id"],
            )


class DeleteGameService:
    def __init__(self, game_id, user_id):
        self._game_id = game_id
        self._user_id = user_id

    def execute(self):
        game = GetGameService(self._game_id, self._user_id).execute()
        with get_db():
            GameRepository(get_db()).delete(game["id"])
