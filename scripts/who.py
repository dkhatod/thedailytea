#!/usr/bin/env python
"""`make who NAME=<fact>`: one name, every role it plays, from the indexes this tree already has.

A lane asking "who owns this fact?" runs six greps and still cannot see the chain. This prints the
whole of it in one call, answer first, roles indented, blind spot last:

    make who NAME=last_success_at

The three ways such a map lies, each one designed out here:

1. **An empty table is not an absence.** The lake's `route_owners` and `test_results` may hold no
   row for these files. That column prints `NOT MEASURED` with the source and its row count,
   never `0` -- `0 rows` says the lake looked and found nothing, which is a different claim from
   "no route serves this".
2. **A fact has more than one spelling.** The name as given, its snake/camel counterpart, one key
   renamed on the way out (`last_success_at=record["success_at"]`, `AS success_at`), and the
   helpers that share a line with a spelling (`lastSuccessText`). The snake name alone finds 13
   files for `last_success_at`; following the camel hop finds 16, and one of the extra three is a
   real asserter.
3. **An edge no index holds is `unproved`.** The import graph here is Python-only, so who
   *imports* a component is knowable and who *renders* it is not. The render edge prints
   `unproved (no render-tree index)` beside the importers, never a count of them.

Sources, all already on disk, nothing fetched: `git grep` (declaration sites over tracked files),
`scripts/concepts.py` (the import graph over every tracked text and every component import),
`harness/bin/seams.py` (gate exposure from `harness/harness.toml`) and the visibility lake
(`.cache/tdt-visibility`). The lake is opened read-only, and its absence is `NOT MEASURED`, never
a clean map.

Exit codes: 0 = a map printed. 1 = no tracked file carries the name, so there is nothing to map
(the names searched are printed). 2 = usage error.
"""

from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import concepts  # noqa: E402  # pyrefly: ignore[missing-import]
import tree_source  # noqa: E402  # pyrefly: ignore[missing-import]
import verdict_sources  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: A lane asks *who uses the component I just wrote*, and a component it has not committed yet is
#: the usual case, so this reader measures the checkout. The ledger's default is `HEAD`.
tree_source.WORKING_INDEX = True

LAKE = Path(".cache") / "tdt-visibility" / "visibility.duckdb"
#: The wire contract: the schema and the client generated from it.
CONTRACT = ("openapi.json", "frontend/src/lib/api/generated/")
#: Never evidence of use: `docs/concepts.md` is generated from the tree, and this tool and its
#: test name a fact in order to measure it. A measuring instrument that counted itself would move
#: every number it reports each time it was documented.
SELF = Path(__file__).resolve().relative_to(ROOT).as_posix()
GENERATED = ("docs/concepts.md", SELF, f"scripts/tests/test_{Path(SELF).stem}.py")
#: `last_success_at=record["success_at"]`: the value named twice, once under a key a name-grep
#: cannot cross. Built per spelling, so an assertion that merely *reads* a key is not a rename.
HOP = r'["\']?{name}["\']?\s*[:=]\s*\w+\[\s*["\'](\w+)["\']\s*\]'
TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
#: Roles in the order a fact travels. `other` is docs, config and scripts: named, not classified.
ROLES = ("producer", "contract", "client", "renderer", "asserter", "other")
#: Files printed per role. A fact in 318 files is a real answer; 318 lines is not readable in 20 s.
ROWS = 12
#: Shortest renamed key this tool follows. `user_id=row["id"]` is a real rename, but `id` names a
#: column in 975 files: three characters or fewer is a column or a loop variable, not this fact.
MIN_KEY = 4
#: A line that *defines* a spelling, strongest evidence first: the SQL alias the value is made
#: under, a declared field, then a callable or a component. `{name}` is substituted per spelling.
DEFINING = (
    re.compile(r"\bAS\s+{name}\b", re.IGNORECASE),
    re.compile(r'^\s*"?{name}"?\s*:\s*\S'),
    re.compile(r"\b(?:def|class|function|interface|type|let|const)\s+{name}\b"),
)


# --- names a fact travels under ----------------------------------------------


def camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(word[:1].upper() + word[1:] for word in rest)


def snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


@dataclass
class Names:
    """Every name the fact is written as, why each was searched, and the lines that carry it."""

    order: list[str] = field(default_factory=list)
    kind: dict[str, str] = field(default_factory=dict)
    hits: dict[str, dict[str, list[tuple[int, str]]]] = field(default_factory=dict)
    #: A rename this tool measured but did not merge into the map: key -> the files it names.
    unfollowed: dict[str, int] = field(default_factory=dict)

    def add(self, name: str, kind: str) -> bool:
        if name in self.kind:
            return False
        self.kind[name] = kind
        self.order.append(name)
        self.hits[name] = grep(name, fixed=True)
        return True

    def files(self) -> dict[str, dict[str, list[tuple[int, str]]]]:
        """path -> spelling -> the lines naming it, over every spelling. One file, one row."""
        merged: dict[str, dict[str, list[tuple[int, str]]]] = {}
        for name in self.order:
            for path, lines in self.hits[name].items():
                merged.setdefault(path, {})[name] = lines
        return merged

    def count(self, name: str) -> int:
        return len(self.hits[name])

    def helpers(self) -> list[str]:
        return [one for one in self.order if self.kind[one] == "helper"]


def component_file(name: str, tracked: list[str]) -> str | None:
    """The component's own file. A filename is not file content, so no grep can reach it."""
    return next(
        (path for path in tracked if path.endswith(".svelte") and Path(path).stem == name), None
    )


