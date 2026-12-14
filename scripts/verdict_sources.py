"""What each gate said, read from its own words -- one reader per gate.

A parser that misreads a gate is how a red tree reads as clean (commit 9e4ea688), so
every reader here is fed the tool's real output and answers two things: what it named,
and whether it could read it at all. That second answer is the point. Each gate has a
zero that means "clean" and a zero that means "nothing was checked" -- "green (vacuous:
nothing changed)", "no run", an exit 2 that never reached the check -- and a reader that
cannot tell them apart turns an absence into a pass.

Nothing here runs a command. `verdict_gather` runs them; these read what came back.
"""

from __future__ import annotations

import contextlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import verify_tally  # pyrefly: ignore[missing-import] - scripts/ is not on pyrefly's search path
from verdict_answer import (  # pyrefly: ignore[missing-import] - scripts/ is not on pyrefly's search path
    Escalated,
    Found,
    Red,
)

#: The command each reader below consumed, so every fact it produced can name its source.
STATIC_COMMAND = "uv run python scripts/static_delta.py --base {base}"
SIZES_COMMAND = "uv run python scripts/check_sizes.py --changed {base} --base {base}"
LAKE_COMMAND = 'uv run python harness/bin/observe sql "SELECT ... FROM runs JOIN git_snapshots"'

#: `render()` in static_delta prints one header per check: the counts, then the tool's own exit
#: note in parentheses (`(ruff check exit 1, base ruff check exit 1)`). The note is prose for a
#: human reading the gate; this reader takes the counts and ignores it.
#: **The rule for every pattern below: a line format belongs to the tool that prints it, so a parser
#: anchored at the end of the line breaks silently when the printer adds a column. Match the field,
#: not the line's end.** Measured twice on this tree: a `$` after the counts read a header carrying
#: one more clause as no header (every count 0), and a `$` after the debt row let a debt line fall
#: through to the breach pattern and be reported as growth.
STATIC_CHECK = re.compile(
    r"^(?P<check>ruff|format|pyrefly|sizes): (?P<introduced>\d+) introduced, "
    r"(?P<preexisting>\d+) pre-existing, (?P<fixed>\d+) fixed(?: \([^)]*\))?"
)
#: A signature inside an INTRODUCED block: `path|CODE` for ruff and pyrefly, `path` alone
#: for the two that name a file rather than a rule. The signature is the token; anything the gate
#: appends after it is the gate's business (same rule as above).
STATIC_ITEM = re.compile(r"^    (?P<item>\S+)")
#: A base-tree signature whose path was relativised out of its own worktree (`../../../..`):
#: it can never match this tree's signature, so it is a phantom, not a fix.
STATIC_ESCAPED = re.compile(r"^\.\./")
#: What kind of failure a check reports when its signature carries no rule code.
STATIC_LABEL = {"format": "would reformat", "sizes": "over size budget"}
SIZE_BREACH = re.compile(r"^size: (?P<path>\S+): (?P<size>\d+) lines, (?P<reasons>.+)$")
#: Same rule as `STATIC_CHECK`: `--base` appends `, was N at REF` to a breach and a debt row may
#: grow a clause too, so these match the fields they read and leave the line's end to the gate.
SIZE_DEBT = re.compile(r"^size: (?P<rest>\S+: \d+ lines, over ceiling \d+ \(recorded debt\))")
SIZE_OUTSIDE = re.compile(
    r"^size: \d+ changed file\(s\) are outside every scope, so they were not measured: "
    r"(?P<paths>.+)$"
)
SIZE_VACUOUS = "vacuous: nothing changed"


@dataclass(frozen=True)
class TestRow:
    """One test's newest outcome at one sha, as the lake recorded it."""

    nodeid: str
    file: str
    outcome: str
    signature: str = ""


@dataclass(frozen=True)
class StaticRead:
    """What one `static_delta` run said, with the failures it introduced named."""

    introduced: tuple[Red, ...] = ()
    preexisting: int = 0
    fixed: int = 0
    leaked: int = 0
    explained: bool = True


@dataclass(frozen=True)
class SizesRead:
    """What one `check_sizes --changed` run said: breaches, blind spots, and named debt."""

    introduced: tuple[Red, ...] = ()
    outside: tuple[Found, ...] = ()
    debt: tuple[Found, ...] = ()
    vacuous: bool = False
    explained: bool = True


@dataclass(frozen=True)
class TallyRead:
    """The suite at test-name level: added, kept, fixed, unattributed, or unmeasured."""

    introduced: tuple[Red, ...] = ()
    at_base: tuple[Red, ...] = ()
    fixed: tuple[Found, ...] = ()
    unattributed: tuple[Red, ...] = ()
    unmeasured: tuple[Found, ...] = ()


