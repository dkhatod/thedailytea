#!/usr/bin/env python
"""The concept index: what already exists, measured from the tree.

ADR-0190 stage 0. A lane asked to "add a card to settings" had nowhere to look: five `*Card`
components, two `Sheet.svelte` in different folders, and no `ui/`. It grepped, found three cards,
assumed they were local, and wrote a fourth. This script makes that question one call:

    make find TERM=card              # is there already a thing for this?
    make concepts                    # check the ledger (scripts/concepts.json + docs/concepts.md) against HEAD
    make concepts ARGS=--write       # regenerate the ledger and its index from HEAD
    make concepts ARGS=--families    # families with >= 2 members: the UNHOMED signal

**Which tree it measures** is `tree_source`: the commit by default, the working index behind
`--worktree` (`--find` and `--families` always read the index). That is one decision in one place.

The detector reports and never moves a file: naming a concept is a judgement, and the ≥2 rule in
the ADR decides *when* something is a concept, not this script.

A concept here is a Python class or module-level function another file imports, a Svelte component,
a documented SQL fragment in the harness's report package, and a named report spec. The readers
that find them live in `concept_scan.py`; this module decides what a concept is and prints it.

What this index cannot see, and therefore never claims:

* **barrel re-exports** — `from pkg import Foo` where `pkg/__init__.py` re-exports `Foo` credits
  `pkg`, not the module that defines it, so the definition can look consumer-less;
* **`$lib/` aliasing outside `frontend/src/lib`** and any import path a bundler resolves but a
  string does not (`~`, tsconfig `paths`, package `exports`);
* **dynamic imports** — `importlib.import_module`, `getattr(module, name)`, `__import__`, Vite's
  `import.meta.glob`, Svelte `{#await import(...)}`;
* **untracked files** — nothing new is visible until it is committed; `--worktree` measures the
  index, and a run that measures `HEAD` names the files it left out;
* **plugins** — loaded by path at startup, never imported by name, so they have no import edges;
* **TypeScript modules** — read for a component's consumers, never indexed as concepts themselves.

Counting rules, so a number can be argued with: a consumer is a distinct file that imports the name
(`from m import Name`, aliases included) or uses it qualified through an import alias
(`import m as x` … `x.Name`). Text matches outside an import are not consumers.

Usage: `python scripts/concepts.py [--check | --write | --find TERM | --families] [--worktree]`.
The ledger is data in `scripts/concepts.json`; `docs/concepts.md` is the short generated index.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import concept_scan  # pyrefly: ignore[missing-import]
import tree_source  # pyrefly: ignore[missing-import]
from concept_scan import (  # pyrefly: ignore[missing-import]
    area_of,
    first_sentence,
    flatten_comment,
    logical_imports,
    module_index,
    purpose_from_comment,
    resolve,
    resolves_to,
    specifiers,
    split_names,
)

ROOT = Path(__file__).resolve().parents[1]
CONCEPTS_JSON = ROOT / "scripts" / "concepts.json"
CONCEPTS_MD = ROOT / "docs" / "concepts.md"
CACHE = ROOT / ".cache" / "concepts.json"

#: Where a Python definition counts as a concept. Test trees are consumers, never concepts.
CONCEPT_ROOTS = ("backend/app/", "harness/bin/", "plugins/", "scripts/")

#: The harness's canned-SQL package: its constants are fragments and its instances are specs.
REPORT_SQL = "harness/bin/tdt_test_visibility/reports_sql/"

DOTTED = re.compile(r"(?<![\w.])(?:[A-Za-z_]\w*\.)+[A-Za-z_]\w*")
CAMEL = re.compile(r"[A-Z][a-z0-9]*")


@dataclass(frozen=True)
class Concept:
    """One row of the ledger: a thing that already exists, and how much of the tree uses it."""

    name: str
    path: str
    symbol: str
    kind: str
    purpose: str
    consumers: int
    lines: int
    area: str
    #: The files behind `consumers`, sorted: a count a reader cannot expand is why lanes still
    #: grep. Empty on a row written before this field existed -- `cached_index` rebuilds those.
    consumer_files: tuple[str, ...] = ()


@dataclass
class Survey:
    """Every tracked text, and the import graph read out of it."""

    texts: dict[str, str]
    #: defining file -> the files that import something from it
    imported_by: dict[str, set[str]] = field(default_factory=dict)
    #: importer file -> {(defining file, imported name)}
    from_names: dict[str, set[tuple[str, str]]] = field(default_factory=dict)
    #: importer file -> [(imported file, the dotted prefix its uses are written with)]
    aliases: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    #: importer file -> the dotted tokens it writes (`x.Name`, `a.b.c.Name`); filled on demand
    dotted: dict[str, set[str]] = field(default_factory=dict)


# `harness/core` is a package, not a sibling: the root goes on the path first (same rule as
# scripts/mutation_probe.py). pyrefly owns its own search path in pyproject.
sys.path.insert(0, str(ROOT))


def tracked_files() -> list[str]:
    """Every file this run measures, repo-relative: `HEAD`'s tree unless `--worktree` says else."""
    return tree_source.files(ROOT)


