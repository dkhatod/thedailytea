"""Three states of reachability for every module under `scripts/` and `harness/`.

`live`, `manual`, `one-shot` and `orphan`, one per module, and the machine that decides which.

The tree could answer "does anything run this module?" for a *make target* (`make explain`'s census,
0 unclassified) and for a *file size*, but not for a module. `scripts/test_value.py` is the module
that showed the gap: a make target runs it, a doc describes it, and no gate reads its answer -
reachable, documented, unconsulted - and no guard we owned could say so. The house bar already
asked the question ("a second reader ... and an invoker"); this module is the machine that answers
it.

Three states, one owner each:

* **live**   - reachable from a root that a gate, CI or nightly job runs: the module a root names,
  and every module that one reaches through an import or an argv string;
* **manual** - a make target or a registry row names it and nothing live does. It needs a reason
  and an expiry, because "a person runs this sometimes" is a decision with a date on it;
* **one-shot** - a document tells a human to run it, and nothing else reaches it: a rebuild path or
  a one-time fetch, typed once and documented. Reason and expiry, as `manual` has, because it is
  still a person's judgement call and not a gate's;
* **orphan** - nothing in the tree names it. The deletion queue.

**A name in prose is not an invocation.** An edge is an AST import (`import x`, `from x import y`,
relative forms) or a command line in an *argv position*: the argument list of a process launcher,
and that launcher is identified by its *origin* (`subprocess`'s starters, and every entry
`harness/core/proc.py` exports, under whatever name a caller imported it as), not by a name list.
A module-level path constant a launcher passes is that same command one variable later
(`SCRIPT = REPO / "scripts" / "x.py"`, then `subprocess.run([sys.executable, str(SCRIPT)])`).
A docstring, a comment, a message string and a `Path("...")` are none of those, because every one of
them is how an orphan gets blessed as live: one lane's audit reported a module live because a *note
about its retirement* still spelled its name.

`scripts/reachable_graph.py` is the machine -- what counts as a module, an edge and a root -- and
this module only judges what it finds. The direction that costs is false liveness: a rule that errs
toward "live" deletes nothing and freezes the queue, and a rule that errs toward "manual" is
reviewed by a human within a week. So `scripts/reachable_pins.json` pins the exact set *and* count
of non-live modules, the check reds in both directions (a count that grows, a pinned entry that
heals), and the price of a new module is a reason that an expiry cannot cover up.

Run it for the report (`make reachable`); `--check` is what `verify-static` runs. Measured 15 Dec on
this tree: 1.6 s including `uv run`, 1.4 s of it parsing 557 files (288 judged modules and
269 test sources, the tree having grown since the pass's first measurement).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

# The machine, in full: the universe, the edges, the roots. Nothing here decides a state; the
# split is the 700-line budget's and it puts every "what names what" in one readable file.
from reachable_edges import code_edges  # pyrefly: ignore[missing-import]
from reachable_graph import (  # pyrefly: ignore[missing-import]
    LIVE,
    MANUAL,
    ONE_SHOT,
    ORPHAN,
    Name,
    closure,
    modules,
    named_by_docs,
    named_by_targets,
    path_roots,
    roots_of,
    test_files,
)

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "scripts" / "reachable_pins.json"


@dataclass(frozen=True)
class Verdict:
    """One module's state, and the reason a reader can check."""

    module: str
    state: str
    reason: str


def inspect(root: Path | None = None) -> list[Verdict]:
    """The verdicts only, for a caller that does not need the closure behind them."""
    return judged(root)[0]


# why: no judged input lives under these dirs and walking them slows the fingerprint · tooling
_STAMP_SKIP = frozenset(
    {".git", ".venv", "node_modules", "__pycache__", ".cache", "harness-local", ".pytest_cache"}
)


