"""The UNHOMED family reports: names shared across Svelte components and Python modules.

Reports only; it moves nothing. A family is two or more members sharing the last word of their
name — components by CamelCase (`Card`: `ReaderCard.svelte`, `SourceCard.svelte`) and Python
modules by the last `_`-separated word of the filename stem (`plan`: `composition/plan.py`,
`curated/editor/plan.py`, `curated/flow/plan.py`; `memo`: `breaks_memo.py`, `render_memo.py`). A
shared word is the question "does this already exist?" that `make find TERM=<term>` cannot be
asked until a lane knows the word.

What it cannot see, and never claims: whether the shared word means the same concept (two
`Sheet.svelte` can be one concept built twice or two unrelated sheets); dynamic imports or
`importlib`; untracked files unless the caller measured the working index; and re-exports through
a package `__init__.py`. Consumer counts come from the caller's import graph, not a text search.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the index row shape lives in concepts.py; no runtime import (it imports us)
    from concepts import Concept  # pyrefly: ignore[missing-import]

#: A component's words: `SourceSettingsCard` -> `Source`, `Settings`, `Card`.
CAMEL = re.compile(r"[A-Z][a-z0-9]*")
#: A Python module stem's words: `page_plan` -> `page`, `plan`.
STEM_WORDS = re.compile(r"[A-Za-z0-9]+")


def consumers_text(count: int) -> str:
    """How to read the number: one consumer is a reason not to promote, not a score."""
    if count == 1:
        return "1 consumer — keep it inline unless a second appears"
    return f"{count} consumers"


def families(rows: Iterable[Concept]) -> int:
    """Components sharing a last CamelCase word: the same concept, built twice. Reports only."""
    components = [one for one in rows if one.kind == "component"]
    groups: dict[str, list[Concept]] = {}
    for one in components:
        words = CAMEL.findall(one.name)
        if words:
            # A single-word name is its own family: two `Sheet.svelte` in two folders is exactly
            # the defect this reports, and a family of one is filtered out below.
            groups.setdefault(words[-1], []).append(one)
    shared = {word: group for word, group in groups.items() if len(group) >= 2}
    print(
        f"{len(shared)} families with 2+ members over {len(components)} components — UNHOMED "
        "signal. This reports; it moves nothing."
    )
    for word in sorted(shared, key=lambda key: (-len(shared[key]), key)):
        group = shared[word]
        print(f"\n{word} {len(group)}")
        for one in sorted(group, key=lambda item: item.path):
            print(f"  {one.path} ({consumers_text(one.consumers)})")
    return 0


def families_py(paths: Iterable[str], consumers: Callable[[str], int]) -> int:
    """Python modules sharing a last stem word: the UNHOMED signal for the backend half.

    `paths` is the measured tree; `consumers(path)` returns the number of files that import the
    module. The caller owns both, so this stays a report over facts it is handed.
    """
    modules = sorted(
        path
        for path in paths
        if path.startswith("backend/app/")
        and path.endswith(".py")
        and not path.endswith("__init__.py")
    )
    groups: dict[str, list[str]] = {}
    for path in modules:
        stem = path.rsplit("/", 1)[-1].removesuffix(".py")
        words = STEM_WORDS.findall(stem)
        if words:
            groups.setdefault(words[-1], []).append(path)
    shared = {word: group for word, group in groups.items() if len(group) >= 2}
    print(
        f"{len(shared)} families with 2+ members over {len(modules)} modules — UNHOMED "
        "signal. This reports; it moves nothing."
    )
    for word in sorted(shared, key=lambda key: (-len(shared[key]), key)):
        group = shared[word]
        print(f"\n{word} {len(group)}")
        for path in group:
            print(f"  {path} ({consumers_text(consumers(path))})")
    return 0