#: What `survey` reads: the text kinds that can define or import a concept.
TEXT_SUFFIXES = (".py", ".svelte", ".ts")


def _span(node: ast.stmt | ast.expr) -> int:
    """How many lines a definition covers. `end_lineno` is absent on a synthetic node only."""
    return (node.end_lineno or node.lineno) - node.lineno + 1


def _parse(text: str, path: str) -> ast.Module:
    """`ast.parse` behind a name, so a test can prove how many files a run parses."""
    return ast.parse(text)


def survey() -> Survey:
    """Read every text this run measures once, then the import graph out of it."""
    texts = tree_source.texts(ROOT, [p for p in tracked_files() if p.endswith(TEXT_SUFFIXES)])
    modules = module_index([path for path in texts if path.endswith(".py")])
    found = Survey(texts=texts)
    for path, text in texts.items():
        if not path.endswith(".py"):
            continue
        for statement in logical_imports(text):
            head = statement.split(" import ", 1)
            module = head[0].split(None, 1)[1].strip() if " " in head[0] else ""
            if head[0].strip().startswith("from "):
                target = resolve(module, path, modules)
                if target is None:
                    continue
                found.imported_by.setdefault(target, set()).add(path)
                for name, _alias in split_names(head[1] if len(head) > 1 else ""):
                    found.from_names.setdefault(path, set()).add((target, name))
            else:
                clause = head[0].strip()[len("import ") :]
                for piece in clause.split(","):
                    name, _, renamed = piece.strip().partition(" as ")
                    target = resolve(name.strip(), path, modules)
                    if target is None:
                        continue
                    found.imported_by.setdefault(target, set()).add(path)
                    # `import a.b.c as x` writes uses as `x.Name`; `import a.b.c` writes
                    # `a.b.c.Name`, so the prefix kept is the one the source actually spells.
                    prefix = renamed.strip() or name.strip()
                    found.aliases.setdefault(path, []).append((target, prefix))
    return found


def dotted_uses(surveyed: Survey, importer: str) -> set[str]:
    """The dotted tokens one file writes, read once and remembered for the rest of the run."""
    cached = surveyed.dotted.get(importer)
    if cached is None:
        cached = set(DOTTED.findall(surveyed.texts.get(importer, "")))
        surveyed.dotted[importer] = cached
    return cached


def consumer_names(surveyed: Survey, path: str, name: str) -> set[str]:
    """The files that import the name, or use it through an import alias."""
    found: set[str] = set()
    for importer in surveyed.imported_by.get(path, ()):
        if importer == path:
            continue
        if (path, name) in surveyed.from_names.get(importer, set()):
            found.add(importer)
            continue
        prefixes = [
            prefix for target, prefix in surveyed.aliases.get(importer, ()) if target == path
        ]
        if prefixes:
            used = dotted_uses(surveyed, importer)
            if any(f"{prefix}.{name}" in used for prefix in prefixes):
                found.add(importer)
    return found


# --- concepts from the tree ---------------------------------------------------