def read_static(text: str, code: int, *, command: str = "") -> StaticRead:
    """`static_delta`'s own output, read for what it introduced and what it inherited.

    The counts are read as well as the names: a tree with nineteen pre-existing failures
    and one introduced one is a different tree from a clean one, and only the counts say
    so. Exit 2 is "cannot check out the base"; exit 1 with no header parsed is a body
    nobody has seen. Neither may be read as a clean tree.
    """
    listing = ""
    check = ""
    introduced: list[Red] = []
    preexisting = fixed = leaked = 0
    seen = False
    for line in text.splitlines():
        header = STATIC_CHECK.match(line.strip())
        if header:
            seen = True
            check = header["check"]
            preexisting += int(header["preexisting"])
            fixed += int(header["fixed"])
            listing = ""
            continue
        if line.strip() in ("INTRODUCED:", "fixed:"):
            listing = line.strip()
            continue
        item = STATIC_ITEM.match(line)
        if item and listing == "INTRODUCED:":
            introduced.append(_static_red(check, item["item"], command))
            continue
        if item and listing == "fixed:" and STATIC_ESCAPED.match(item["item"]):
            leaked += 1
            continue
        if line.strip() and not line.startswith("    "):
            listing = ""
    return StaticRead(
        introduced=tuple(sorted(introduced, key=lambda red: red.name)),
        preexisting=preexisting,
        fixed=fixed,
        leaked=leaked,
        explained=code == 0 or (code == 1 and seen),
    )


def _static_red(check: str, item: str, command: str) -> Red:
    """One signature as a red: the file, and the rule in the words the tool prints."""
    path, _, rule = item.partition("|")
    if check in STATIC_LABEL:
        return Red(path, STATIC_LABEL[check], command=command)
    return Red(path, f"{check} {rule}", command=command)


def read_sizes(text: str, code: int, *, command: str = "") -> SizesRead:
    """`check_sizes --changed`'s output: over budget, outside every scope, and named debt.

    The vacuous line is why this reader exists: it is a green the gate itself labels as
    having checked nothing, so it can never be evidence for a merge.
    """
    introduced: list[Red] = []
    debt: list[Found] = []
    outside: list[Found] = []
    for line in text.splitlines():
        stripped = line.strip()
        paid = SIZE_DEBT.match(stripped)
        if paid:
            debt.append(Found(paid["rest"], command))
            continue
        blind = SIZE_OUTSIDE.match(stripped)
        if blind:
            outside.extend(Found(path.strip(), command) for path in blind["paths"].split(","))
            continue
        breach = SIZE_BREACH.match(stripped)
        if breach:
            introduced.append(
                Red(
                    breach["path"],
                    "over size budget",
                    detail=f"{breach['size']} lines, {breach['reasons']}",
                    command=command,
                )
            )
    vacuous = SIZE_VACUOUS in text
    named = bool(introduced or debt or outside or vacuous)
    return SizesRead(
        introduced=tuple(sorted(introduced, key=lambda red: red.name)),
        outside=tuple(outside),
        debt=tuple(debt),
        vacuous=vacuous,
        explained=code in (0, 1) and (code == 0 or named),
    )


def read_tally(
    here: Sequence[TestRow], there: Sequence[TestRow] | None, *, command: str = ""
) -> TallyRead:
    """New red / still red / fixed by test NAME, against a base sha's own run.

    `there` is None when the base has no run at all: a red is then *unattributed*, not
    introduced, because nothing here can say whether this change caused it. A test the
    per-test alarm killed is `unmeasured`: the machine failed it, not the code.
    """
    mine, timed = _split(here, command)
    if there is None:
        return TallyRead(unattributed=tuple(mine[key] for key in sorted(mine)), unmeasured=timed)
    before, _ = _split(there, command)
    return TallyRead(
        introduced=tuple(mine[key] for key in sorted(set(mine) - set(before))),
        at_base=tuple(mine[key] for key in sorted(set(mine) & set(before))),
        fixed=tuple(Found(key, command) for key in sorted(set(before) - set(mine))),
        unmeasured=timed,
    )


#: Outcomes that are not a failure. Everything else -- `failed`, `error` for a file that
#: cannot import, or an outcome a runner grows later -- is read as red, because an unknown
#: word in the lake must never read as a pass.
NOT_RED = frozenset({"passed", "skipped", "xfail"})