@contextmanager
def pass_cache() -> Iterator[None]:
    """Give this pass's children one shared scan cache (fingerprint-keyed, scope-cleaned).

    Writer processes in one scope judge the same tree with the same inputs. One env directory lets
    each result be computed once and reused while the content stat/HEAD fingerprint is unchanged
    (any edit, commit or generator write is a new key). The directory and the environment variable
    are removed when the scope ends, so an in-process caller such as a pytest worker cannot leak
    `TDT_PASS_CACHE_DIR` into Settings.
    """
    import atexit
    import shutil
    import tempfile

    if os.environ.get("TDT_PASS_CACHE_DIR"):
        yield
        return
    directory = tempfile.mkdtemp(prefix="tdt-rederive-pass-")
    os.environ["TDT_PASS_CACHE_DIR"] = directory
    atexit.register(shutil.rmtree, directory, True)
    try:
        yield
    finally:
        os.environ.pop("TDT_PASS_CACHE_DIR", None)
        shutil.rmtree(directory, True)


def _pass_cache_path(base: Path, entry_targets: Iterable[str] | None) -> Path | None:
    """File for a judged result shared inside one pass (env `TDT_PASS_CACHE_DIR`), else None.

    The key hashes the resolved root path, every judged file's content, and the full HEAD commit:
    a same-size mtime-restored edit, another root, or a commit all change it, so a cached verdict
    from before the write is never returned. A pass sets the env var for its child stages; without
    it (every other caller) this is a no-op and nothing is cached.
    """
    directory = os.environ.get("TDT_PASS_CACHE_DIR")
    if not directory:
        return None
    from harness.core import proc  # pyrefly: ignore[missing-import] - the one subprocess seam

    digest = hashlib.sha256()
    digest.update(f"root={os.path.realpath(base)}\n".encode())
    for dirpath, dirs, files in os.walk(base):
        dirs[:] = sorted(name for name in dirs if name not in _STAMP_SKIP)
        for name in sorted(files):
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, base)
            try:
                with open(path, "rb") as handle:
                    content = hashlib.file_digest(handle, "sha256").hexdigest()
            except OSError:
                content = "unreadable"
            digest.update(f"{rel}|{content}\n".encode())
    head = proc.run(("git", "rev-parse", "HEAD"), cwd=base, timeout=15)
    entry = "" if entry_targets is None else "\n".join(sorted(entry_targets))
    digest.update(f"head={head.stdout.strip() if head.code == 0 else ''}\nentry={entry}".encode())
    return Path(directory) / f"judged-{digest.hexdigest()[:32]}.json"


