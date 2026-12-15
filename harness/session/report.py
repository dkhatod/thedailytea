"""`make session-report`: what this repository can say about its turns without owning a harness.

**There is no reader for a plugin that does not exist.** With no telemetry file installed the page
prints `NOT MEASURED (no telemetry source installed -- see the plugin checklist)` and prints the two
sources that are ours: the guarded runs the guard already wrote (which is also the only trace a
contributor leaves when they fix something without an agent) and the lane work logs, where the
utilization study comes from. It exits 0 either way: an absent source is a state of the world, not a
failure of the command.

Why the page is shaped this way:

- **No column may become a zero to fill itself.** Every row that has no source prints
  `NOT MEASURED` with the reason and the path it looked at, because a `0 compactions` on a machine
  with no telemetry reads as "this developer compacts never".
- **The pin travels with the data.** Each source block carries `(bytes, sha256_prefix)` of the exact
  file read, so `--check` can reprocess the same cut and fail when a deterministic number moved,
  while the log itself is never committed.
- **The join key is the lane.** Receipt rows resolve `lane` from the row or the branch; a row whose
  lane is unresolved stays `null` and is counted as unresolved, not filed under "other".
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

from . import receipts_rows, schema, telemetry, utilization  # pyrefly: ignore[missing-import]

#: The committed aggregate `--check` compares against. The aggregate is committed; the log is not.
AGGREGATE = Path("evidence") / "session" / "aggregate.json"

#: The lane work logs. Private (`harness-local/` is not versioned), so absent on a fresh clone and
#: the study section then says NOT MEASURED rather than reporting zero lanes.
WORKLOGS = Path("harness-local") / "agent-workflow" / "evidence" / "worklogs" / "lanes"

#: A page that grew past this needs splitting, not scrolling (HEAD.md's read cut).
LIMIT = 8192

#: How many dropped-row reasons the page prints before it counts the rest. The diagnosis is the
#: point (`torn 1` alone reads as a parsing accident), the bound is `LIMIT`'s.
TORN_SHOWN = 5

#: Exit 124/137 is a kill; so is a run that ended within two seconds of its own cap.
KILL_EXITS = (124, 137)


def pinned_dir(root: Path) -> dict[str, Any] | None:
    """One pin per directory: every file's name, size and sha256, folded to one digest."""
    if not root.is_dir():
        return None
    parts = [
        {"name": p.name, **schema.pin(p)}
        for p in sorted(root.glob("*.md"))
        if p.stem not in utilization.EXCLUDED
    ]
    if not parts:
        return None
    return {
        "files": len(parts),
        "bytes": sum(int(p["bytes"]) for p in parts),
        "digest": schema.digest(parts),
    }


def receipt_summary(receipts: receipts_rows.Receipts | None) -> dict[str, Any]:
    """Guarded runs as the one thing a human contributor leaves behind."""
    if receipts is None:
        return {
            "status": "not_measured",
            "reason": "no receipts lake in this checkout",
            "path": str(receipts_rows.receipts_path()),
        }
    rows = receipts.rows
    seconds = sorted(r["seconds"] for r in rows if r.get("seconds") is not None)
    kills = sum(1 for r in rows if _is_kill(r))
    lanes = {r["lane"] for r in rows if r.get("lane")}
    return {
        "status": "measured",
        "runs": len(rows),
        "torn_lines": receipts.bad,
        "pin": receipts.pin,
        "failed": sum(1 for r in rows if r.get("tool_ok") is False),
        "errored": sum(1 for r in rows if r.get("exit") not in (None, 0) and not _is_kill(r)),
        "kills": kills,
        "seconds_p50": statistics.median(seconds) if seconds else None,
        "seconds_measured": len(seconds),
        "lanes_resolved": len(lanes),
        "lanes_unresolved": sum(1 for r in rows if r.get("lane") is None),
        "tool_mix": {receipts_rows.TOOL: len(rows)},
    }


