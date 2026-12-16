"""What is one test *worth*? Green means: every signal was read, and every class names its rule.

The question coverage cannot answer. A test can run every line of a module and still prove
nothing: it fails with the code, it passes with the code, and no one ever sees the difference.
Four signals we already own answer it per test, and this module joins them without inventing a
fifth measurement:

    unique kills    a mutant this test kills and *no other test* kills (`mutation_probe.py
                    --keep-kills`; the map it writes records every failing test per mutant)
    defect catches  a bug that shipped and this test would catch when it is replayed
                    (`scripts/defect_corpus.json`, written by `defect_replay.py`)
    refusal codes   a sentence a reader is shown that this test asserts (`test_reason_coverage`)
    cost            seconds, peak MB and flake rate from the lake (`test_results`,
                    `memory.jsonl`), never estimated

**What a green means.** Exit 0 = all four signals were read, and every row says which rule put
it in its class and what the model could not see. Exit 2 = a signal is missing, and the message
names the command that builds it. There is no exit code for "everything is fine": a test can be
unproven and the tool is still green, because reporting is the product — nothing is deleted.

**The classes, and the lie each one prevents:**

    load-bearing  it kills a mutant no other test kills, catches a replayed defect, asserts a
                  refusal code, or declares itself smoke/perf/oracle with a reason
    redundant     another test covers every break it notices (its kill-set is a strict subset,
                  or a twin with the costlier/unknown-cost side named as the candidate)
    unproven      inside a module a kill map covers, and none of the four signals earned it
    unmeasured    no kill map reaches this test at all: the model is BLIND here, not exonerating.
                  Reporting this as "unproven" would hand a reader a deletion list built from
                  blindness, which is the worst thing this tool could do.

**What it cannot see.** A test that protects a *promise* rather than a line — accessibility,
determinism, copy tone, time and memory — earns none of the four signals and will look unproven.
Every such row carries that blindness in its `unseen` field, and declaring it
(`# test-value: declare smoke — why`) exempts it without pretending it was proved.

Usage:

    uv run python scripts/mutation_probe.py <module> --keep-kills <dir>   # build a kill map
    uv run python scripts/test_value.py --report                          # the table
    uv run python scripts/test_value.py --prune-candidates                # ranked by cost/value
    uv run python scripts/test_value.py --deletion-queue                  # only redundant/unproven
    uv run python scripts/test_value.py --json                            # the same, for a tool

Second report is seconds: the expensive part (mutation) is a JSON on disk, and the slow scans
(collection, the refusal census) are cached under `.cache/tdt-visibility/test-value/`.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SCRIPTS))

import value_report  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from value_report import PROMISE, TENTHS  # noqa: E402  # pyrefly: ignore[missing-import]
from value_signals import (  # noqa: E402  # pyrefly: ignore[missing-import]
    APP,
    CACHE,
    CORPUS,
    LAKE,
    MEMORY,
    ROOT,
    SCRIPTS,
    TESTS,
    CodeOwners,
    Missing,
    census_owners,
    collect,
    declarations,
    kill_maps_in,
    load_corpus,
    load_cost,
    load_maps,
    load_memory,
    read_collected,
)


@dataclass(frozen=True)
class Row:
    nodeid: str
    area: str
    klass: str
    reason: str
    unique: int = 0
    kills: int = 0
    defects: tuple[str, ...] = ()
    codes: tuple[str, ...] = ()
    code_owner: str = ""
    seconds: float | None = None
    peak_mb: int | None = None
    flake: str = "unknown"
    declared: str = ""
    unseen: tuple[str, ...] = ()

    @property
    def points(self) -> float:
        return points(
            unique=self.unique,
            defects=len(self.defects),
            codes_nodeid=len(self.codes) if self.code_owner == "nodeid" else 0,
            codes_file=len(self.codes) if self.code_owner == "file" else 0,
            declared=bool(self.declared),
        )


@dataclass
class Candidates:
    ranked: list[Row] = field(default_factory=list)
    unranked: list[Row] = field(default_factory=list)


@dataclass
class Report:
    rows: list[Row]
    signals: dict[str, dict[str, Any]]
    collected_at: str
    collection_seconds: float

    def by_case(self, case: str) -> list[Row]:
        return [row for row in self.rows if row.klass == case]

    def candidates(self) -> Candidates:
        """The pruning list: value-free rows, ranked by cost where cost is *known*.

        An unknown cost is never cheap. Ranking it as zero would put the tests nobody has
        measured at the top of a deletion list, which is the same lie as `0 MB`.
        """
        free = [row for row in self.rows if row.points == 0 and row.klass != "unmeasured"]
        ranked = sorted(
            (row for row in free if row.seconds is not None),
            key=lambda row: (
                -row.seconds,  # pyrefly: ignore[unsupported-operation] - the filter above drops None
                row.nodeid,
            ),
        )
        unranked = sorted((row for row in free if row.seconds is None), key=lambda row: row.nodeid)
        return Candidates(ranked=ranked, unranked=unranked)


def points(
    *, unique: int, defects: int, codes_nodeid: int, codes_file: int, declared: bool
) -> float:
    """Value in units a reader can recompute from the printed row. See `TENTHS`."""
    tenths = (
        unique * TENTHS["unique"]
        + defects * TENTHS["defect"]
        + codes_nodeid * TENTHS["code_nodeid"]
        + codes_file * TENTHS["code_file"]
        + TENTHS["declared"] * (1 if declared else 0)
    )
    return tenths / 10


def kill_sets(
    documents: Sequence[dict[str, Any]],
) -> tuple[dict[str, frozenset[str]], dict[str, list[str]], dict[str, int]]:
    """(nodeid -> kills it shares, nodeid -> every kill, module -> judged mutants).

    The sets are module-scoped because a mutant ident is only unique inside its module.
    """
    owned: dict[str, set[str]] = {}
    shared: dict[str, frozenset[str]] = {}
    judged: dict[str, int] = {}
    for document in documents:
        module = str(document.get("module", ""))
        mutants = document.get("mutants", [])
        judged[module] = sum(1 for one in mutants if one.get("verdict") in {"killed", "survived"})
        for one in mutants:
            key = f"{module}::{one.get('ident')}"
            for killer in one.get("killers") or ():
                owned.setdefault(killer, set()).add(key)
    for nodeid, keys in owned.items():
        shared[nodeid] = frozenset(keys)
    return shared, {nodeid: sorted(keys) for nodeid, keys in owned.items()}, judged


def _owner_codes(owners: CodeOwners) -> dict[str, list[str]]:
    by_owner: dict[str, list[str]] = {}
    for code, (owner_list, _kind) in owners.items():
        for owner in owner_list:
            by_owner.setdefault(owner, []).append(code)
    return by_owner


def _codes_for(
    nodeid: str, by_owner: dict[str, list[str]], owners: CodeOwners
) -> tuple[tuple[str, ...], str]:
    """The codes this *test* asserts, and which granularity found them.

    A parametrized case inherits its function; a file-owned code (a module-level assert, a helper
    the whole file leans on) belongs to the file and is labelled that way, never silently to a test.
    """
    codes = set(by_owner.get(nodeid, ()))
    for owner, found in by_owner.items():
        if owner.startswith(f"{nodeid}["):  # a parametrized case inherits its function
            codes.update(found)
    if codes:
        return tuple(sorted(codes)), "nodeid"
    file = file_of(nodeid)
    file_codes = {
        code
        for code, (owners_of_code, kind) in owners.items()
        if kind == "file" and owners_of_code == (file,)
    }
    return tuple(sorted(file_codes)), "file" if file_codes else ""


def file_of(nodeid: str) -> str:
    return nodeid.split("::", 1)[0]


def area_of(nodeid: str) -> str:
    """`…/test_curated_book.py::<test>` -> `<dir>:curated`. Named, not guessed: no globbing."""
    file = file_of(nodeid)
    stem = Path(file).stem
    token = stem.removeprefix("test_").split("_")[0] if stem.startswith("test_") else stem
    return f"{Path(file).parent.as_posix()}:{token}"


def build_rows(
    nodeids: Sequence[str],
    *,
    documents: Sequence[dict[str, Any]],
    measured: set[str],
    corpus_catches: dict[str, tuple[str, ...]],
    owners: CodeOwners,
    declared: dict[str, str],
    seconds: dict[str, float],
    flake: dict[str, str],
    peaks: dict[str, int],
) -> list[Row]:
    shared, owned, _judged = kill_sets(documents)
    by_owner = _owner_codes(owners)
    rows: list[Row] = []
    for nodeid in nodeids:
        file = file_of(nodeid)
        kills = owned.get(nodeid, [])
        unique = _unique(nodeid, kills, documents)
        codes, kind = _codes_for(nodeid, by_owner, owners)
        row = {
            "defects": corpus_catches.get(nodeid, ()),
            "codes": codes,
            "code_owner": kind,
            "seconds": seconds.get(nodeid),
            "peak_mb": peaks.get(file),
            "flake": flake.get(nodeid, "unknown"),
            "declared": declared.get(file, ""),
            "unique": unique,
            "kills": len(kills),
        }
        built = Row(nodeid=nodeid, area=area_of(nodeid), klass="", reason="", **row)
        rows.append(_classify(built, file, measured, shared, seconds))
    return rows


def _unique(nodeid: str, kills: Sequence[str], documents: Sequence[dict[str, Any]]) -> int:
    """Mutants this test killed and no other test did. Only meaningful when the map is honest."""
    unique = 0
    for document in documents:
        for one in document.get("mutants", []):
            killers = one.get("killers") or ()
            if tuple(killers) == (nodeid,):
                unique += 1
    return unique


def _classify(
    row: Row,
    file: str,
    measured: set[str],
    shared: dict[str, frozenset[str]],
    costs: dict[str, float],
) -> Row:
    unseen: list[str] = []
    if row.unique:
        return _with(row, "load-bearing", "unique-kill")
    if row.defects:
        return _with(row, "load-bearing", "defect-catch")
    if row.codes:
        return _with(row, "load-bearing", "refusal-code")
    if row.declared:
        return _with(row, "declared", row.declared)
    if file not in measured:
        unseen.append(
            f"no kill-map covers {file}: this test is unmeasured, not unproven — the model is"
            " blind here"
        )
        unseen.append(PROMISE)
        return _with(row, "unmeasured", f"no kill-map covers {file}", unseen)
    unseen.append(
        f"this file ran mutants of {_modules(shared, row.nodeid)} mapped module(s); breaks"
        " outside those mutants are not counted"
    )
    unseen.append(PROMISE)
    twin, keeper = _redundancy(row.nodeid, shared, measured, costs)
    if twin and not keeper:
        return _with(row, "redundant", twin, unseen)
    if twin:
        unseen.append(twin)
    return _with(row, "unproven", "no-signal-in-a-measured-module", unseen)


def _with(row: Row, klass: str, reason: str, unseen: Sequence[str] = ()) -> Row:
    return Row(
        nodeid=row.nodeid,
        area=row.area,
        klass=klass,
        reason=reason,
        unique=row.unique,
        kills=row.kills,
        defects=row.defects,
        codes=row.codes,
        code_owner=row.code_owner,
        seconds=row.seconds,
        peak_mb=row.peak_mb,
        flake=row.flake,
        declared=row.declared,
        unseen=tuple(unseen),
    )


def _modules(shared: dict[str, frozenset[str]], nodeid: str) -> int:
    return len({one.split("::", 1)[0] for one in shared.get(nodeid, ())})


def _redundancy(
    nodeid: str, shared: dict[str, frozenset[str]], measured: set[str], costs: dict[str, float]
) -> tuple[str, bool]:
    """A named twin or superset, or "".

    Equal kill-sets are twins: the keeper is the side whose cost is *known* and lower, because an
    unknown cost is not a cheap cost. A strict subset loses to its superset.
    """
    mine = shared.get(nodeid, frozenset())
    if not mine:
        return "", False
    for other, theirs in shared.items():
        if other == nodeid or file_of(other) not in measured:
            continue
        if mine < theirs:
            return f"subset: {other} kills all {len(mine)} of its mutants and more", False
    twins = sorted(other for other, theirs in shared.items() if theirs == mine and other != nodeid)
    if not twins:
        return "", False
    group = sorted({nodeid, *twins})
    keeper = sorted(group, key=lambda one: (costs.get(one) is None, costs.get(one) or 0.0, one))[0]
    if keeper == nodeid:
        return f"twin-keeper of {len(mine)} identical kill(s): {', '.join(twins)}", True
    return f"twin: same {len(mine)} kill(s) as {keeper}", False


def _tree() -> tuple[str, bool]:
    """(the commit this measurement sits on, whether tracked files differ from it).

    A durable report states the tree it measured; an empty string prints as `unknown`, never as
    clean, because a checkout outside git is not evidence of an unmodified one.
    """
    head = proc.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, timeout=30)
    tree = head.stdout.strip() if head.code == 0 else ""
    status = proc.run(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, timeout=30
    )
    return tree, status.code == 0 and bool(status.stdout.strip())


def _lake_provenance(lake: Path, tree: str) -> dict[str, int]:
    """How many runs the lake holds, and how many of them were recorded on this tree.

    The lake is machine-local and shared across worktrees, so its timings are evidence from *some*
    tree, not necessarily this one: a report that says `cost: 5049 known` under its own tree's name
    when 0 of the lake's runs were made there is the kind of confidence this tool must not print.
    Zero is printed, never hidden; an unreadable lake is zero rows, never an error.
    """
    if not lake.is_file():
        return {"runs": 0, "at_tree": 0}
    import duckdb

    try:
        conn = duckdb.connect(str(lake), read_only=True)
        try:
            row = conn.execute("SELECT count(*) FROM runs").fetchone()
            runs = int(row[0]) if row and row[0] is not None else 0
            at_tree = 0
            if tree:
                at = conn.execute(
                    "SELECT count(*) FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
                    " WHERE g.sha LIKE ? || '%'",
                    [tree],
                ).fetchone()
                at_tree = int(at[0]) if at and at[0] is not None else 0
        finally:
            conn.close()
    except Exception:  # a lake without runs/git_snapshots has no provenance to read
        return {"runs": 0, "at_tree": 0}
    return {"runs": runs, "at_tree": at_tree}


def _lake_window(lake: Path) -> tuple[str, str]:
    """The first and last run recorded in the lake: the window the cost evidence covers.

    An absent lake, or one with no run rows, is ("", "") — the report prints `unknown`, never a
    date it did not measure. The lake is machine-local like the maps, so this is the only part of
    a saved report that dates the durations it cites.
    """
    if not lake.is_file():
        return "", ""
    import duckdb

    try:
        conn = duckdb.connect(str(lake), read_only=True)
        try:
            row = conn.execute(
                "SELECT min(started_at), max(coalesce(finished_at, started_at)) FROM runs"
            ).fetchone()
        finally:
            conn.close()
    except Exception:  # a lake without the runs table can date nothing
        return "", ""
    if not row or row[0] is None:
        return "", ""
    first = str(row[0])[:19].replace(" ", "T")
    return first, str(row[1] or row[0])[:19].replace(" ", "T")


def measure(
    *,
    kill_maps: Sequence[Path],
    corpus: Path,
    lake: Path,
    memory: Path,
    collected: Sequence[str] | Path = (),
    tests: Sequence[Path] = TESTS,
    app: Path = APP,
    cache: Path = CACHE,
    refresh: bool = False,
    collect_if_empty: bool = False,
) -> Report:
    """Every signal, joined. Raises `Missing` rather than returning a confident zero."""
    nodeids: list[str] = (
        read_collected(collected) if isinstance(collected, Path) else list(collected)
    )
    seconds_collection = 0.0
    if not kill_maps:
        raise Missing(
            "kill-map",
            "no kill map was found, so no test has a measured unique kill",
            f"uv run python scripts/test_value.py --kill-map <module>   # one call, one module\n"
            "      or: uv run python scripts/mutation_probe.py <module> --keep-kills"
            f" {CACHE / 'kill-map'}",
        )
    documents, measured = load_maps(kill_maps)
    dishonest = [str(one.get("module")) for one in documents if not one.get("all_killers")]
    if dishonest:
        raise Missing(
            "kill-map",
            f"{', '.join(dishonest)} was built with a runner that can stop at the first failure"
            " (no --keep-kills), so 'only this test noticed' would be alphabetical order, not a"
            " measurement",
            "uv run python scripts/mutation_probe.py <module> --keep-kills "
            f"{CACHE / 'kill-map'}   (drop -x / keep --keep-kills)",
        )
    catches, corpus_counts = load_corpus(corpus)
    seconds, flake, cost = load_cost(lake)
    peaks = load_memory(memory)
    if refresh or (not nodeids and collect_if_empty):
        # `--refresh-collect` is not a no-op: a populated cache is exactly what it must ignore,
        # or a planted test (or a new one) is invisible to the report.
        nodeids, seconds_collection = collect(tests, cache, refresh=True)
    owners = census_owners(app, tests, cache)
    rows = build_rows(
        nodeids,
        documents=documents,
        measured=measured,
        corpus_catches=catches,
        owners=owners,
        declared=declarations(tests),
        seconds=seconds,
        flake=flake,
        peaks=peaks,
    )
    stale = sum(1 for nodeid in catches if nodeid not in set(nodeids))
    tree, dirty = _tree()
    lake_from, lake_to = _lake_window(lake)
    provenance = _lake_provenance(lake, tree)
    stamps = sorted(str(one.get("at")) for one in documents if one.get("at"))
    built_at = sorted({str(one.get("sha") or "")[:9] for one in documents if one.get("sha")})
    edges = sorted(one[:19] for one in (lake_from, lake_to, *(stamps[:1] + stamps[-1:])) if one)
    signals = {
        "measured": {
            "tree": tree,
            "dirty": dirty,
            "kill_maps_sha": built_at,
            "window": [edges[0], edges[-1]] if edges else [],
            "kill_maps_at": [stamps[0], stamps[-1]] if stamps else [],
            "lake_runs": [lake_from, lake_to] if lake_from else [],
            "lake": provenance,
        },
        "kill-map": {
            "maps": [
                {
                    "module": str(one.get("module") or ""),
                    "judged": int(one.get("judged") or 0),
                    "killed": int(one.get("killed") or 0),
                    "survived": int(one.get("survived") or 0),
                    "invalid": int(one.get("invalid") or 0),
                    "skipped": int(one.get("skipped") or 0),
                    "files": len(
                        {
                            str(name)
                            for mutant in one.get("mutants", [])
                            for name in (mutant.get("files") or [])
                        }
                    ),
                    "seconds": one.get("seconds"),
                    "source": str(one.get("source") or "unknown"),
                }
                for one in documents
            ],
            "modules": len(documents),
            "mutants": sum(len(one.get("mutants", [])) for one in documents),
            "seconds": round(sum(float(one.get("seconds") or 0) for one in documents), 1),
            "measured_files": len(measured),
        },
        "defect": {**corpus_counts, "known": len(catches) - stale, "stale": stale},
        "refusal": {
            "codes": len(owners),
            "nodeid": sum(1 for _owner, kind in owners.values() if kind == "nodeid"),
        },
        "cost": {**cost, "memory_files": len(peaks), "lake_rows": cost["rows"]},
        "collection": {"seconds": round(seconds_collection, 2), "nodeids": len(nodeids)},
    }
    return Report(
        rows=rows,
        signals=signals,
        collected_at="",
        collection_seconds=seconds_collection,
    )


def build_kill_map(args: argparse.Namespace) -> int:
    """Delegate to the probe: one runner, one classifier, one restore proof."""
    target = CACHE / "kill-map"
    target.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(SCRIPTS / "mutation_probe.py"),
        args.kill_map,
        "--max",
        str(args.max),
        "--deadline",
        str(args.deadline),
        "--timeout",
        str(args.timeout),
        "--keep-kills",
        str(target),
    ]
    print("# " + " ".join(command))
    ran = proc.run(command, cwd=ROOT, timeout=args.deadline + 120)
    print(ran.output.strip()[-4000:])
    return ran.code


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report", action="store_true", help="the table, by class (default)")
    parser.add_argument("--prune-candidates", action="store_true", help="ranked by cost per value")
    parser.add_argument(
        "--deletion-queue",
        action="store_true",
        help="only redundant/unproven rows with rule, evidence and replacement candidate",
    )
    parser.add_argument("--json", action="store_true", help="the same rows, for a tool")
    parser.add_argument(
        "--out",
        default="",
        metavar="PATH",
        help="also write the report to PATH — the record that outlives the run",
    )
    parser.add_argument(
        "--kill-map", default="", metavar="MODULE", help="build a kill map for MODULE"
    )
    parser.add_argument("--max", type=int, default=24, help="mutants per module")
    parser.add_argument("--deadline", type=float, default=240.0, help="seconds per module")
    parser.add_argument("--timeout", type=float, default=60.0, help="seconds per mutant attempt")
    parser.add_argument("--kill-maps", default="", metavar="DIR OR FILE", help="where maps live")
    parser.add_argument("--corpus", default=str(CORPUS), help="the defect corpus")
    parser.add_argument("--lake", default=str(LAKE), help="the lake (read only)")
    parser.add_argument("--memory", default=str(MEMORY), help="the per-file memory rows")
    parser.add_argument("--collected", default=str(CACHE / "collected.json"), help="nodeid cache")
    parser.add_argument("--cache", default=str(CACHE), help="where scans and maps are cached")
    parser.add_argument("--refresh-collect", action="store_true", help="re-collect the tree")
    return parser.parse_args(argv)


def _refuse_zero(report: Report, lake: Path, memory: Path) -> None:
    """The presence contract. `measure` reports what it read; this decides if that is enough."""
    cost = report.signals["cost"]
    if not cost["known"]:
        raise Missing(
            "cost",
            f"{lake} holds {cost['rows']} test_results row(s) and none carries total_ms, so no"
            " test has a measured duration — every cost is unknown, not zero",
            "uv run python harness/bin/observe run <stage> -- uv run pytest <files>\n"
            "      and, for peak MB per file:\n"
            f"      scripts/mem_profile.py --globs backend/tests   # writes {memory.name}",
        )
    if not report.signals["collection"]["nodeids"]:
        raise Missing(
            "collection",
            "no nodeid was collected, so the denominator is unknown and every class would be"
            " a fraction of nothing",
            "uv run python -m pytest backend/tests scripts/tests harness/tests --collect-only -q",
        )
    if not cost["memory_files"]:
        raise Missing(
            "cost",
            f"{memory} has no peak_mb row, so MB per file is unknown — never reported as 0 MB",
            f"scripts/mem_profile.py --globs backend/tests   # writes {memory.name}",
        )


def _emit(page: str, out: Path | None) -> None:
    """Print the page and — when `--out` names one — write the same bytes to that record path.

    A record outlives the run; stdout does not. The missing-signal page is written too: which
    signal was missing is the finding of that night.
    """
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page + "\n", encoding="utf-8")
    print(page)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse(argv)
    if args.kill_map:
        return build_kill_map(args)
    cache = Path(args.cache)
    out = Path(args.out) if args.out else None
    maps_dir = Path(args.kill_maps) if args.kill_maps else cache / "kill-map"
    maps = [maps_dir] if maps_dir.is_file() else kill_maps_in(maps_dir)
    try:
        report = measure(
            kill_maps=maps,
            corpus=Path(args.corpus),
            lake=Path(args.lake),
            memory=Path(args.memory),
            collected=Path(args.collected),
            cache=cache,
            refresh=args.refresh_collect,
            collect_if_empty=Path(args.collected).resolve() == (cache / "collected.json").resolve(),
        )
        _refuse_zero(report, Path(args.lake), Path(args.memory))
    except Missing as gap:
        page = "\n".join(
            [
                "test-value: cannot report — a signal is missing, and an absent signal is not a"
                " zero.",
                f"  signal: {gap.signal}",
                f"  why:    {gap.why}",
                "  build it with:",
                f"      {gap.command}",
                "exit 2: nothing was measured for that signal.",
            ]
        )
        _emit(page, out)
        return 2
    if args.json:
        page = value_report.as_json(report)
    elif args.deletion_queue:
        page = value_report.render_deletion_queue(report)
    elif args.prune_candidates:
        page = value_report.render_candidates(report)
    else:
        page = value_report.render(report)
    _emit(page, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