def _premise(row: TestRow) -> str:
    """The premise the test stated: verify_tally's own reading of its docstring first line.

    A signature is a fingerprint -- good for grouping, useless to a reader -- so a red that
    reaches a report carries the sentence the test wrote about what it assumes.
    """
    return verify_tally.premise(row.file, row.nodeid.split("::", 1)[-1])


def _split(rows: Iterable[TestRow], command: str) -> tuple[dict[str, Red], tuple[Found, ...]]:
    """The reds in one sha's rows by name, and the ones the alarm took, kept apart.

    `under_load` is verify_tally's own reading of the per-test alarm, reused rather than
    re-derived: the rule that decides what blocks a landing decides what blocks this.
    """
    reds: dict[str, Red] = {}
    timed: list[Found] = []
    for row in rows:
        if row.outcome in NOT_RED:
            continue
        if verify_tally.under_load(row.signature):
            timed.append(Found(row.nodeid, command))
            continue
        reds[row.nodeid] = Red(row.nodeid, "new test red", detail=_premise(row), command=command)
    return reds, tuple(timed)


# --- escalation: the declared list of paths this gate refuses to judge ------------------


class EscalationError(Exception):
    """The declared list could not be read, so no path can be said to be safe from escalation."""


def read_escalations(document: Path, changed: Sequence[str]) -> tuple[Escalated, ...]:
    """Which changed paths the reviewable list says this gate cannot answer, and who answers.

    A path escalates when it *is* a listed file or sits under a listed directory (a prefix
    ending in `/`). A listed file is never a prefix: `backend/app/worker.py` must not escalate
    `backend/app/worker_helpers.py`, because that pair is exactly how a list like this rots.
    An unreadable list raises rather than returning nothing: no list is not "nothing escalates".
    """
    try:
        document_data = json.loads(document.read_text(encoding="utf-8"))
        families = document_data["families"]
    except (OSError, ValueError, KeyError, TypeError) as reason:
        raise EscalationError(f"{document}: {reason}") from None
    found: list[Escalated] = []
    for family in families:
        name = str(family.get("name", ""))
        reason = str(family.get("reason", ""))
        for prefix in family.get("paths") or []:
            listed = str(prefix)
            for path in changed:
                matched = path.startswith(listed) if listed.endswith("/") else path == listed
                if matched:
                    found.append(Escalated(path, name, reason))
    return tuple(sorted(found, key=lambda one: (one.path, one.family)))


def executed(path: str, tested: Iterable[str]) -> bool:
    """Whether a test path has a row in the lake: the path, or its tail.

    The lake records a Vitest node's path without the `frontend/` prefix
    (`src/lib/paper/sources.test.ts`) while the tree has `frontend/src/...`, so an exact join
    would report every frontend test as unexecuted. Match the path or its tail — the same rule
    `make who` prints, and both call this one function so the two answers cannot drift.
    """
    return any(path == one or path.endswith("/" + one) for one in tested)


# --- the lake, read as SQL over the observer's own schema ------------------------------

#: Runs whose observer verdict is one of these measured something we may read. `unknown`
#: is the observer's own "the observation cannot be trusted", so it is not.
TRUSTED_VERDICTS = ("green", "red")

RUN_QUERY = (
    "SELECT r.run_id, r.stage, r.verdict, g.sha, g.dirty"
    " FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
    " WHERE g.sha IN ({heads}) OR g.sha = ?"
    # Newest first, because "the newest row wins" is the lake's rule for a re-run test: the
    # caller keeps the first row it sees for a nodeid, so this ORDER BY is load-bearing.
    " ORDER BY r.started_at DESC, r.run_id"
)
COVER_QUERY = "SELECT DISTINCT run_id, file FROM test_results WHERE run_id IN ({rows})"
#: Guarded runs that never went through `observe run` (`scripts/memguard.sh`'s receipts, folded
#: by `tdt_test_visibility.lake_receipts`). Read for *what ran*, never for what passed: there is
#: no `test_results` join here, and that absence is the contract, not an omission.
RECEIPT_STAGE = "receipt"
RECEIPT_QUERY = (
    "SELECT r.run_id, r.exit_code, e.extra FROM runs r"
    " JOIN git_snapshots g ON g.run_id = r.run_id"
    " LEFT JOIN env_snapshots e ON e.run_id = r.run_id"
    " WHERE r.stage = ? AND g.sha IN ({heads})"
    " ORDER BY r.started_at DESC, r.run_id"
)
#: One run's own rows, not pooled: whether they may be read is a question about one run's
#: measured content (ADR-0192), so pooling them first would lose the run they came from.
RUN_ROWS_QUERY = (
    "SELECT run_id, nodeid, file, outcome, signature FROM test_results WHERE run_id IN ({rows})"
)
#: What each run measured off-commit. A lake from before this table has none, which reads as
#: "not recorded" -- `_overlays` turns that into nothing rather than an error.
BLOBS_QUERY = "SELECT run_id, path, blob FROM run_blobs WHERE run_id IN ({rows})"
#: Newest outcome per test, so a red a later run fixed is not red -- the "newest row wins"
#: rule the memory lake states for a re-profiled file.
OUTCOME_QUERY = (
    "SELECT t.nodeid, t.file, arg_max(t.outcome, r.started_at) AS outcome,"
    " arg_max(t.signature, r.started_at) AS signature"
    " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
    " WHERE t.run_id IN ({rows}) GROUP BY t.nodeid, t.file"
)