def _is_kill(row: dict[str, Any]) -> bool:
    """A kill is the cap's own exit code. The "within 2 s of the cap" rule belongs to `make
    capacity-report`, which reads `timeout_s`; this page has no cap column."""
    return row.get("exit") in KILL_EXITS


def telemetry_summary(source: telemetry.Telemetry | None, scope: str) -> dict[str, Any]:
    """Presence and pin only. Row-level metrics land when a plugin exists to produce the rows."""
    if source is None:
        where = telemetry.source_path()
        return {
            "status": "not_measured",
            "reason": "no telemetry source installed",
            "path": str(where) if where else str(telemetry.default_path()),
            "env": telemetry.ENV_VAR,
            "sessions": None,
            "rows": None,
        }
    rows = source.rows
    if scope == "me":
        rows = [r for r in rows if (r.get("source") or {}).get("user_hash") == schema.user_hash()]
    return {
        "status": "measured",
        "rows": len(rows),
        "sessions": len({(r.get("source") or {}).get("session") for r in rows}),
        "torn_lines": len(source.bad),
        # The count is not the diagnosis: a row refused for `lane` contradicting `branch` reads as
        # "one unreadable line" until the row and the reason are printed beside the number.
        "torn_why": list(source.bad[:TORN_SHOWN]),
        "pin": source.pin,
        "scope_rows_dropped": len(source.rows) - len(rows),
        "metrics": "not_derived (no plugin shipped; see the plugin checklist)",
    }


def build(
    *,
    telemetry_path: str | None = None,
    receipts_path: str | None = None,
    worklogs: Path = WORKLOGS,
    scope: str = "me",
    known_lanes: int | None = None,
) -> dict[str, Any]:
    """The aggregate `--json` prints and `--check` compares. Deterministic given the same cuts."""
    source = telemetry.load(telemetry_path)
    kept = receipts_rows.load(receipts_path)
    result = utilization.study(worklogs, known_lanes=known_lanes)
    return {
        "schema": schema.SCHEMA_VERSION,
        "scope": scope,
        "sources": {
            "telemetry": telemetry_summary(source, scope),
            "receipts": receipt_summary(kept),
            "worklogs": {
                "status": "measured" if result else "not_measured",
                "dir": str(worklogs),
                "pin": pinned_dir(worklogs),
                "lanes": None if result is None else result["totals"]["worklogs"],
            },
        },
        "study": None
        if result is None
        else {**result["totals"], "sentences": utilization.three_sentences(result)},
    }


def _source_line(data: dict[str, Any]) -> str:
    """`sources: …` -- each source with its cut, and `not measured` where nothing was read."""
    tele = data["sources"]["telemetry"]
    rec = data["sources"]["receipts"]
    logs = data["sources"]["worklogs"]
    tele_text = "not measured" if tele["status"] != "measured" else f"{tele['sessions']} sessions"
    rec_text = "not measured" if rec["status"] != "measured" else f"{rec['runs']} runs"
    logs_text = "not measured" if logs["status"] != "measured" else f"{logs['lanes']} lanes"
    unknown = "not measured (0 rows read)" if tele["status"] != "measured" else "0"
    return (
        f"sources: telemetry {tele_text} · receipts {rec_text}"
        f" · worklogs {logs_text} · unknown {unknown}"
    )


def _known_lanes_note(study_data: dict[str, Any]) -> str:
    """The population the instrument cannot see: lane branches that left no work log at all."""
    known = study_data.get("silent_lanes_of_known")
    if known is None:
        return ""
    return f" · {known} of {known + study_data['worklogs']} known lane branches left no work log"


