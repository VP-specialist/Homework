"""Запросы к играм и категориям."""

SORT_SQL = {
    "name_asc": "g.name COLLATE NOCASE ASC",
    "newest": "g.created_at DESC, g.id DESC",
    "oldest": "g.created_at ASC, g.id ASC",
    "price_asc": "g.purchase_price ASC",
    "price_desc": "g.purchase_price DESC",
    "rating_desc": "g.rating DESC",
    "rating_asc": "g.rating ASC",
}


class GameRepository:
    BASE_QUERY = """
        SELECT g.id, g.name, g.purchase_price, g.rating, g.favorite,
               g.user_id, g.category_id, g.created_at,
               c.name AS category_name
        FROM games AS g
        LEFT JOIN categories AS c ON c.id = g.category_id
    """

    def __init__(self, connection):
        self.connection = connection

    def list_by_user(
        self,
        user_id,
        search="",
        sort="oldest",
        category_id=None,
        favorite=None,
        min_price=None,
        max_price=None,
    ):
        conditions = ["g.user_id = ?"]
        params = [user_id]

        if search:
            conditions.append("instr(casefold(g.name), ?) > 0")
            params.append(search.casefold())
        if category_id is not None:
            conditions.append("g.category_id = ?")
            params.append(category_id)
        if favorite is not None:
            conditions.append("g.favorite = ?")
            params.append(favorite)
        if min_price is not None:
            conditions.append("g.purchase_price >= ?")
            params.append(min_price)
        if max_price is not None:
            conditions.append("g.purchase_price <= ?")
            params.append(max_price)

        order_clause = SORT_SQL.get(sort, SORT_SQL["oldest"])
        sql = (
            self.BASE_QUERY
            + " WHERE "
            + " AND ".join(conditions)
            + " ORDER BY "
            + order_clause
        )
        return self.connection.execute(sql, params).fetchall()

    def get(self, game_id):
        return self.connection.execute(
            self.BASE_QUERY + " WHERE g.id = ?",
            (game_id,),
        ).fetchone()

    def create(self, user_id, name, purchase_price, rating, favorite, category_id):
        cursor = self.connection.execute(
            """INSERT INTO games (name, purchase_price, rating, favorite, user_id, category_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, purchase_price, rating, favorite, user_id, category_id),
        )
        return cursor.lastrowid

    def update(self, game_id, name, purchase_price, rating, favorite, category_id):
        cursor = self.connection.execute(
            """UPDATE games
               SET name = ?, purchase_price = ?, rating = ?, favorite = ?, category_id = ?
               WHERE id = ?""",
            (name, purchase_price, rating, favorite, category_id, game_id),
        )
        return cursor.rowcount

    def delete(self, game_id):
        cursor = self.connection.execute("DELETE FROM games WHERE id = ?", (game_id,))
        return cursor.rowcount

    def list_categories(self):
        return self.connection.execute(
            "SELECT id, name FROM categories ORDER BY name COLLATE NOCASE"
        ).fetchall()

    def category_exists(self, category_id):
        row = self.connection.execute(
            "SELECT 1 FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        return row is not None
