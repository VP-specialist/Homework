"""Ошибки прикладных операций."""


class ValidationError(ValueError):
    """Некорректные входные данные."""


class ConflictError(Exception):
    """Операция конфликтует с существующими данными."""


class NotFoundError(Exception):
    """Запрошенная запись отсутствует."""


class PermissionDeniedError(Exception):
    """У пользователя нет прав на операцию."""