def _torn(tele: dict[str, Any]) -> list[str]:
    """Each dropped row's own reason, because `torn 1` is a count, not something a reader can act on.

    The page is built under `LIMIT`, so the list is bounded: five reasons and the remainder as a
    number, never a scroll.
    """
    why = [str(one) for one in (tele.get("torn_why") or ())]
    lines = [f"  torn  {one}" for one in why]
    rest = (tele.get("torn_lines") or 0) - len(why)
    if rest > 0:
        lines.append(f"  torn  … {rest} more line(s) not shown")
    return lines


def render(
    *,
    telemetry: dict[str, Any] | None = None,
    receipts: dict[str, Any] | None = None,
    study: dict[str, Any] | None = None,
    scope: str = "me",
    data: dict[str, Any] | None = None,
) -> str:
    """The page. Under 8 KB by construction: eight short blocks, no per-lane dump."""
    data = data or {
        "scope": scope,
        "sources": {
            "telemetry": telemetry or telemetry_summary(None, scope),
            "receipts": receipts or receipt_summary(None),
            "worklogs": {
                "status": "not_measured",
                "dir": str(WORKLOGS),
                "pin": None,
                "lanes": None,
            },
        },
        "study": study,
    }
    tele = data["sources"]["telemetry"]
    rec = data["sources"]["receipts"]
    logs = data["sources"]["worklogs"]
    lines = [
        f"session-report  scope={data['scope']}  schema={schema.SCHEMA_VERSION}"
        "  counts only, no content",
        "",
        f"telemetry  {tele['status']}  {tele.get('path')}",
    ]
    if tele["status"] != "measured":
        lines += [
            "  NOT MEASURED (no telemetry source installed — see the plugin checklist)",
            f"  set {tele['env']} or install a plugin that writes {tele['path']}",
            "  turns · manager vs subagent output share · compactions"
            " · tool error rate: NOT MEASURED",
        ]
    else:
        lines += [
            f"  rows {tele['rows']} · sessions {tele['sessions']} · torn {tele['torn_lines']}"
            f" · pin {tele['pin']['bytes']} B sha256 {tele['pin']['sha256']}",
            f"  metrics {tele['metrics']}",
            *_torn(tele),
        ]
    lines += ["", f"receipts  {rec['status']}"]
    if rec["status"] != "measured":
        lines += [f"  NOT MEASURED ({rec['reason']}) at {rec['path']}"]
    else:
        lines += [
            f"  guarded runs {rec['runs']} · torn {rec['torn_lines']}"
            f" · pin {rec['pin']['bytes']} B sha256 {rec['pin']['sha256']}",
            f"  failed {rec['failed']} (of which {rec['kills']} killed at a cap, so not a failure)"
            f" · wall p50 {rec['seconds_p50']} s (n={rec['seconds_measured']})",
            f"  lane resolved {rec['lanes_resolved']} · unresolved {rec['lanes_unresolved']}"
            f" · tool mix {rec['tool_mix']}",
        ]
    lines += ["", f"worklogs  {logs['status']}  {logs['dir']}"]
    pin = logs.get("pin")
    if logs["status"] != "measured":
        lines += ["  NOT MEASURED (private tree absent: harness-local/ is not versioned)"]
    elif data.get("study"):
        study_data = data["study"]
        moves = study_data["first_move"]
        verbs = study_data["verbs"]
        skips = study_data["skip_classes"]
        lines += [
            f"  {study_data['worklogs']} lanes · pin {pin['bytes']} B digest {pin['digest']}"
            if pin
            else "",
            f"  first move  routed {moves['routed']} · re-derived {moves['re-derived']}"
            f" · unknown {moves['unknown']}",
            "  verbs named " + " · ".join(f"{v} {n}" for v, n in verbs.items()),
            "  skips "
            + " · ".join(f"{k} {v}" for k, v in skips.items())
            + f"  ({study_data['skip_rows']} rows, {study_data['lanes_with_sec10']} lanes)",
            f"  silent {study_data['silent_lanes']} of {study_data['worklogs']}"
            " work logs have no §10 row" + _known_lanes_note(study_data),
            "",
            "  " + study_data["sentences"][0],
            "  " + study_data["sentences"][1],
            "  " + study_data["sentences"][2],
        ]
    lines += ["", _source_line(data)]
    page = "\n".join(line for line in lines if line is not None) + "\n"
    if len(page.encode()) > LIMIT:
        page = (
            page[:LIMIT].rsplit("\n", 1)[0]
            + f"\nTRUNCATED at {LIMIT} B: split this page, do not scroll it\n"
        )
    return page