@dataclass(frozen=True)
class RunRows:
    """One run the lake recorded: what it executed, and what content it measured.

    `overlay` is the run's *recorded worktree content*: for a run made with uncommitted edits,
    `path -> blob` (None for a path the worktree had deleted), which no sha can reconstruct
    afterwards. `None` means the run recorded none -- either a clean run (whose content is the
    commit's, so nothing needed recording) or a row from before that table existed, which the
    caller must read as `unknown` when `dirty` says the tree was not the commit.
    """

    run_id: str
    sha: str
    dirty: bool
    files: tuple[str, ...] = ()
    rows: tuple[TestRow, ...] = ()
    overlay: Mapping[str, str | None] | None = None


@dataclass(frozen=True)
class LakeRead:
    """What the runs the lake recorded say, one entry per run, and the base's rows.

    A run is *suite evidence* only when it covered a test file the fast gate names. That
    intersection is what keeps a two-file smoke run from standing in for the suite, and
    it needs no list of stage names: the file paths already say what was measured.

    The rows are left *per run* (not pooled) because whether a run's evidence applies is now a
    question about one changed module at a time (ADR-0192): the caller joins each run's content
    to the tree it is asking about, so only it can say which runs' rows may be read.
    """

    runs: tuple[RunRows, ...] = ()
    there: tuple[TestRow, ...] = ()
    has_base: bool = False
    suite_runs: tuple[str, ...] = ()
    other: tuple[str, ...] = ()
    covered: int = 0
    covered_files: tuple[str, ...] = ()
    dirty: tuple[str, ...] = ()
    #: Guarded runs the lake recorded at these shas: evidence that something ran. A receipt
    #: carries no per-test rows, so it can never be one of `runs` above.
    receipts: tuple[ReceiptRun, ...] = ()


@dataclass(frozen=True)
class ReceiptRun:
    """One guarded run: its command, its exit and the guard's numbers -- and no outcome."""

    run_id: str
    code: int | None
    command: str
    seconds: int | None
    peak_mb: int | None


def read_receipts(conn: object, shas: Sequence[str], *, limit: int = 6) -> tuple[ReceiptRun, ...]:
    """The guarded runs the lake holds at these shas, newest first, as something that ran.

    Nothing here can say a test passed: a receipt has no rows in `test_results`, and this reader
    does not join that table at all. `limit` keeps `WHAT RAN` to a line; the caller says how many
    were left out.
    """
    wanted = [sha for sha in dict.fromkeys(shas) if sha]
    if not wanted:
        return ()
    query = RECEIPT_QUERY.format(heads=",".join("?" * len(wanted)))
    out: list[ReceiptRun] = []
    for row in _rows(conn, query, [RECEIPT_STAGE, *wanted])[:limit]:
        extra = row.get("extra")
        measured = json.loads(extra) if isinstance(extra, str) and extra else {}
        measured = measured if isinstance(measured, dict) else {}
        out.append(
            ReceiptRun(
                run_id=str(row.get("run_id")),
                code=_as_int(row.get("exit_code")),
                command=str(measured.get("cmd") or ""),
                seconds=_as_int(measured.get("seconds")),
                peak_mb=_as_int(measured.get("peak_mb")),
            )
        )
    return tuple(out)