def python_concepts(surveyed: Survey) -> list[Concept]:
    """Classes and module-level functions that another file imports."""
    wanted: dict[str, set[str]] = {}
    for pairs in surveyed.from_names.values():
        for target, name in pairs:
            if target.startswith(CONCEPT_ROOTS):
                wanted.setdefault(target, set()).add(name)
    # A name reached only as `alias.Name` is a concept too: the import is of the module, but the
    # reader's question is about the name.
    for importer, targets in surveyed.aliases.items():
        for target, prefix in targets:
            if not target.startswith(CONCEPT_ROOTS):
                continue
            head = f"{prefix}."
            for token in dotted_uses(surveyed, importer):
                member = token[len(head) :] if token.startswith(head) else ""
                if member.isidentifier():
                    wanted.setdefault(target, set()).add(member)
    found: list[Concept] = []
    for path, names in sorted(wanted.items()):
        text = surveyed.texts.get(path)
        if text is None:
            continue
        try:
            tree = _parse(text, path)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                kind = "class"
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                kind = "function"
            else:
                continue
            if node.name not in names:
                continue
            who = sorted(consumer_names(surveyed, path, node.name))
            found.append(
                Concept(
                    name=node.name,
                    path=path,
                    symbol=node.name,
                    kind=kind,
                    purpose=first_sentence(ast.get_docstring(node) or ""),
                    consumers=len(who),
                    consumer_files=tuple(who),
                    lines=_span(node),
                    area=area_of(path),
                )
            )
    return found


def component_importers(surveyed: Survey) -> dict[str, set[str]]:
    """Component path -> the `.svelte`/`.ts` files that import it.

    The closest thing this tree has to a render tree, and not one: it says who *may* mount a
    component, never which page renders it with which props. `scripts/who.py` prints that
    difference rather than letting importers stand in for renderers.
    """
    imported_by: dict[str, set[str]] = {}
    for importer, text in surveyed.texts.items():
        if not importer.endswith((".svelte", ".ts")):
            continue
        for specifier in specifiers(text):
            target = resolves_to(specifier, importer, surveyed.texts)
            if target and target.endswith(".svelte") and target != importer:
                imported_by.setdefault(target, set()).add(importer)
    return imported_by


def component_concepts(surveyed: Survey) -> list[Concept]:
    """Every Svelte component, purposed by its leading docblock or its first comment."""
    imported_by = component_importers(surveyed)
    found: list[Concept] = []
    for path, text in sorted(surveyed.texts.items()):
        if not path.endswith(".svelte"):
            continue
        name = path.rsplit("/", 1)[-1][: -len(".svelte")]
        if name.startswith("+"):
            continue  # a route: its name is the router's, not a concept
        script = concept_scan.SVELTE_SCRIPT_DOC.search(text)
        comment = script or concept_scan.HTML_COMMENT.search(text)
        who = sorted(imported_by.get(path, ()))
        found.append(
            Concept(
                name=name,
                path=path,
                symbol=name,
                kind="component",
                purpose=first_sentence(flatten_comment(comment.group(1))) if comment else "",
                consumers=len(who),
                consumer_files=tuple(who),
                lines=len(text.splitlines()),
                area=area_of(path),
            )
        )
    return found