def own_line(path: str) -> tuple[int, str]:
    """The first line that says anything, so the component's own file has a place in the map."""
    try:
        lines = (ROOT / path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return 1, "(the component's own file)"
    for number, text in enumerate(lines, start=1):
        if text.strip():
            return number, text.strip()[:110]
    return 1, "(the component's own file)"


def grep(pattern: str, *, fixed: bool) -> dict[str, list[tuple[int, str]]]:
    """One bounded `git grep` over tracked files: no repository walk, no `.venv`, no network."""
    # `-I` skips binary files: git prints `Binary file X matches` for those, which is not a role.
    flags = ["-n", "-w", "-F", "-I"] if fixed else ["-n", "-E", "-I"]
    ran = proc.run(
        ("git", "grep", *flags, pattern, "--", ".", *(f":!{one}" for one in GENERATED)),
        cwd=ROOT,
        timeout=60,
    )
    if ran.code not in (0, 1):  # 1 is "no match", a measured absence; anything else is not a map
        raise RuntimeError(f"git grep {pattern!r} failed ({ran.code}): {ran.stderr.strip()[:200]}")
    found: dict[str, list[tuple[int, str]]] = {}
    for line in ran.stdout.splitlines():
        path, lineno, text = line.split(":", 2)
        found.setdefault(path, []).append((int(lineno), text.strip()[:110]))
    return found


def discover(name: str) -> Names:
    """Every name the fact travels under: as given, recased, renamed on the way out, then helpers.

    One hop only. A rename of a rename is not followed: the second alias is a different fact until
    someone proves otherwise, and a tool that keeps hopping can prove anything.
    """
    found = Names()
    found.add(name, "given")
    sibling = camel(name) if "_" in name else snake(name)
    if sibling != name:
        found.add(sibling, "camel" if "_" in name else "snake")

    for path, per_name in sorted(found.files().items()):
        if role_of(path) != "producer":
            continue  # the value is made in the backend; a test reading a key is not a rename
        for spelling, lines in per_name.items():
            rule = re.compile(HOP.format(name=re.escape(spelling)))
            for _lineno, text in lines:
                for key in rule.findall(text):
                    if len(key) < MIN_KEY:
                        found.unfollowed[key] = len(grep(key, fixed=True))
                    else:
                        found.add(key, "hop")

    # A three-word name's trailing word is its unit (`at`, `id`, `count`), so the stem is the rest
    # and a helper built on the stem shares a line with a spelling. A two-word name has no stem
    # worth chasing: `user_id` -> `user`, which is half the tree.
    words = name.split("_")
    if len(words) >= 3:
        stem = camel("_".join(words[:-1]))
        candidates: list[str] = []
        for _path, lines in grep(stem + r"[A-Z]?[A-Za-z0-9]*", fixed=False).items():
            for _lineno, text in lines:
                if not any(re.search(rf"\b{re.escape(one)}\b", text) for one in found.order):
                    continue  # a bare stem tells us nothing about this fact
                candidates.extend(token for token in TOKEN.findall(text) if token.startswith(stem))
        for token in dict.fromkeys(candidates):
            found.add(token, "helper")  # a full grep: a helper's footprint, not one lucky line
    return found


# --- what a path is in the chain ---------------------------------------------


def role_of(path: str) -> str:
    if "/tests/" in path or path.endswith((".test.ts", ".spec.ts")):
        return "asserter"
    if path in CONTRACT or path.startswith(CONTRACT[1]):
        return "contract"
    if path.endswith(".svelte"):
        return "renderer"
    if path.startswith("backend/"):
        return "producer"
    if path.startswith("frontend/src/"):
        return "client"
    return "other"


def origins(files: dict[str, dict[str, list[tuple[int, str]]]], name: str) -> list[str]:
    """The lines that define a spelling, deepest rename first: where the value is made."""
    aliased: list[str] = []
    declared: list[str] = []
    own = next(
        (path for path in files if path.endswith(".svelte") and Path(path).stem == name), None
    )
    if own:
        declared.append(f"{own}  (the component's own file)")
    for path in sorted(files):
        if role_of(path) != "producer":
            continue  # the contract declares the field; the producer is where the value is made
        for spelling, hits in files[path].items():
            escaped = re.escape(spelling)
            rules = [
                re.compile(rule.pattern.replace("{name}", escaped), rule.flags) for rule in DEFINING
            ]
            for lineno, text in hits:
                if rules[0].search(text):
                    aliased.append(f"{path}:{lineno}  {text}")
                elif any(rule.search(text) for rule in rules[1:]):
                    declared.append(f"{path}:{lineno}  {text}")
    return (aliased + declared)[:6]


# --- the indexes the tree already keeps --------------------------------------


@dataclass(frozen=True)
class Lake:
    """What the visibility lake can and cannot say about this chain."""

    path: Path
    rows: dict[str, int] = field(default_factory=dict)
    #: (route, method, the file that serves it) -- `route_owners`
    routes: tuple[tuple[str, str, str], ...] = ()
    #: test file -> the outcome of its last recorded row in `test_results`
    tested: dict[str, str] = field(default_factory=dict)

    @property
    def opened(self) -> bool:
        return bool(self.rows)


def read_lake(lake: Path) -> Lake:
    """Row counts for the tables this tool reads. A lake we could not open is unmeasured."""
    if not lake.is_file():
        return Lake(path=lake)
    try:
        import duckdb
    except ImportError:
        return Lake(path=lake)
    try:
        conn = duckdb.connect(str(lake), read_only=True)
    except (OSError, RuntimeError):
        return Lake(path=lake)
    try:
        tables = {
            one
            for (one,) in conn.execute(
                "select table_name from information_schema.tables"
            ).fetchall()
        }
        rows = {
            table: _count(conn, table)
            for table in ("route_owners", "test_results", "runs")
            if table in tables
        }
        routes = (
            tuple(conn.execute("select route, method, source_file from route_owners").fetchall())
            if "route_owners" in tables
            else ()
        )
        tested = (
            dict(conn.execute("select file, outcome from test_results").fetchall())
            if "test_results" in tables
            else {}
        )
    except (duckdb.Error, OSError, RuntimeError, ValueError):
        return Lake(path=lake)  # a corrupt or locked lake is unmeasured, never a clean zero
    finally:
        conn.close()
    return Lake(path=lake, rows=rows, routes=routes, tested=tested)


def gates(paths: list[str]) -> list[str]:
    """Gate exposure per distinct footprint: `domain/tier + N checks`, from the one loader."""
    sys.path.insert(0, str(ROOT / "harness" / "bin"))
    import seams

    groups: dict[tuple, list[str]] = {}
    for touch in seams.touched_seams(sorted(paths), root=ROOT):
        groups.setdefault((touch.domain, touch.tier, len(touch.checks)), []).append(touch.path)
    out = []
    for (domain, tier, checks), members in groups.items():
        if not domain and not tier and not checks:
            named = members[0] if len(members) == 1 else f"{len(members)} file(s)"
            out.append(f"{named} = NO seam")
            continue
        label = f"{domain or 'unmapped'}/{tier or 'no tier'}"
        label += f" + {checks} checks" if checks else ""
        rest = f" +{len(members) - 1} more" if len(members) > 1 else ""
        out.append(f"{members[0]}{rest} = {label}")
    return out


def breaks(
    files: dict[str, dict[str, list[tuple[int, str]]]], surveyed: concepts.Survey, name: str
) -> tuple[list[str], list[str]]:
    """Who breaks if this changes: measured where an index holds the edge, unproved where not."""
    component = next(
        (path for path in files if path.endswith(".svelte") and Path(path).stem == name), None
    )
    if component:
        importers = sorted(concepts.component_importers(surveyed).get(component, ()))
        return ["unproved (no render-tree index)"], importers
    carriers = [path for path in files if role_of(path) in ("producer", "contract")]
    found: dict[str, set[str]] = {}
    for path in carriers:
        for importer in surveyed.imported_by.get(path, ()):
            found.setdefault(importer, set()).add(path)
    header = [
        f"{len(found)} importer(s) of the producer/contract files"
        " (Python import graph: a .svelte or .ts import of them is not in it)"
    ]
    return header, [f"{one} <- {','.join(sorted(found[one]))}" for one in sorted(found)]


# --- the map -----------------------------------------------------------------


def peak_mb() -> float:
    """Peak resident set of this process: the cost beside the clock (STANDARD §4)."""
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024


def _count(conn, table: str) -> int:
    """One row count, or 0 for a table that is not there: a missing table is an empty one."""
    found = conn.execute(f'select count(*) from "{table}"').fetchone()  # noqa: S608 - literal
    return found[0] if found else 0


def lake_path() -> Path:
    """`.cache` is gitignored, so a lane's worktree has no lake: read the clone's, read-only.

    Among the clone's worktrees, the freshest lake wins: two lanes can hold two lakes, and the
    one written last is the one whose `runs` this answer is about. The line named `lake` prints
    which file was read, so a stale answer is never anonymous.
    """
    own = ROOT / LAKE
    if own.is_file():
        return own
    listed = proc.run(("git", "worktree", "list", "--porcelain"), cwd=ROOT, timeout=30).stdout
    found = [
        Path(line[len("worktree ") :]) / LAKE
        for line in listed.splitlines()
        if line.startswith("worktree ")
    ]
    existing = [one for one in found if one.is_file()]
    return max(existing, key=lambda one: one.stat().st_mtime) if existing else own


def lake_lines(measured: Lake, asserters: list[str], carriers: set[str]) -> list[str]:
    """The three columns only the lake can answer. Absent evidence says so; it never says zero."""
    if not measured.opened:
        return [f"  lake      NOT MEASURED — no lake at {measured.path}"]
    rows = " · ".join(f"{table} {count}" for table, count in measured.rows.items())
    out = [f"  lake      {measured.path}  read-only: {rows}"]
    if not measured.rows.get("route_owners"):
        out.append(
            "  served    NOT MEASURED — route_owners has 0 row(s): no route is recorded for these "
            "files, which is not the same as no route serving them"
        )
    else:
        serving = sorted(
            f"{method} {route} ({source})"
            for route, method, source in measured.routes
            if source in carriers
        )
        out.append(
            f"  served    {len(serving)} of {measured.rows['route_owners']} route owner row(s) "
            "name these files" + (f": {'; '.join(serving)}" if serving else "")
        )
    if not asserters:
        out.append(
            "  ran       NOT MEASURED — no asserter file in this chain to check against the lake"
        )
    else:
        # The lake records a Vitest node's path without the `frontend/` prefix
        # (`src/lib/paper/sources.test.ts`), so an exact join misses every frontend test. The rule
        # lives in `verdict_sources.executed` because the evidence gate joins the same two lists;
        # two spellings of one join is how a gate and a map start disagreeing about what ran.
        seen = [path for path in asserters if verdict_sources.executed(path, measured.tested)]
        out.append(
            f"  ran       {len(seen)} of {len(asserters)} asserter file(s) have a row in this "
            f"lake's {measured.rows.get('runs', 0)} observed run(s); "
            f"{len(asserters) - len(seen)} unmeasured"
        )
    return out


def report(name: str, *, lake: Path | None = None) -> tuple[int, list[str]]:
    """The whole map, as lines: answer first, roles indented, cost, blind spot last."""
    started = time.perf_counter()
    names = discover(name)
    files = names.files()
    own = component_file(name, concepts.tracked_files())
    if own:
        # A component's name is its filename, never a line inside it: no grep can reach it, and a
        # map that omits the component itself answers the wrong question.
        files[own] = {name: [own_line(own)]}
    if not files:
        return 1, [
            f"{name} — 0 file(s) name it: nothing to map",
            f"  searched  {', '.join(names.order)}",
            f"  not seen  {len(concepts.tracked_files())} tracked text(s); docs/concepts.md is "
            "generated from this tree, so it is never evidence either way",
        ]

    named = [one for one in names.order if names.count(one)]
    counted = (
        f"{len(files)} file(s) name it"
        if not own
        else f"{len(files) - 1} file(s) name it + its own"
    )
    lines = [
        f"{name} — {counted}, {len(named)} name(s): "
        + " · ".join(
            f"{one} {names.count(one)}"
            + (f" ({names.kind[one]})" if names.kind[one] in ("hop", "helper") else "")
            for one in named
        )
    ]
    lines.extend(
        f"  not followed  {key} ({count} file(s)): a key this short names a column, not this fact; "
        f"`make who NAME={key}` maps that"
        for key, count in names.unfollowed.items()
    )
    lines.extend(f"  origin    {one}" for one in origins(files, name))

    for role in ROLES:
        members = sorted(path for path in files if role_of(path) == role)
        if not members:
            continue  # a role nobody plays prints nothing; the header already counted the files
        lines.append(f"  {role:9} {len(members)} file(s)")
        for path in members[:ROWS]:
            numbers = sorted({n for hits in files[path].values() for n, _t in hits})
            where = ",".join(str(n) for n in numbers[:6]) + ("…" if len(numbers) > 6 else "")
            held = [one for one in names.helpers() if files[path].get(one)]
            lines.append(f"            {path}:{where}" + (f"  ({', '.join(held)})" if held else ""))
        if len(members) > ROWS:
            lines.append(
                f"            (+{len(members) - ROWS} more; the count above is all of them)"
            )

    surveyed = concepts.survey()
    header, importers = breaks(files, surveyed, name)
    if header[0].startswith("unproved"):
        shown = ", ".join(importers) or "none in the component index"
        lines.append(f"  breaks    {header[0]}: {len(importers)} file(s) import it — {shown}")
    else:
        lines.append(f"  breaks    {header[0]}")
        lines.extend(f"            {one}" for one in importers[:8])
        if len(importers) > 8:
            lines.append(f"            (+{len(importers) - 8} more)")

    for index, footprint in enumerate(gates(list(files))):
        lines.append(f"  {'gates' if index == 0 else '':9} {footprint}")

    asserters = [path for path in files if role_of(path) == "asserter"]
    carriers = {path for path in files if role_of(path) in ("producer", "contract")}
    lines.extend(lake_lines(read_lake(lake or lake_path()), asserters, carriers))

    lines.append(f"  {time.perf_counter() - started:.2f}s · {peak_mb():.0f} MB peak")
    lines.append(
        f"  not seen  {len(surveyed.texts)} text(s) surveyed; no render tree, call graph or "
        "runtime trace; whether the fact is stored at all (a column, a migration) is not read; "
        'a rename with no `record["key"]` hop is invisible; docs/concepts.md, this file and '
        "its test are excluded, because they name facts in order to measure them"
    )
    return 0, lines


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0].startswith("-"):
        print("usage: make who NAME=<fact-or-component>", file=sys.stderr)
        return 2
    code, lines = report(args[0])
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