def _as_int(value: object) -> int | None:
    """An int from the lake's JSON column, or `None` -- never a `True` read as 1, never a float."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _rows(conn: object, sql: str, params: Sequence[object]) -> list[dict[str, object]]:
    """One query as dicts keyed by column, so no index can silently mean the wrong field."""
    cursor = conn.execute(sql, list(params))  # type: ignore[attr-defined]
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def _ids(conn: object, run_ids: Sequence[str], sql: str) -> list[dict[str, object]]:
    if not run_ids:
        return []
    return _rows(conn, sql.format(rows=",".join("?" * len(run_ids))), run_ids)


def read_lake(
    conn: object, head_shas: Sequence[str] | str, base_sha: str, *, files: Sequence[str]
) -> LakeRead:
    """The lake's suite runs at these candidate shas and the base, one entry per run.

    `head_shas` is the candidate list: every sha a run could be at. Which of those runs may be
    read for a given changed module is the caller's question, because it needs the tree's blobs
    (ADR-0192), not the lake's words; this reader only says what each run executed and which
    content it recorded. `files` is the fast gate's manifest, which is what keeps a two-file
    smoke run from standing in for the suite.
    """
    head_set = (head_shas,) if isinstance(head_shas, str) else tuple(head_shas)
    manifest = frozenset(files)
    query = RUN_QUERY.format(heads=",".join("?" * len(head_set)) or "NULL")
    runs = _rows(conn, query, [*head_set, base_sha])
    trusted = [run for run in runs if run["verdict"] in TRUSTED_VERDICTS]
    head_ids = [str(run["run_id"]) for run in trusted if run["sha"] in head_set]
    base_ids = [str(run["run_id"]) for run in trusted if run["sha"] == base_sha]
    here_suite = _suite_ids(conn, head_ids, manifest)
    there_suite = _suite_ids(conn, base_ids, manifest)
    covered = _files_by_run(conn, here_suite, manifest)
    ran = set().union(*covered.values()) if covered else set()
    overlays = _overlays(conn, here_suite)
    by_run = _ids(conn, sorted(here_suite), RUN_ROWS_QUERY)
    kept = tuple(
        RunRows(
            run_id=str(run["run_id"]),
            sha=str(run["sha"]),
            dirty=bool(run["dirty"]),
            files=covered.get(str(run["run_id"]), ()),
            rows=tuple(_test_row(row) for row in by_run if str(row["run_id"]) == run["run_id"]),
            overlay=overlays.get(str(run["run_id"])),
        )
        for run in trusted
        if str(run["run_id"]) in here_suite
    )
    return LakeRead(
        runs=kept,
        there=tuple(_test_row(row) for row in _ids(conn, sorted(there_suite), OUTCOME_QUERY)),
        has_base=bool(there_suite),
        other=tuple(
            f"{run['stage']}/{run['verdict']}"
            for run in runs
            if str(run["run_id"]) not in here_suite | there_suite and run["stage"] != RECEIPT_STAGE
        ),
        covered=len(ran),
        covered_files=tuple(sorted(ran)),
        receipts=read_receipts(conn, head_set),
    )


def _files_by_run(
    conn: object, run_ids: Iterable[str], manifest: frozenset[str]
) -> dict[str, tuple[str, ...]]:
    """Each run's executed test files, restricted to the fast gate's manifest."""
    found: dict[str, set[str]] = {}
    for row in _ids(conn, sorted(run_ids), COVER_QUERY):
        run_id, file = str(row["run_id"]), str(row["file"])
        if file in manifest:
            found.setdefault(run_id, set()).add(file)
    return {run_id: tuple(sorted(names)) for run_id, names in found.items()}


def _overlays(conn: object, run_ids: Iterable[str]) -> dict[str, dict[str, str | None]]:
    """Each run's recorded worktree content, or nothing when this lake never recorded any.

    A lake written before `run_blobs` existed simply has no table: that is "not recorded", so
    the caller reads a dirty run as `unknown`, never as "nothing differed". A failure to read
    the table is therefore the same answer, not an error the gate has to refuse to answer over.
    """
    with contextlib.suppress(Exception):
        recorded: dict[str, dict[str, str | None]] = {}
        for row in _ids(conn, sorted(run_ids), BLOBS_QUERY):
            blob = row.get("blob")
            recorded.setdefault(str(row["run_id"]), {})[str(row["path"])] = (
                None if blob is None else str(blob)
            )
        return recorded
    return {}


def _suite_ids(conn: object, run_ids: Sequence[str], manifest: frozenset[str]) -> set[str]:
    """The runs that covered at least one file the fast gate names -- and nothing else."""
    rows = _ids(conn, run_ids, COVER_QUERY)
    return {str(row["run_id"]) for row in rows if str(row["file"]) in manifest}


def _test_row(row: dict[str, object]) -> TestRow:
    return TestRow(
        str(row["nodeid"]),
        str(row["file"]),
        str(row["outcome"]),
        str(row.get("signature") or ""),
    )
