"""SQL predicate analysis for the static tenant-scope guard."""

from __future__ import annotations

import re

SQL_KEYWORDS = frozenset(
    {
        "as",
        "on",
        "where",
        "join",
        "left",
        "right",
        "inner",
        "outer",
        "cross",
        "full",
        "group",
        "order",
        "limit",
        "offset",
        "union",
        "using",
        "and",
        "or",
        "set",
        "returning",
        "values",
        "select",
        "from",
        "lateral",
    }
)
_BIND = r"(?<!:):[a-z_][a-z0-9_]*|%\([a-z_][a-z0-9_]*\)s|\?|\$\d+"
_STOP = (
    r"\b(?:group\s+by|order\s+by|limit|offset|returning|union|"
    r"for\s+(?:update|share))\b"
)
_USER_BIND = (
    rf"(?:[a-z_][a-z0-9_]*\.)?user_id\s*(?:=|!=|<>)\s*(?:any\s*\(\s*)?(?:{_BIND})"
    rf"|(?:{_BIND})\s*(?:=|!=|<>)\s*(?:[a-z_][a-z0-9_]*\.)?user_id"
    rf"|(?:[a-z_][a-z0-9_]*\.)?user_id\s+(?:not\s+)?in\s*\(\s*(?:{_BIND})"
    r"|(?:=|!=|<>)\s*:user_id\b"
)


def clean_sql(sql: str) -> str:
    without_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    without_line = re.sub(r"--[^\n]*", " ", without_block)
    return re.sub(r"'(?:''|[^'])*'", "''", without_line)


def _segments(cleaned: str) -> list[str]:
    out: list[str] = []
    for match in re.finditer(r"\b(?:where|on)\b", cleaned, re.I):
        tail = cleaned[match.end() :]
        stop = re.search(_STOP, tail, re.I | re.S)
        out.append(tail[: stop.start()] if stop else tail)
    return out


def predicate_has_user_id(cleaned: str) -> bool:
    return any(re.search(_USER_BIND, segment, re.I) for segment in _segments(cleaned))


def insert_scoped(cleaned: str) -> bool:
    lower = cleaned.lower().lstrip()
    return lower.startswith("insert") and bool(
        re.search(r"\buser_id\b", lower) and re.search(_BIND, lower)
    )


def table_refs(cleaned: str) -> list[tuple[str, str | None]]:
    refs: list[tuple[str, str | None]] = []
    for match in re.finditer(
        r"\b(?:FROM|JOIN|UPDATE|INSERT\s+INTO|DELETE\s+FROM)\s+([a-z_][a-z0-9_]*)"
        r"(?:\s+(?:AS\s+)?([a-z_][a-z0-9_]*))?",
        cleaned,
        flags=re.I,
    ):
        table = match.group(1).lower()
        alias = match.group(2)
        if alias is not None and alias.lower() in SQL_KEYWORDS:
            alias = None
        refs.append((table, alias.lower() if alias else None))
    return refs


def _bound_qualifiers(
    cleaned: str, qualifiers: dict[str, str], tables: dict[str, bool]
) -> set[str]:
    owned = {qualifier for qualifier, table in qualifiers.items() if tables.get(table)}
    bound: set[str] = set()
    edges: list[tuple[set[str], set[str]]] = []

    def names(token: str) -> set[str]:
        return {token.split(".", 1)[0]} if "." in token else set(owned)

    forms = (
        rf"((?:[a-z_][a-z0-9_]*\.)?user_id)\s*(?:=|!=|<>)\s*(?:any\s*\(\s*)?(?:{_BIND})",
        rf"(?:{_BIND})\s*(?:=|!=|<>)\s*((?:[a-z_][a-z0-9_]*\.)?user_id)",
        rf"((?:[a-z_][a-z0-9_]*\.)?user_id)\s+(?:not\s+)?in\s*\(\s*(?:{_BIND})",
    )
    for segment in _segments(cleaned):
        lower = segment.lower()
        for form in forms:
            for match in re.finditer(form, lower):
                bound |= names(match.group(1))
        for match in re.finditer(
            r"((?:[a-z_][a-z0-9_]*\.)?user_id)\s*=\s*((?:[a-z_][a-z0-9_]*\.)?user_id)\b",
            lower,
        ):
            edges.append((names(match.group(1)), names(match.group(2))))
    changed = True
    while changed:
        changed = False
        for left, right in edges:
            if left & bound and not right <= bound:
                bound |= right
                changed = True
            if right & bound and not left <= bound:
                bound |= left
                changed = True
    return bound


def pair_missing(
    cleaned: str, tables: dict[str, bool], columns: dict[str, frozenset[str]]
) -> tuple[str, ...]:
    lower = cleaned.lower()
    if lower.lstrip().startswith("insert") and re.search(r"\buser_id\b", lower):
        return ()
    refs = table_refs(cleaned)
    qualifiers = {(alias or table): table for table, alias in refs}
    bound = _bound_qualifiers(cleaned, qualifiers, tables)
    missing: list[str] = []
    for table, alias in refs:
        if not tables.get(table):
            continue
        pair = columns.get(table, frozenset()) & {"paper_id", "profile_id"}
        if not pair:
            continue
        qualifier = alias or table
        referenced = any(
            re.search(rf"\b{re.escape(qualifier)}\.{column}\b", lower)
            or re.search(rf"(?<![\w.])(?<!as ){column}\b", lower)
            for column in pair
        )
        if referenced and qualifier not in bound:
            missing.append(f"{table} {qualifier}")
    return tuple(missing)
