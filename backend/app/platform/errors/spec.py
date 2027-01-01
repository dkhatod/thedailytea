"""Closed error categories and validated error specs."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from http import HTTPStatus

_CODE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)*$")


class Category(StrEnum):
    VALIDATION = "validation"
    AUTH = "auth"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    PRECONDITION = "precondition"
    GONE = "gone"
    RATE_LIMIT = "rate_limit"
    DEPENDENCY = "dependency"
    INTERNAL = "internal"
    CANCELLED = "cancelled"
    UNAVAILABLE = "unavailable"


ALLOWED_STATUSES: dict[Category, frozenset[int]] = {
    Category.VALIDATION: frozenset({400, 405, 413, 415, 422}),
    Category.AUTH: frozenset({401}),
    Category.FORBIDDEN: frozenset({403}),
    Category.NOT_FOUND: frozenset({404}),
    Category.CONFLICT: frozenset({409}),
    Category.PRECONDITION: frozenset({412, 428}),
    Category.GONE: frozenset({410}),
    Category.RATE_LIMIT: frozenset({429}),
    Category.DEPENDENCY: frozenset({502, 503, 504}),
    Category.INTERNAL: frozenset({500}),
    Category.CANCELLED: frozenset(),
    Category.UNAVAILABLE: frozenset({503}),
}

RETRYABLE: dict[Category, bool] = {
    Category.VALIDATION: False,
    Category.AUTH: False,
    Category.FORBIDDEN: False,
    Category.NOT_FOUND: False,
    Category.CONFLICT: False,
    Category.PRECONDITION: False,
    Category.GONE: False,
    Category.RATE_LIMIT: True,
    Category.DEPENDENCY: True,
    Category.INTERNAL: False,
    Category.CANCELLED: False,
    Category.UNAVAILABLE: True,
}


def status_title(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return str(status)


def _is_static(detail: str) -> bool:
    if not detail.strip():
        return False
    return not any(marker in detail for marker in ("{", "}", "%"))


@dataclass(frozen=True)
class ErrorSpec:
    code: str
    category: Category
    status: int
    retryable: bool
    owner: str
    detail: str

    def __post_init__(self) -> None:
        if not _CODE.fullmatch(self.code):
            raise ValueError(f"invalid error code: {self.code!r}")
        if not isinstance(self.category, Category):
            raise ValueError(f"unknown error category: {self.category!r}")
        if self.status not in ALLOWED_STATUSES[self.category]:
            raise ValueError(f"status {self.status} is not allowed for {self.category}")
        if self.retryable is not RETRYABLE[self.category]:
            raise ValueError(f"retryable does not match category {self.category}")
        if not self.owner.strip():
            raise ValueError("error spec owner is required")
        if not _is_static(self.detail):
            raise ValueError(f"error detail is not static: {self.detail!r}")


class ErrorRegistry:
    def __init__(self, specs: Iterable[ErrorSpec]) -> None:
        self._specs: dict[str, ErrorSpec] = {}
        for spec in specs:
            if spec.code in self._specs:
                raise ValueError(f"duplicate error code: {spec.code}")
            if spec.category is Category.UNAVAILABLE:
                raise ValueError(f"client-only category registered: {spec.code}")
            self._specs[spec.code] = spec

    def spec_for(self, code: str) -> ErrorSpec:
        return self._specs[code]

    def get(self, code: str) -> ErrorSpec | None:
        return self._specs.get(code)

    def codes(self) -> frozenset[str]:
        return frozenset(self._specs)

    def __iter__(self):
        return iter(self._specs.values())
