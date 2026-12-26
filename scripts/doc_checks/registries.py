"""Manifest-backed citations in docs: Makefile targets and source API routes.

These citations name an entry in a registry (the root `Makefile` or `openapi.json`) rather than a
file path. A doc that names one a reader can type must name one the registry defines.
`scripts/check_doc_citations.py` owns the sweep and its floors; this module keeps the two
registry checks beside each other and out of that gate's size budget.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import explain_targets  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = re.compile(
    r"(?<![\w/])Makefile(?:::(?P<target>[A-Za-z0-9_.-]+)(?![:\w])|:(?P<line>\d+)(?!\w))"
)

SOURCE_ROUTE = re.compile(
    r"`(?P<method>GET|POST|PUT|PATCH|DELETE) (?P<path>/v1/sources(?:/[^`\s]*)?)`"
)
HISTORICAL_ROUTE_DOCS = ("docs/archive/", "docs/mockups/")


def _targets(root: Path) -> set[str] | None:
    """Every name `make` accepts here, or None without a readable Makefile.

    The parser is `scripts/explain_targets.makefile_targets`, the one owner of what a target is,
    so this sweep and `make explain` cannot disagree about which names exist. None is not
    `set()`: a tree with no Makefile is not a tree whose targets are all missing.
    """
    try:
        text = (root / "Makefile").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return set(explain_targets.makefile_targets(text))


def check_makefile(
    root: Path, doc: Path, number: int, match: re.Match[str]
) -> tuple[str, int, str, str] | None:
    """A target citation must name a target; a line citation is fragile and says so."""
    where = (doc.relative_to(root).as_posix(), number, match.group(0))
    if match.group("line"):
        return (*where, "fragile: cite the target (`Makefile::verify-fast`), not a line")
    targets = _targets(root)
    if targets is None:
        return (*where, "this tree has no readable Makefile")
    return None if match.group("target") in targets else (*where, "no such target")


def _route_key(path: str) -> str:
    """Name-normalized route path: `{id}` and `{source_id}` are one shape."""
    clean = path.split("?", 1)[0].split("#", 1)[0]
    return re.sub(r"\{[^}]+\}", "{}", clean)


def _openapi_routes(root: Path) -> dict[str, set[str]] | None:
    """The mounted routes in `openapi.json`, keyed by normalized path; None if absent."""
    target = root / "openapi.json"
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    paths = data.get("paths") if isinstance(data, dict) else None
    if not isinstance(paths, dict):
        return {}
    methods = {"get", "post", "put", "patch", "delete"}
    routes: dict[str, set[str]] = {}
    for path, operations in paths.items():
        if not isinstance(path, str) or not isinstance(operations, dict):
            continue
        routes.setdefault(_route_key(path), set()).update(
            method.lower() for method in operations if method.lower() in methods
        )
    return routes


def route_findings(root: Path, documents: Iterable[Path]) -> list[tuple[str, int, str, str]]:
    """Source routes named in live docs that `openapi.json` does not mount.

    The route is compared against the declared endpoint owner with placeholder names normalized;
    the check is focused on `/v1/sources` until the derived OpenAPI refresh catches up with the
    paper routes. Historical archive and mockup pages name retired interfaces and are skipped.
    """
    routes = _openapi_routes(root)
    if routes is None:
        return []
    found: list[tuple[str, int, str, str]] = []
    for doc in documents:
        relative = doc.relative_to(root).as_posix()
        if relative.startswith(HISTORICAL_ROUTE_DOCS):
            continue
        text = doc.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), 1):
            for match in SOURCE_ROUTE.finditer(line):
                method = match.group("method")
                path = match.group("path")
                if method.lower() not in routes.get(_route_key(path), set()):
                    found.append((relative, number, f"{method} {path}", "no such OpenAPI route"))
    return found