def judged(
    root: Path | None = None, entry_targets: Iterable[str] | None = None
) -> tuple[list[Verdict], set[str]]:
    """Every module's verdict, and the set of modules a live root reaches (tests included)."""
    base = root if root is not None else ROOT
    cache = _pass_cache_path(base, entry_targets)
    if cache is not None and cache.is_file():
        try:
            saved = json.loads(cache.read_text(encoding="utf-8"))
            verdicts = [
                Verdict(str(row["module"]), str(row["state"]), str(row["reason"]))
                for row in saved["verdicts"]
            ]
            return verdicts, set(saved["live"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    verdicts, live = _judged(base, entry_targets)
    if cache is not None:
        try:
            rows = [{"module": v.module, "state": v.state, "reason": v.reason} for v in verdicts]
            body = {"verdicts": rows, "live": sorted(live)}
            scratch = cache.with_name(f"{cache.name}.{os.getpid()}.tmp")
            scratch.write_text(json.dumps(body), encoding="utf-8")
            os.replace(scratch, cache)
        except OSError:
            pass
    return verdicts, live


def _judged(
    root: Path | None = None, entry_targets: Iterable[str] | None = None
) -> tuple[list[Verdict], set[str]]:
    """The uncached judgement; `judged` adds the optional pass-scoped cache around it."""
    """Every module, judged. The one function `make reachable` and the guard both call.

    Two closures over one edge set, because the three states are two questions: *is a gate or a job
    behind this*, and *is anything at all behind this*. A module a live root reaches is live. A
    module only a make target or a registry row reaches is `manual` -- the state carrying an expiry,
    because a target a person types is a real invoker and not a gate. A module neither reaches is
    an orphan, and the deletion queue is exactly that set.
    """
    base = root if root is not None else ROOT
    files = modules(base)
    sources = {**files, **test_files(base)}
    names = Name(sources, path_roots(base))
    edges = {
        rel: list(code_edges(rel, path.read_text(encoding="utf-8"), names))
        for rel, path in sources.items()
    }
    roots = roots_of(base, names, entry_targets)
    for rel in sorted(set(sources) - set(files)):
        roots.modules[rel] = "a gate runs pytest, which imports it"
    live = closure(roots.modules, edges=edges, names=names)
    manual = closure(named_by_targets(base, names), edges=edges, names=names)
    one_shot = closure(named_by_docs(base, names), edges=edges, names=names)
    pinned = pins_of(root)
    declared = dict(pinned.get("declared", {}))
    verdicts: list[Verdict] = []
    for rel in sorted(files):
        if rel in live or rel in declared:
            reason = live.get(rel) or f"declared: {declared[rel]['reason']}"
            verdicts.append(Verdict(rel, LIVE, reason))
        elif rel in manual:
            verdicts.append(Verdict(rel, MANUAL, manual[rel]))
        elif rel in one_shot:
            verdicts.append(Verdict(rel, ONE_SHOT, one_shot[rel]))
        else:
            verdicts.append(Verdict(rel, ORPHAN, "nothing names it"))
    return verdicts, set(live)


def pins_of(root: Path | None = None) -> dict:
    """The ratchet: pinned counts, and a row per non-live module. Absent file means empty pins."""
    path = (root / "scripts/reachable_pins.json") if root is not None else PINS
    if not path.is_file():
        return {}
    return json.loads(path.read_text())


def counts(verdicts: Iterable[Verdict]) -> dict[str, int]:
    """`live N · manual M · orphan K`, as data."""
    tally = {LIVE: 0, MANUAL: 0, ONE_SHOT: 0, ORPHAN: 0}
    for verdict in verdicts:
        tally[verdict.state] += 1
    return tally


def report_lines(
    verdicts: list[Verdict], pins: dict | None = None, live: Iterable[str] = ()
) -> list[str]:
    """The page: counts first, then one line per non-live module with the reason it survives."""
    table = counts(verdicts)
    pinned = pins if pins is not None else pins_of()
    declared = pinned.get("declared", {})
    lines = [
        f"live {table[LIVE]} ({len(declared)} declared) · manual {table[MANUAL]} · "
        f"one-shot {table[ONE_SHOT]} · orphan {table[ORPHAN]}"
    ]
    for verdict in verdicts:
        if verdict.state == LIVE:
            continue
        row = row_of(pinned, verdict.module)
        tail = row.get("why") or verdict.reason
        if row.get("expires"):
            tail += f" · expires {row['expires']}"
        lines.append(f"{verdict.state} {verdict.module} — {tail}")
    lines += check_lines(verdicts, pinned, live)
    return lines


def row_of(pins: dict, module: str) -> dict:
    """The pinned row for a module, from whichever of the two tables holds it."""
    for table in (MANUAL, ONE_SHOT, ORPHAN):
        if module in pins.get(table, {}):
            return dict(pins[table][module])
    return {}


def check_lines(
    verdicts: list[Verdict], pins: dict | None = None, live: Iterable[str] = ()
) -> list[str]:
    """Every way the ratchet can be wrong, as printable lines. Empty means green."""
    pinned = pins if pins is not None else pins_of()
    return (
        _count_problems(verdicts, pinned)
        + _set_problems(verdicts, pinned)
        + _expiry_problems(pinned)
        + _declared_problems(set(live), pinned)
    )


def _count_problems(verdicts: list[Verdict], pins: dict) -> list[str]:
    """A count grows (a module born dead) or shrinks (an entry healed): both are red, in words."""
    table = counts(verdicts)
    problems: list[str] = []
    for state in (LIVE, MANUAL, ONE_SHOT, ORPHAN):
        want = pins.get("pinned", {}).get(state)
        if want is None:
            problems.append(f"pinned.{state} is missing: {table[state]} modules are {state} today")
        elif want < table[state]:
            problems.append(
                f"{state} grew to {table[state]} against a pin of {want}: a module may not be born "
                "dead or manual — wire it to a gate, or delete it"
            )
        elif want > table[state]:
            problems.append(
                f"{state} fell to {table[state]} against a pin of {want}: an entry healed, so "
                "delete its row and lower the pin in the same commit"
            )
    return problems


def _set_problems(verdicts: list[Verdict], pins: dict) -> list[str]:
    """The pinned *set*, not just its size: a newcomer, and a row for a module that healed."""
    declared = set(pins.get("declared", {}))
    problems: list[str] = []
    for verdict in verdicts:
        if verdict.state == LIVE or verdict.module in declared:
            continue
        if verdict.module not in pins.get(verdict.state, {}):
            problems.append(
                f"{verdict.module} is {verdict.state} and has no pinned row: a module may not be "
                "born without an invoker — wire it, or delete it"
            )
    for state in (MANUAL, ONE_SHOT, ORPHAN):
        for module in sorted(set(pins.get(state, {}))):
            if module not in {v.module for v in verdicts if v.state == state}:
                problems.append(
                    f"pinned {state} row {module} does not hold: the module healed, moved or is "
                    "gone — delete the row"
                )
    return problems


def _expiry_problems(pins: dict, today: date | None = None) -> list[str]:
    """A `manual` decision is a decision with a UTC date. Past it, the row is red, not stale."""
    now = today.isoformat() if today is not None else datetime.now(UTC).date().isoformat()
    problems: list[str] = []
    for module, row in _dated(pins):
        expires = str(row.get("expires") or "")
        if not expires:
            problems.append(
                f"{module} is manual/one-shot with no expiry: a module a gate cannot reach needs "
                "a date by which somebody wires it or deletes it"
            )
        elif expires <= now:
            problems.append(
                f"{module}'s expiry {expires} has passed: wire it to a gate or delete it"
            )
        if not row.get("why"):
            problems.append(
                f"{module} is manual/one-shot with no reason: 'a person runs it' is not one"
            )
    return problems


def _dated(pins: dict) -> list[tuple[str, dict]]:
    """Every pin row that carries a date: the two states a person's judgement keeps alive."""
    rows: list[tuple[str, dict]] = []
    for state in (MANUAL, ONE_SHOT):
        rows += [(module, row) for module, row in sorted(pins.get(state, {}).items())]
    return rows


def _declared_problems(live: set[str], pins: dict) -> list[str]:
    """A `declared` row blesses a module no AST edge names, so it must name who enters it.

    `live` is the closure, not the verdicts: the module that performs a dynamic entry is often a
    test (`backend/tests/test_curated_tokens.py` loads `export_tokens.py` by path), and a test is a
    root without being a module this pass judges -- a gate runs it.
    """
    problems: list[str] = []
    for module, row in sorted(pins.get("declared", {}).items()):
        if not row.get("reason"):
            problems.append(f"declared row {module} has no reason")
        via = str(row.get("via") or "")
        if not via:
            problems.append(f"declared row {module} names no module that enters it")
        elif via not in live:
            problems.append(
                f"declared row {module} says {via} enters it, and that module is not live: a "
                "declaration cannot hang from a module nothing runs"
            )
    return problems


def expiring_soon(pins: dict, days: int = 7, today: date | None = None) -> list[str]:
    """The `manual` rows whose expiry is within `days`: an advisory view warning, not a gate."""
    now = today if today is not None else datetime.now(UTC).date()
    soon: list[str] = []
    for module, row in _dated(pins):
        expires = str(row.get("expires") or "")
        if not expires:
            continue
        left = (date.fromisoformat(expires) - now).days
        if 0 <= left <= days:
            soon.append(f"{module} expires in {left} day(s), on {expires}")
    return soon


# --- the command ---------------------------------------------------------------------------


def main(argv: list[str]) -> int:
    """`make reachable` prints the page; `--check` is the gate and exits 1 on any problem."""
    check = "--check" in argv
    verdicts, live = judged()
    pins = pins_of()
    if not check:
        for line in report_lines(verdicts, pins, live):
            print(line)
        for line in expiring_soon(pins):
            print(f"expiring soon: {line}")
        return 0
    problems = check_lines(verdicts, pins, live)
    for line in problems:
        print(f"reachable: {line}")
    if problems:
        return 1
    table = counts(verdicts)
    print(
        f"reachable: live {table[LIVE]} · manual {table[MANUAL]} · one-shot {table[ONE_SHOT]}"
        f" · orphan {table[ORPHAN]} — as pinned"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