def _top_level(tree: ast.Module) -> list[tuple[ast.stmt, list[str]]]:
    """Each top-level statement with the names it binds."""
    out: list[tuple[ast.stmt, list[str]]] = []
    for node in tree.body:
        names: list[str] = []
        if isinstance(node, ast.Assign):
            names = [one.id for one in node.targets if isinstance(one, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        if names:
            out.append((node, names))
    return out


def sql_concepts(surveyed: Survey) -> list[Concept]:
    """The documented SQL fragments in the report package: the pieces another report reuses."""
    found: list[Concept] = []
    for path, text in sorted(surveyed.texts.items()):
        if not path.startswith(REPORT_SQL) or not path.endswith(".py"):
            continue
        try:
            tree = _parse(text, path)
        except SyntaxError:
            continue
        lines = text.splitlines()
        for node, names in _top_level(tree):
            value = getattr(node, "value", None)
            if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
                continue
            if not concept_scan.SQL_VERB.search(value.value) and "(" not in value.value:
                continue
            # Only a constant whose own `#:` comment is attached above it is a fragment someone is
            # meant to reuse; an undocumented private constant is that report's own body.
            purpose = purpose_from_comment("\n".join(lines[: node.lineno - 1]))
            if not purpose:
                continue
            for name in names:
                who = consumer_names(surveyed, path, name)
                found.append(
                    Concept(
                        name=name,
                        path=path,
                        symbol=name,
                        kind="sql",
                        purpose=purpose,
                        consumers=len(who),
                        consumer_files=tuple(sorted(who)),
                        lines=_span(node),
                        area=area_of(path),
                    )
                )
    return found


def spec_concepts(surveyed: Survey) -> list[Concept]:
    """Named report specs: one concept per dict entry, purposed by the spec's own description."""
    found: list[Concept] = []
    for path, text in sorted(surveyed.texts.items()):
        if not path.startswith(REPORT_SQL) or not path.endswith(".py"):
            continue
        try:
            tree = _parse(text, path)
        except SyntaxError:
            continue
        for node, names in _top_level(tree):
            value = getattr(node, "value", None)
            if not isinstance(value, ast.Dict):
                continue
            for key, call in zip(value.keys, value.values, strict=True):
                if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
                    continue
                if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                    continue
                if call.func.id != "ReportSpec":
                    continue
                description = call.args[1] if len(call.args) > 1 else None
                purpose = (
                    first_sentence(description.value)
                    if isinstance(description, ast.Constant) and isinstance(description.value, str)
                    else ""
                )
                who = _files_naming(surveyed, path, key.value)
                found.append(
                    Concept(
                        name=key.value,
                        path=path,
                        symbol=names[0],
                        kind="spec",
                        purpose=purpose,
                        consumers=len(who),
                        consumer_files=who,
                        lines=_span(call),
                        area=area_of(path),
                    )
                )
    return found


def _files_naming(surveyed: Survey, path: str, name: str) -> tuple[str, ...]:
    """The other files that carry the name as a string: a spec is looked up, never imported."""
    quoted = f'"{name}"'
    return tuple(
        sorted(
            other
            for other, text in surveyed.texts.items()
            if other != path and other.endswith(".py") and quoted in text
        )
    )


def index() -> list[Concept]:
    """Every concept in the tree, in one stable order."""
    surveyed = survey()
    found = [
        *python_concepts(surveyed),
        *component_concepts(surveyed),
        *sql_concepts(surveyed),
        *spec_concepts(surveyed),
    ]
    return sorted(found, key=lambda one: (one.area, -one.consumers, one.name, one.path))


INDEX_HEADER = """# Concepts

<!-- GENERATED by scripts/concepts.py. Regenerate with `make concepts ARGS=--write`; do not edit. -->

What this tree already has is a ledger of data, not a page to read: **{shared} shared concepts**
(≥2 consumers) out of {total} indexed, grouped by area and ordered by use, in
`scripts/concepts.json`. A lane's first question — *does a thing for this already exist?* — is
answered by querying it:

- `make find TERM=<term>` — exact name, then prefix, then purpose words; searches all {total}.
- `make concepts ARGS=--families` — components sharing a last word (the UNHOMED signal).
- `make concepts` — check the ledger against the tree; `ARGS=--write` regenerates it.
- {inline} single-consumer names stay inline until a second consumer appears
  ([ADR-0190](adr/0190-concepts-have-homes.md) §3).

## What the ledger cannot see

An index that claims completeness it lacks is worse than none: barrel re-exports; `$lib/` aliasing
outside `frontend/src/lib`, `~`, tsconfig `paths` and package `exports`; dynamic imports
(`importlib.import_module`, `getattr`, `import.meta.glob`); untracked files (`--worktree`
measures the index); plugins loaded by path; TypeScript modules (read for consumers, never indexed
as concepts).

Counting: a consumer is a distinct file that imports the name or uses it as `alias.Name` through
an import alias; a text match outside an import is not one. Specs are looked up by string name.
The ledger is owned by `scripts/concepts.py`; the rows live in `scripts/concepts.json`.
"""


def render_data(found: list[Concept]) -> str:
    """The ledger as data: one row per shared concept, grouped by area and ordered by use."""
    shared = sorted(
        (one for one in found if one.consumers >= 2),
        key=lambda one: (one.area, -one.consumers, one.name, one.path),
    )
    document = {
        "schema": 1,
        "generated_by": "scripts/concepts.py",
        "counts": {
            "shared": len(shared),
            "inline": len(found) - len(shared),
            "total": len(found),
        },
        "concepts": [
            {
                "name": one.name,
                "kind": one.kind,
                "path": one.path,
                "symbol": one.symbol,
                "area": one.area,
                "purpose": one.purpose,
                "consumers": one.consumers,
                "lines": one.lines,
            }
            for one in shared
        ],
    }
    return json.dumps(document, indent=1, ensure_ascii=False) + "\n"


def render_index(found: list[Concept]) -> str:
    """The short Markdown index: what the ledger is, how to regenerate it, and where it lives."""
    shared = sum(1 for one in found if one.consumers >= 2)
    return INDEX_HEADER.format(shared=shared, inline=len(found) - shared, total=len(found))


def write() -> int:
    """Render the ledger from the tree into scripts/concepts.json and docs/concepts.md."""
    found = index()
    CONCEPTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    CONCEPTS_JSON.write_text(render_data(found), encoding="utf-8")
    CONCEPTS_MD.parent.mkdir(parents=True, exist_ok=True)
    CONCEPTS_MD.write_text(render_index(found), encoding="utf-8")
    shared = sum(1 for one in found if one.consumers >= 2)
    print(f"scripts/concepts.json: {shared} shared concepts from {len(found)} in the index")
    return 0


def _file_text(path: Path) -> str | None:
    """One ledger file as this run sees it: `HEAD`'s copy, or the disk copy in `--worktree`.

    A neighbour's uncommitted `--write` leaves a foreign ledger on disk; comparing against that
    would turn a clean revision red for rows nobody committed.
    """
    if not tree_source.working_index(ROOT) and path.is_relative_to(ROOT):
        # a path HEAD does not carry answers None, and a missing ledger is a stale one
        return tree_source.one(ROOT, path.relative_to(ROOT).as_posix())
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


def check() -> int:
    """Exit 1 when the committed ledger or its index is not what the measured revision renders."""
    found = index()
    expected = (
        (CONCEPTS_JSON, render_data(found)),
        (CONCEPTS_MD, render_index(found)),
    )
    for path, rendered in expected:
        written = _file_text(path)
        if written is None:
            print(f"{_rel(path)} is missing — run `make concepts ARGS=--write`")
            return 1
        if written != rendered:
            print(
                f"{_rel(path)} is stale — run `make concepts ARGS=--write` and commit the result"
            )
            return 1
    print("scripts/concepts.json and docs/concepts.md: the ledger matches the tree")
    return 0


def _signature() -> str:
    """The identity of what this run measured: `HEAD`'s commit, or the files' sizes and stamps."""
    if not tree_source.working_index(ROOT):
        return f"head:{tree_source.head(ROOT)}"
    digest = hashlib.sha256()
    for path in tracked_files():
        digest.update(path.encode())
        try:
            stat = (ROOT / path).stat()
        except OSError:
            continue
        digest.update(f"{stat.st_size}:{stat.st_mtime_ns}".encode())
    return digest.hexdigest()


def cached_index() -> list[Concept]:
    """The index, rebuilt only when a tracked file changed. A find must feel free."""
    signature = _signature()
    try:
        payload = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        payload = None
    if isinstance(payload, dict) and payload.get("signature") == signature:
        try:
            rows = [Concept(**row) for row in payload["concepts"]]
        except (KeyError, TypeError, ValueError):
            rows = []
        # A row that counts consumers it cannot name was written before this field existed. Serving
        # it would print a number nobody can expand, which is the defect `find` was asked to fix.
        if rows and all(one.consumers == 0 or one.consumer_files for one in rows):
            return rows
    found = index()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(
        json.dumps({"signature": signature, "concepts": [asdict(one) for one in found]}),
        encoding="utf-8",
    )
    return found


def _consumers_text(count: int) -> str:
    """How to read the number: one consumer is a reason not to promote, not a score."""
    if count == 1:
        return "1 consumer — keep it inline unless a second appears"
    return f"{count} consumers"


def _who_text(one: Concept, limit: int = 6) -> str:
    """The files behind the count, so the reader does not have to grep for what we just counted."""
    if not one.consumer_files:
        return ""
    shown = list(one.consumer_files[:limit])
    rest = len(one.consumer_files) - len(shown)
    return "    who: " + ", ".join(shown) + (f" (+{rest} more)" if rest else "")


def _tier(one: Concept, term: str) -> int | None:
    """How well a concept answers the question, best first. None is no answer.

    A whole CamelCase word that equals the term (`CaptureCard` for "card") is stronger evidence
    than the letters appearing inside a longer word (`discard`), and both beat a word that only
    appears in the purpose. A two-word question (`reason kind`) is answered when every word lands
    on the same row.
    """
    name = one.name.lower()
    purpose = one.purpose.lower()
    if name == term:
        return 0
    if term in {word.lower() for word in CAMEL.findall(one.name)}:
        return 1
    if name.startswith(term):
        return 2
    if term in name:
        return 3
    if term in purpose:
        return 4
    if len(term.split()) > 1 and all(word in f"{name} {purpose}" for word in term.split()):
        return 5
    return None


def rank(term: str, found: list[Concept]) -> list[Concept]:
    """Exact name, then prefix, then inside the name, then the purpose; use breaks ties."""
    asked = " ".join(term.split()).lower()
    scored = [(tier, one) for one in found if (tier := _tier(one, asked)) is not None]
    scored.sort(key=lambda pair: (pair[0], -pair[1].consumers, pair[1].name))
    return [one for _tier_number, one in scored]


def find(term: str, limit: int = 10) -> int:
    """Answer *is there already a thing for this?* in one call."""
    found = cached_index()
    hits = rank(term, found)
    if not hits:
        print(f'no concept matches "{term}" in {len(found)} concepts.')
        print(
            "If it does not exist, build it inline and name it: one consumer is not a concept yet."
        )
        return 0
    print(f'{len(hits)} matching "{term}" of {len(found)} concepts\n')
    for one in hits[:limit]:
        where = f"{one.path}::{one.symbol}" if one.kind != "component" else one.path
        print(f"{one.name} · {_consumers_text(one.consumers)} · {where}")
        print(f"    {one.purpose or '— no purpose line; say what it is for (ADR-0190 §2)'}")
        if who_text := _who_text(one):
            print(who_text)
    if len(hits) > limit:
        print(f'\n{len(hits) - limit} more; ARGS="--find {term} --limit 50" shows them')
    return 0


def families() -> int:
    """Components sharing a last CamelCase word: the same concept, built twice. Reports only."""
    components = [one for one in cached_index() if one.kind == "component"]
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
            print(f"  {one.path} ({_consumers_text(one.consumers)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--find", metavar="TERM", help="ranked search over the index")
    parser.add_argument("--limit", type=int, default=10, help="hits to print with --find")
    parser.add_argument(
        "--check", action="store_true", help="exit 1 when the concepts ledger is stale"
    )
    parser.add_argument("--families", action="store_true", help="components sharing a last word")
    parser.add_argument(
        "--write",
        action="store_true",
        help="regenerate scripts/concepts.json and docs/concepts.md (the only mode that writes tracked files)",
    )
    parser.add_argument(
        "--worktree",
        action="store_true",
        help="measure the working index (staged files) instead of HEAD; for a lane about to commit",
    )
    options = parser.parse_args(argv)
    # `find` and `families` answer *what is in front of me right now*, so they read the working
    # index; the two modes that decide green or write a tracked file measure the revision.
    tree_source.WORKING_INDEX = options.worktree or bool(options.find or options.families)
    if note := tree_source.unmeasured_note(ROOT, TEXT_SUFFIXES):
        print(note, file=sys.stderr)
    if options.find:
        return find(options.find, options.limit)
    if options.families:
        return families()
    if options.write:
        return write()
    # Default: CHECK, never write. A no-arg form that rewrites a tracked file destroys another
    # lane's uncommitted regeneration -- it happened twice on 14 Dec, once to the integrator while
    # it was checking a red. Writing requires the flag that says so.
    return check()


if __name__ == "__main__":
    sys.exit(main())