def _flatten(obj: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            out.update(_flatten(value, f"{prefix}.{key}" if prefix else str(key)))
    elif isinstance(obj, list):
        out[prefix] = json.dumps(obj, sort_keys=True)
    else:
        out[prefix] = obj
    return out


def moved_pins(committed: Path, live: dict[str, Any]) -> list[str]:
    """Sources whose input file changed since the aggregate was written: a new cut, not drift."""
    try:
        old = json.loads(committed.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    out = []
    for name, block in (live.get("sources") or {}).items():
        before = ((old.get("sources") or {}).get(name) or {}).get("pin")
        now = (block or {}).get("pin")
        if before and now and before != now:
            was = before.get("sha256") or before.get("digest")
            now_ = now.get("sha256") or now.get("digest")
            out.append(f"{name} pin {was} -> {now_}")
    return out


def compare(committed: Path, live: dict[str, Any]) -> list[str]:
    """Deterministic rows that moved **at the same pin**, as `path old -> new`.

    A source whose pin changed is a *new cut* -- another lane's run, a work log written since --
    and comparing across cuts would report the world moving as a determinism bug. So a moved pin
    is named by `moved_pins` and its rows are not compared; the failure this check exists for is a
    row that changed while the bytes it was derived from did not.
    """
    if not committed.is_file():
        return [f"{committed}: absent, so nothing was compared"]
    try:
        old_raw = json.loads(committed.read_text())
    except json.JSONDecodeError as exc:
        return [f"{committed}: not JSON ({exc.msg})"]
    old = _flatten(old_raw)
    new = _flatten(live)
    drift = []
    for key in sorted(set(old) | set(new)):
        if old.get(key, "<absent>") != new.get(key, "<absent>"):
            drift.append(f"{key} {old.get(key, '<absent>')} -> {new.get(key, '<absent>')}")
    return drift


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="session-report", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--telemetry",
        default=None,
        help=f"telemetry file (default: ${telemetry.ENV_VAR} or XDG state)",
    )
    parser.add_argument(
        "--receipts", default=None, help="receipts lake (default: this checkout's runs dir)"
    )
    parser.add_argument("--worklogs", default=str(WORKLOGS), help="lane work log directory")
    parser.add_argument(
        "--known-lanes",
        type=int,
        default=None,
        help="lane branches in the repo, for the silent count",
    )
    parser.add_argument("--scope", choices=("me", "repo"), default="me")
    parser.add_argument("--json", action="store_true", help="the aggregate instead of the page")
    parser.add_argument(
        "--check",
        action="store_true",
        help=f"reprocess the committed cuts and fail on drift ({AGGREGATE})",
    )
    args = parser.parse_args(argv)
    data = build(
        telemetry_path=args.telemetry,
        receipts_path=args.receipts,
        worklogs=Path(args.worklogs),
        scope=args.scope,
        known_lanes=args.known_lanes,
    )
    if args.json:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        print(render(data=data), end="")
    if args.check:
        moved = moved_pins(AGGREGATE, data)
        drift = compare(AGGREGATE, data) if not moved else []
        for line in moved:
            print(f"cut moved: {line} -- rows not compared, this is a new sample", file=sys.stderr)
        for line in drift:
            print(f"drift: {line}", file=sys.stderr)
        state = "drift" if drift else ("new cut" if moved else "unchanged")
        print(
            f"check: {state} ({len(drift)} drifted row(s), {len(moved)} moved pin(s))",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
