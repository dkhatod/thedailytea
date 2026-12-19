"""NUL bytes, which Postgres text/jsonb cannot store.

One scanner for the free-text surfaces that store a whole document (a
source config, a recipe, a note's properties): schemathesis generates
NULs, JSON-Schema string checks admit them, and a validated document is
stored verbatim — so the scan runs at the service door each document
passes through, reporting `bad_value` at the field (dot-joined path,
keys included) and never the value. Layouts keep their own scanner:
their field paths are bracket-joined (`sections[0].title`), a wire
format of their own that predates this helper.
"""

from __future__ import annotations


def nul_errors(value: object) -> list[dict[str, str]]:
    """`bad_value` at each field whose string (or key) carries a NUL byte."""
    errors: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def report(field: str) -> None:
        pair = (field, "bad_value")
        if pair not in seen:
            seen.add(pair)
            errors.append({"field": field, "code": "bad_value"})

    def walk(item: object, path: tuple[str, ...]) -> None:
        if isinstance(item, str):
            if "\x00" in item:
                report(".".join(path))
        elif isinstance(item, dict):
            for key, nested in item.items():
                at = (*path, str(key))
                if isinstance(key, str) and "\x00" in key:
                    report(".".join(at))
                walk(nested, at)
        elif isinstance(item, (list, tuple)):
            for index, nested in enumerate(item):
                walk(nested, (*path, str(index)))

    walk(value, ())
    return errors


def has_nul(value: object) -> bool:
    """True when any string in the value, keys included, carries a NUL."""
    return bool(nul_errors(value))
