"""The blind review's verdict as data: one fixed JSON file and the refusal a lander reads.

`docs/harness/REVIEW.md` owns the convention. The reviewer (or the manager from the review's
closing block) writes `harness-local/agent-workflow/reviews/<lane>.json`:

    {"lane": "lane/x", "sha": "<reviewed tip>",
     "verdict": "trustworthy | trustworthy with the stated gap | not yet worth reading",
     "blockers": [{"claim": "...", "command": "...", "exit": 1}],
     "followups": [{"finding": "...", "owner": "...", "reversal": "...",
                    "class": "<name>" | "one-off": "<why>"}],
     "could_not_check": ["..."], "gap": "..."}

A landing may proceed only with verdict `trustworthy` or `trustworthy with the stated gap` AND
`blockers: []`. `trustworthy with the stated gap` must record its gap in `could_not_check`
(non-empty) or the optional `gap` string (non-empty); plain `trustworthy` needs none. Any blocker
reopens the lane; every follow-up is appended to `FOLLOWUPS.md`. Each follow-up carries exactly
one class marker: `class: <name>` must name a row in `scripts/defect_classes.json` (otherwise
`--check` reds `CLASS WITHOUT A ROW`), while `one-off: <why>` stays in `FOLLOWUPS.md`. The
validator prints the follow-up rows (`--followups` prints only those rows).

    uv run python scripts/review_verdict.py --check <verdict.json>
    uv run python scripts/review_verdict.py --followups <verdict.json>

| exit | means |
| ---- | ----- |
| 0 | landable: parses, required keys, landable verdict, `blockers == []`, `lane`/`sha` set |
| 1 | refused by name: `BAD VERDICT FILE` / `NOT LANDABLE` / `BLOCKED` / `CLASS WITHOUT A ROW` |
|   | `UNSTATED GAP` |
| 2 | `NOT MEASURED`: the verdict file is absent |

**What it cannot see.** It cannot tell whether a verdict was earned, only that the reviewer signed
the fixed shape. It does not check that `sha` exists in Git or that the review is current — that
is `scripts/reviews.py`'s ledger question.
The same command reads the reviewer's lake brief for one lane sha/base (read-only; no tests
run):

    uv run python scripts/review_verdict.py --brief <reviewed-tip> --base <base>

A run is trusted only with a whole-change content proof, matching env fingerprint and a clean
sha (or recorded worktree blobs); wrong sha/content, env mismatch or missing snapshot, dirty
unblobbed worktree, receipts and killed runs are UNKNOWN/PARTIAL. Missing lake or unresolved
sha/base exits 2 and says UNKNOWN; gaps and the exact observed backfill command are printed for
`could_not_check`.

"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[1] / "harness" / "bin"))

import verify_tally  # pyrefly: ignore[missing-import]
from harness.core import proc  # pyrefly: ignore[missing-import]
from harness.core.home import shared_checkout  # pyrefly: ignore[missing-import]
from tools.test_visibility import lake as lake_mod  # pyrefly: ignore[missing-import]
from tools.test_visibility import runner_common  # pyrefly: ignore[missing-import]
from verdict import (  # pyrefly: ignore[missing-import]
    is_test_file,
    modules_touched,
    tests_that_reach,
)
from verdict_lake import (  # pyrefly: ignore[missing-import]
    blob_ids,
    evidence_by_module,
    gaps_for,
    measured_paths,
    open_lake,
    recent_shas,
)
from verdict_sources import read_lake  # pyrefly: ignore[missing-import]

REQUIRED = ("lane", "sha", "verdict", "blockers", "followups", "could_not_check")
LANDABLE = ("trustworthy", "trustworthy with the stated gap")
GAPFUL = "trustworthy with the stated gap"
NOT_LANDABLE = "not yet worth reading"
BLOCKER_KEYS = ("claim", "command", "exit")
FOLLOWUP_KEYS = ("finding", "owner", "reversal")
MARKERS = ("class", "one-off")
ROSTER = Path(__file__).resolve().parent / "defect_classes.json"
REVIEWS = Path("harness-local/agent-workflow/reviews")


class Refused(Exception):
    """A verdict file this reader will not pass on, with the named reason."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def load(path: Path) -> dict[str, Any]:
    """Parse a verdict file, or raise `Refused` with `BAD VERDICT FILE: ...`."""
    if not path.exists():
        raise FileNotFoundError(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Refused(f"BAD VERDICT FILE: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise Refused("BAD VERDICT FILE: top level must be an object")
    for key in REQUIRED:
        if key not in data:
            raise Refused(f"BAD VERDICT FILE: missing key {key}")
    for key in ("lane", "sha", "verdict"):
        if not isinstance(data[key], str) or not data[key].strip():
            raise Refused(f"BAD VERDICT FILE: empty {key}")
    for key in ("blockers", "followups", "could_not_check"):
        if not isinstance(data[key], list):
            raise Refused(f"BAD VERDICT FILE: key {key} must be a list")
    if "gap" in data and not isinstance(data["gap"], str):
        raise Refused("BAD VERDICT FILE: key gap must be a string")
    for index, blocker in enumerate(data["blockers"]):
        _require_shape(blocker, BLOCKER_KEYS, f"blocker {index}")
    for index, followup in enumerate(data["followups"]):
        _require_shape(followup, FOLLOWUP_KEYS, f"followup {index}")
        _require_marker(followup, index)
    return data


def _require_shape(entry: object, keys: tuple[str, ...], label: str) -> None:
    if not isinstance(entry, dict):
        raise Refused(f"BAD VERDICT FILE: {label} must be an object")
    for key in keys:
        if key not in entry:
            raise Refused(f"BAD VERDICT FILE: {label} missing key {key}")


def _require_marker(entry: dict[str, Any], index: int) -> None:
    present = [key for key in MARKERS if key in entry]
    if len(present) != 1:
        raise Refused(f"BAD VERDICT FILE: followup {index} needs exactly one of class or one-off")
    value = entry[present[0]]
    if not isinstance(value, str) or not value.strip():
        raise Refused(f"BAD VERDICT FILE: followup {index} empty {present[0]}")


def roster_classes(path: Path = ROSTER) -> set[str]:
    """The class names in `scripts/defect_classes.json`, refusing a missing or malformed roster."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise Refused(f"BAD ROSTER: {path.name}: {exc}") from exc
    rows = data.get("classes") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise Refused(f"BAD ROSTER: {path.name}: classes must be a list")
    return {
        row["class"] for row in rows if isinstance(row, dict) and isinstance(row.get("class"), str)
    }


def review_path(root: Path, lane: str) -> Path:
    """The lane's verdict file: the shared checkout's reviews first, then this tree's copy."""
    name = f"{lane.rsplit('/', 1)[-1]}.json"
    local = root / REVIEWS / name
    shared = shared_checkout(root).resolve()
    if shared != root.resolve():
        candidate = shared / REVIEWS / name
        if candidate.is_file():
            return candidate
    return local


def check(data: dict[str, Any], *, roster: Path = ROSTER, at: str | None = None) -> str:
    """Return the OK line, or raise `Refused` with the refusal a lander acts on."""
    verdict = data["verdict"]
    if verdict == NOT_LANDABLE:
        raise Refused(f"NOT LANDABLE: verdict {NOT_LANDABLE}")
    if verdict not in LANDABLE:
        raise Refused(f"BAD VERDICT FILE: unknown verdict: {verdict}")
    if data["blockers"]:
        claims = "; ".join(
            str(blocker.get("claim", "unnamed blocker")) for blocker in data["blockers"]
        )
        raise Refused(f"BLOCKED: blockers non-empty: {claims}")
    if at is not None and data["sha"] != at:
        raise Refused(
            f"STALE: reviewed sha {data['sha'][:9]} is not the lane tip {at[:9]} — a delta "
            "review at the tip is required"
        )
    named = [(index, row["class"]) for index, row in enumerate(data["followups"]) if "class" in row]
    if named:
        known = roster_classes(roster)
        for index, name in named:
            if name not in known:
                raise Refused(
                    f"CLASS WITHOUT A ROW: followup {index} names class {name} with no row in "
                    "scripts/defect_classes.json"
                )
    gap = data.get("gap")
    if verdict == GAPFUL and not (
        data["could_not_check"] or (isinstance(gap, str) and gap.strip())
    ):
        raise Refused(f"UNSTATED GAP: verdict {GAPFUL} needs could_not_check or gap non-empty")
    return f"OK: {data['lane']} @ {data['sha']}: {verdict}"


def _cell(value: object) -> str:
    text = " ".join(str(value).split())
    return text.replace("|", "\\|")


def followup_rows(data: dict[str, Any], today: dt.date | None = None) -> list[str]:
    """The rows ready to append to `FOLLOWUPS.md`, one per follow-up."""
    stamp = today or dt.date.today()
    date = f"{stamp.day} {stamp.strftime('%b')}"
    subject = f"`{_cell(data['lane'])}` @ `{_cell(data['sha'])}`"
    return [
        "| "
        + " | ".join(
            (
                date,
                subject,
                _cell(row.get("finding", "")),
                _cell(row.get("owner", "")),
                _cell(row.get("reversal", "")),
            )
        )
        + " |"
        for row in data["followups"]
    ]


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_LIMIT = 32
ENV_KEYS = (
    "python_version",
    "pillow_version",
    "platform",
    "corpus_present",
    "model_files_present",
    "parameters",
)


def repo_root() -> Path:
    return ROOT


def current_env(root: Path) -> dict[str, Any]:
    snapshot = runner_common.build_snapshot(root).get("env") or {}
    return {key: snapshot.get(key) for key in ENV_KEYS}


def _git(root: Path, *args: str) -> str | None:
    done = proc.run(["git", *args], cwd=root)
    return done.stdout.strip() if done.code == 0 else None


def _resolve(root: Path, ref: str) -> str | None:
    if not ref or ref.startswith("-"):
        return None
    return _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")


def _lines(text: str | None) -> tuple[str, ...]:
    return tuple(line.strip() for line in (text or "").splitlines() if line.strip())


def _normal(value: Any) -> Any:
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return value
        return parsed if isinstance(parsed, dict) else value
    return value


def _env_status(recorded: dict[str, Any] | None, expected: dict[str, Any]) -> tuple[str, str]:
    if recorded is None or all(recorded.get(key) is None for key in ENV_KEYS):
        return "unknown", "env unknown: no env snapshot"
    missing = [key for key in ENV_KEYS if recorded.get(key) is None]
    if missing:
        return "unknown", f"env unknown: {', '.join(missing)} not recorded"
    diffs = []
    for key in ENV_KEYS:
        was, want = _normal(recorded.get(key)), _normal(expected.get(key))
        if key == "parameters":
            if not isinstance(was, dict) or not isinstance(want, dict) or was != want:
                diffs.append(f"parameters recorded {was} != expected {want}")
        elif was != want:
            diffs.append(f"{key} recorded {was} != expected {want}")
    if diffs:
        return "mismatch", "env mismatch: " + "; ".join(diffs)
    return "match", "env match"


def _env_line(expected: dict[str, Any]) -> str:
    return (
        "expected env: "
        f"python {expected.get('python_version')} · pillow {expected.get('pillow_version')} · "
        f"platform {expected.get('platform')} · corpus {expected.get('corpus_present')} · "
        f"model_files {expected.get('model_files_present')} · "
        f"parameters {json.dumps(expected.get('parameters'), sort_keys=True)}"
    )


def _run_rows(conn: Any, candidate_shas: tuple[str, ...]) -> list[dict[str, Any]]:
    marks = ",".join("?" * len(candidate_shas))
    query = (
        "SELECT r.run_id, r.stage, r.verdict, g.sha, g.dirty, r.passed, r.failed, r.skipped,"  # noqa: S608
        " e.python_version, e.pillow_version, e.platform, e.corpus_present,"
        " e.model_files_present, e.parameters"
        " FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
        " LEFT JOIN env_snapshots e ON e.run_id = r.run_id"
        f" WHERE g.sha IN ({marks}) AND r.stage <> 'receipt'"
        " ORDER BY r.started_at DESC, r.run_id"
    )
    cursor = conn.execute(query, list(candidate_shas))
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def _env_from(row: dict[str, Any]) -> dict[str, Any] | None:
    values = {key: row.get(key) for key in ENV_KEYS}
    return None if all(value is None for value in values.values()) else values


def _checkout(root: Path, sha: str) -> tuple[str, bool]:
    head = _git(root, "rev-parse", "HEAD")
    status = _git(root, "status", "--porcelain")
    if head is None or status is None:
        return "current checkout: unknown (git could not read HEAD/status)", False
    dirty = bool(status.strip())
    at_sha = head == sha
    shape = f"dirty ({len(_lines(status))} uncommitted file(s))" if dirty else "clean"
    where = "at the reviewed sha" if at_sha else f"not the reviewed sha (HEAD {head[:9]})"
    return f"current checkout: {shape}, {where}", not dirty and at_sha


def _bucket_outcomes(rows: list[Any]) -> list[str]:
    buckets: dict[str, list[str]] = {}
    for row in rows:
        buckets.setdefault(str(row.outcome).lower(), []).append(str(row.nodeid))
    lines = []
    for outcome in sorted(buckets, key=lambda name: (name == "passed", name)):
        names = sorted(buckets[outcome])
        lines.append(f"  - {outcome} ({len(names)}): " + ", ".join(f"`{one}`" for one in names))
    return lines


def _module_outcomes(
    module: str,
    owner_files: tuple[str, ...],
    trusted_runs: list[Any],
    proved: dict[str, frozenset[str]],
) -> list[Any]:
    seen: dict[str, Any] = {}
    owner_set = set(owner_files)
    for run in trusted_runs:
        if module not in proved.get(run.run_id, frozenset()):
            continue
        for row in run.rows:
            if row.file in owner_set or any(row.nodeid.startswith(f"{one}::") for one in owner_set):
                seen.setdefault(row.nodeid, row)
    return list(seen.values())


def build_brief(
    conn: Any,
    *,
    sha: str,
    base: str,
    root: Path,
    expected_env: dict[str, Any],
) -> str:
    changed = _lines(_git(root, "diff", "--name-only", "--diff-filter=ACMR", base, sha))
    deleted = _lines(_git(root, "diff", "--name-only", "--diff-filter=D", base, sha))
    files = tuple(verify_tally.test_files(root=root))
    modules = modules_touched(changed)
    owners = verify_tally.owners_of(modules, files, root=root)
    needed = tests_that_reach(changed, files)
    changed_tests = tuple(path for path in changed if is_test_file(path))
    required = tuple(sorted(set(needed) | set(changed_tests)))
    candidate_shas = tuple(dict.fromkeys((sha, *recent_shas(sha, root, limit=CANDIDATE_LIMIT))))
    read = read_lake(conn, candidate_shas, base, files=files)
    run_by_id = {run.run_id: run for run in read.runs}
    rows = _run_rows(conn, candidate_shas)
    head_pairs = blob_ids([(sha, path) for path in changed], root=root)
    head_blobs = {path: blob for (_, path), blob in head_pairs.items()}
    at_shas = blob_ids([(run.sha, path) for run in read.runs for path in changed], root=root)
    proved: dict[str, frozenset[str]] = {}
    for run in read.runs:
        at_sha = {path: at_shas.get((run.sha, path)) for path in changed}
        proved[run.run_id] = measured_paths(run, head_blobs, at_sha, changed)

    classified: list[dict[str, Any]] = []
    for row in rows:
        run = run_by_id.get(str(row["run_id"]))
        env = _env_from(row)
        env_state, env_why = _env_status(env, expected_env)
        content = proved.get(str(row["run_id"])) if run is not None else None
        if run is None:
            state = "unknown"
            why = f"no suite evidence (verdict {row['verdict']})"
        elif run.dirty and run.overlay is None:
            state = "unknown"
            why = "dirty with no recorded worktree blobs"
        elif env_state != "match":
            state = "unknown"
            why = env_why
        elif not changed:
            state = "unknown"
            why = "empty change (no changed files to prove)"
        elif not content:
            state = "unknown"
            why = f"content 0/{len(changed)} changed path(s) measured"
        elif len(content) < len(changed):
            state = "partial"
            why = (
                f"content {len(content)}/{len(changed)} changed path(s) measured; "
                "not the whole change"
            )
        else:
            state = "trusted"
            why = (
                f"content {len(content)}/{len(changed)} changed path(s), "
                f"{'dirty with recorded blobs' if run.dirty else 'clean'}"
            )
        classified.append(
            {
                "row": row,
                "run": run,
                "env_state": env_state,
                "env_why": env_why,
                "content": content,
                "state": state,
                "why": why,
            }
        )

    trusted = [
        item for item in classified if item["state"] == "trusted" and item["run"] is not None
    ]
    trusted_runs = [item["run"] for item in trusted]
    trusted_proved = {run.run_id: proved[run.run_id] for run in trusted_runs}
    evidence = evidence_by_module(owners, trusted_runs, trusted_proved)
    gaps = gaps_for(owners, evidence, frozenset(p for ps in trusted_proved.values() for p in ps))
    covered_required: set[str] = set()
    for found in evidence.values():
        covered_required.update(found)
    whole = frozenset(changed)
    for run in trusted_runs:
        if proved[run.run_id] >= whole:
            covered_required.update(path for path in run.files if path in set(required))
    missing_required = tuple(sorted(set(required) - covered_required))

    lines = ["# Review evidence brief", ""]
    lines.append(f"sha: {sha}")
    lines.append(f"base: {base}")
    lines.append(
        f"changed: {len(changed)} file(s), {len(modules)} code module(s), "
        f"{len(required)} required test file(s)" + (f", {len(deleted)} deleted" if deleted else "")
    )
    checkout_line, checkout_ok = _checkout(root, sha)
    lines.append(checkout_line)
    lines.append(_env_line(expected_env))
    with suppress(Exception):
        from tools.test_visibility import lake_freshness

        fresh = lake_freshness.measure(conn=conn)
        lines.append(f"ingest-health: {fresh.field_line()}")
        if fresh.warnings:
            lines.append(f"INGEST LAG: {fresh.warning()}")
    lines.append(
        f"candidates searched: {len(candidate_shas)} sha(s) "
        f"(reviewed sha + newest {CANDIDATE_LIMIT} lake shas)"
    )
    lines += ["", "## Runs (newest first)", ""]
    if not rows:
        lines.append("- none recorded at these shas — UNKNOWN")
    for item in classified:
        row = item["row"]
        run = item["run"]
        content = item["content"]
        paths = f"{len(content)}/{len(changed)}" if content is not None else "unknown"
        tag = {"trusted": "TRUSTED", "partial": "PARTIAL"}.get(item["state"], "UNKNOWN")
        if item["state"] == "trusted":
            detail = f"{tag} — {item['why']}, {item['env_why']}"
        else:
            detail = f"{tag} — {item['why']}"
        lines.append(
            f"- `{row['run_id']}` {row['stage']} {row['verdict']} @ {str(row['sha'])[:9]}"
            f"{' (base)' if row['sha'] == base else ''}"
            f" passed={row['passed']} failed={row['failed']} skipped={row['skipped']}"
            f" content={paths}: {detail}"
        )
    if read.receipts:
        lines.append(
            f"- receipts shown: {len(read.receipts)} guarded run(s) at these shas; no per-test rows"
        )

    if not trusted_runs:
        lines.append("")
        lines.append(f"UNKNOWN: no trusted suite run for {sha[:9]}")

    lines += ["", "## Owner tests and outcomes", ""]
    if not modules:
        lines.append("- no code modules changed")
    for module in modules:
        owner_files = owners.get(module, ())
        executed = evidence.get(module, ())
        if not owner_files:
            lines.append(f"- `{module}`: no test names it — write a test that names {module}")
            continue
        lines.append(
            f"- `{module}`: {len(executed)} of {len(owner_files)} owner test(s) executed"
            + (f" (owners: {', '.join(f'`{one}`' for one in owner_files)})" if not executed else "")
        )
        outcomes = _module_outcomes(module, owner_files, trusted_runs, trusted_proved)
        for outcome_line in _bucket_outcomes(outcomes):
            lines.append(outcome_line)

    lines += ["", "## Env fingerprint / scope", ""]
    lines.append(f"- {_env_line(expected_env).removeprefix('expected ')}")
    matched = [item for item in classified if item["env_state"] == "match"]
    if matched:
        lines.append(f"- env match: {len(matched)} run(s)")
    for item in classified:
        if item["env_state"] != "match":
            row = item["row"]
            lines.append(f"- `{row['run_id']}`: {item['env_why']}")
    if not classified:
        lines.append("- no runs recorded")

    gap_lines: list[str] = []
    for gap in gaps:
        if not gap.owners:
            gap_lines.append(f"- module `{gap.module}`: no test names it")
        else:
            gap_lines.append(
                f"- module `{gap.module}`: {len(gap.executed)} of {len(gap.owners)}"
                " owner test(s) executed"
            )
    for missing in missing_required:
        gap_lines.append(f"- required test file not executed in a trusted run: `{missing}`")
    for unmapped in sorted(
        path for path in changed if path.endswith((".svelte", ".ts")) and not is_test_file(path)
    ):
        gap_lines.append(f"- no python owner-test mapping for `{unmapped}`")
    if not trusted_runs:
        gap_lines.append(
            f"- no trusted suite run for `{sha[:9]}` "
            f"(searched {len(candidate_shas)} candidate sha(s))"
        )
    for item in classified:
        row = item["row"]
        if item["state"] != "trusted" and row["sha"] == sha:
            state = "PARTIAL" if item["state"] == "partial" else "UNKNOWN"
            gap_lines.append(f"- run `{row['run_id']}` is {state}: {item['why']}")
    if not read.has_base:
        failed = any(
            str(row.outcome).lower() not in ("passed", "skipped", "xfail")
            for run in trusted_runs
            for row in run.rows
        ) or any(str(item["row"]["verdict"]) == "red" for item in trusted)
        suffix = " — reds at this sha are unattributed" if failed else ""
        gap_lines.append(f"- base `{base[:9]}`: no suite run recorded{suffix}")
    if not checkout_ok:
        gap_lines.append(
            f"- current checkout is not a clean tree at `{sha[:9]}`: "
            "fresh runs from it will not measure this sha"
        )
    lines += ["", "## Could not check / gaps", ""]
    lines += gap_lines or ["- none"]

    backfill_files = sorted({one for gap in gaps for one in gap.owners} | set(missing_required))
    fresh_lines: list[str] = []
    if backfill_files:
        listed = " ".join(backfill_files)
        fresh_lines.append(
            f"- backfill missing test evidence in a clean worktree at `{sha[:9]}`: "
            f'`TDTOBS_TESTS_OBSERVE=verify-changed make tests FILES="{listed}"`'
        )
    for module in modules:
        if not owners.get(module):
            fresh_lines.append(f"- write a test that names {module}")
    lines += ["", "## Must run fresh", ""]
    lines += fresh_lines or ["- none"]
    lines.append("")
    return "\n".join(lines)


def brief_main(sha_ref: str, base_ref: str) -> int:
    root = repo_root()
    sha = _resolve(root, sha_ref)
    base = _resolve(root, base_ref)
    if sha is None or base is None:
        which = sha_ref if sha is None else base_ref
        print(f"review_verdict: UNKNOWN: {which} is not a commit", file=sys.stderr)
        return 2
    path = Path(lake_mod.lake_path())
    if not path.is_file():
        print(f"review_verdict: UNKNOWN: no lake at {path}", file=sys.stderr)
        return 2
    conn = open_lake(root)
    try:
        print(build_brief(conn, sha=sha, base=base, root=root, expected_env=current_env(root)))
    finally:
        conn.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check", metavar="PATH", help="validate a verdict file and print its follow-ups"
    )
    mode.add_argument("--followups", metavar="PATH", help="print only the follow-up rows")
    mode.add_argument("--brief", metavar="SHA", help="read the reviewer lake brief at one sha/base")
    parser.add_argument("--base", metavar="REF", help="base commit for --brief")
    args = parser.parse_args(argv)
    if args.brief:
        if not args.base:
            parser.error("--brief requires --base REF")
        return brief_main(args.brief, args.base)
    if args.base:
        parser.error("--base requires --brief SHA")
    path = Path(args.check or args.followups)
    try:
        data = load(path)
    except FileNotFoundError:
        print(f"NOT MEASURED: verdict file absent: {path}", file=sys.stderr)
        return 2
    except Refused as refused:
        print(refused.reason, file=sys.stderr)
        return 1
    if args.check:
        try:
            print(check(data))
        except Refused as refused:
            print(refused.reason, file=sys.stderr)
            return 1
    for row in followup_rows(data):
        print(row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
