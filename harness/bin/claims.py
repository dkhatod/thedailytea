#!/usr/bin/env python
"""The register that makes a claim falsifiable, and the score that keeps it honest.

A prediction written after the fact is a story, and a story cannot be wrong. This module owns the
one place a lane must write its prediction **before** the work lands, so that a later reader can
tell a lucky lane from a good one. Three mechanisms do that work, and each is worth its lines only
because a cheaper version of it lies:

1. **`confidence` is required, 0-1.** A prediction without a number cannot be scored, and an
   unscored prediction is a sentence. A missing or out-of-range confidence is therefore a defect,
   not a default.
2. **An outcome is a new row.** `--judge` never edits the prediction it judges: it appends
   ``{"outcome_of": id, "verdict": ..., "evidence": ...}``. The file is append-only, so the original
   line is byte-identical afterwards and a later reader can see what was predicted *before* the
   result was known. An edited row cannot carry that evidence; an appended one can.
3. **The retro-fit guard.** ``written`` must not be later than the commit that last touched any of
   the row's ``implements`` paths. A claim about code that already merged was written after the
   merge, so its confidence is a story. A row may escape the guard only by declaring
   ``backfilled: true`` with a reason, and a backfilled row is **quarantined in the score**:
   counted, printed, and never mixed into the calibration sentence. You cannot retro-fit silently,
   and you cannot quote the number you gained by doing it.

What the guard cannot see, said plainly: it compares against the *last* commit that touched the
path, so a later unrelated commit to the same file makes an older honest claim look retro-fitted. It
reports the sha and date it compared, so the reader can audit that rather than trust it. It also
cannot see a claim whose target is absent -- that row is *guard-inactive*, and `--check` prints it
as ``forward`` instead of calling an absent target a pass. A register outside a git checkout makes
the guard measure nothing at all, and it says ``NOT MEASURED`` rather than passing every row.

An expired claim with no judgement scores as **failed**: silence is not a pass, the same rule the
evidence gate applies to absence. `--expired` exits 1 for the same reason -- an expired claim is an
unmeasured prediction, and unmeasured is not held.

`--lane NAME` narrows `--check` and `--score` to one lane's rows and prints the tally a report can
paste instead of describing -- ``lane/<name>: N rows, H held, O open`` -- so "did this lane's rows
resolve?" is answered by the register, not by the lane's own prose. It is read-only: the lane still
records each outcome with `--judge`, and an unknown lane is exit 2 rather than a quiet zero.

Exit codes: 0 = green (or a list printed); 1 = red (a defect or an expired claim); 2 = usage or an
unreadable register. The real code is repeated on the last stderr line as ``claims: exit <n> --
<why>``, because a failed `make` recipe reports 2 whatever the command returned.

Standalone: ``uv run python harness/bin/claims.py`` -- no Makefile needed.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

REGISTER = Path(__file__).resolve().parents[2] / "claims.jsonl"
VERDICTS = ("held", "failed")
EXIT_OK, EXIT_RED, EXIT_USAGE = 0, 1, 2

#: The one home for a rate's string (ADR 0195). `sys.path` because this file runs as a script from
#: `harness/bin/`, where the repository root is not on the path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from harness.core.denominator import (  # noqa: E402  # pyrefly: ignore[missing-import]
    denominator,
)

# The score prints at most this many rows before it stops grouping by lane.
MAX_GROUPS = 40


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _parse_instant(text: object) -> datetime.datetime | None:
    """An ISO instant, with or without ``Z``. Naive values are read as UTC, never as local time."""
    if not isinstance(text, str) or not text.strip():
        return None
    raw = text.strip().replace("Z", "+00:00")
    try:
        stamp = datetime.datetime.fromisoformat(raw)
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=datetime.UTC)


def _parse_day(text: object) -> datetime.date | None:
    """An expiry is a day, so a stamp is truncated to its day rather than rejected."""
    if not isinstance(text, str) or not text.strip():
        return None
    stamp = _parse_instant(text)
    if stamp is not None:
        return stamp.date()
    try:
        return datetime.date.fromisoformat(text.strip())
    except ValueError:
        return None


def _confidence(row: dict) -> float | None:
    predicted = row.get("predicted")
    if not isinstance(predicted, dict):
        return None
    value = predicted.get("confidence")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if 0.0 <= float(value) <= 1.0 else None


# --- the file ------------------------------------------------------------------------------------


def load(path: Path) -> tuple[list[dict], list[dict], list[str]]:
    """Read the register into predictions, judgements and the lines that parsed to neither."""
    predictions: list[dict] = []
    judgements: list[dict] = []
    broken: list[str] = []
    if not path.exists():
        return predictions, judgements, broken
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            broken.append(f"line {number}: not JSON ({exc.msg})")
            continue
        if not isinstance(row, dict):
            broken.append(f"line {number}: not an object")
            continue
        if "outcome_of" in row:
            judgements.append(row)
        elif "id" in row:
            predictions.append(row)
        else:
            broken.append(
                f"line {number}: neither a prediction (no id) nor an outcome (no outcome_of)"
            )
    return predictions, judgements, broken


def _append(path: Path, row: dict) -> None:
    """Append one line with O_APPEND and fsync: the register is append-only by construction."""
    payload = json.dumps(row, ensure_ascii=False, sort_keys=False)
    if "\n" in payload:  # a value carrying a newline would break the one-row-per-line contract
        raise ValueError("row cannot contain a newline")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        handle.write(payload + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _verdicts(judgements: list[dict]) -> dict[str, dict]:
    """The last judgement for each id wins: a correction is a new row, so order is the authority."""
    latest: dict[str, dict] = {}
    for row in judgements:
        key = row.get("outcome_of")
        if isinstance(key, str):
            latest[key] = row
    return latest


# --- git: the retro-fit guard --------------------------------------------------------------------


def _git_root(near: Path) -> Path | None:
    """The checkout that owns the register, or None.

    Resolved rather than assumed: a register read with ``--file`` from elsewhere must not
    silently guard itself against an unrelated repository that happens to hold the same name.
    When this returns None the guard has measured **nothing**, and `--check` says so instead
    of calling each row forward.
    """
    try:
        done = subprocess.run(
            ["git", "-C", str(near), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    top = done.stdout.strip()
    return Path(top) if done.returncode == 0 and top else None


def _last_commit(root: Path, relative: str) -> tuple[str, datetime.datetime] | None:
    """The newest commit touching ``relative``, as (short sha, committer instant); None if never."""
    try:
        done = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%h%x09%cI", "--", relative],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0 or not done.stdout.strip():
        return None
    sha, _, stamp = done.stdout.strip().partition("\t")
    instant = _parse_instant(stamp)
    return (sha, instant) if sha and instant else None


def _retro_fit(row: dict, root: Path) -> tuple[str, datetime.datetime, datetime.datetime] | None:
    """(path, written, commit instant) when the row was written after its target's commit."""
    written = _parse_instant(row.get("written"))
    targets = row.get("implements")
    if written is None or not isinstance(targets, list) or not targets:
        return None
    for relative in targets:
        if not isinstance(relative, str) or not relative:
            continue
        found = _last_commit(root, relative)
        if found is None:
            continue
        sha, committed = found
        if written > committed:
            return (f"{relative}@{sha}", written, committed)
    return None


# --- the four questions -------------------------------------------------------------------------


def _open_rows(
    predictions: list[dict], judged: dict[str, dict], today: datetime.date
) -> list[dict]:
    rows = []
    for row in predictions:
        expiry = _parse_day(row.get("expires"))
        unresolved = row.get("id") not in judged
        rows.append({"row": row, "expiry": expiry, "open": unresolved})
    rows.sort(key=lambda item: (item["expiry"] or datetime.date.max, str(item["row"].get("id"))))
    return [item for item in rows if item["open"]]


def _for_lane(predictions: list[dict], lane: str) -> list[dict]:
    """The rows one lane owns. Matching is exact: `claims` is not `claims-gate`, which would
    otherwise inherit a neighbour's held claim and report it as its own."""
    return [row for row in predictions if str(row.get("lane", "")) == lane]


def _lane_line(rows: list[dict], judged: dict[str, dict], today: datetime.date) -> str:
    """One pastable line: how many of this lane's rows exist, held, or are still open.

    `open` is what `--score` cannot resolve either (no outcome and not yet expired), so the tally
    and the score never disagree. An expired-unjudged row counts as failed -- silence is not a pass.
    """
    resolved = _resolved(rows, judged, today)
    held = sum(1 for item in resolved if item["held"])
    failed = len(resolved) - held
    still_open = len(rows) - len(resolved)
    plural = "row" if len(rows) == 1 else "rows"
    tail = (
        f"{held} held, {failed} failed, {still_open} open"
        if failed
        else f"{held} held, {still_open} open"
    )
    return f"lane/{rows[0].get('lane')}: {len(rows)} {plural}, {tail}"


def cmd_list(predictions, judged, today) -> int:
    """The register as a page: how many predictions resolved, then the ones that did not.

    The first line is the denominator the list was always missing. `5 open` read as `5 claims`
    because nothing on the page said 8 exist; and a register with no row at all printed
    *every prediction has an outcome* over zero predictions, which is the defect ADR 0195 names.
    """
    resolved = len(_resolved(predictions, judged, today))
    print(f"claims: resolved {denominator(resolved, len(predictions))}")
    if not predictions:
        sys.stderr.write(
            "claims: exit 2 — the register holds no prediction, so nothing was measured\n"
        )
        return EXIT_USAGE
    rows = _open_rows(predictions, judged, today)
    if not rows:
        print("claims: 0 open — every prediction has an outcome")
        return EXIT_OK
    print(f"open claims ({len(rows)}), soonest expiry first")
    print(f"  {'expires':<10} {'conf':>5}  {'state':<8} {'lane':<16} id")
    for item in rows:
        row = item["row"]
        expiry = item["expiry"]
        state = "EXPIRED" if expiry is not None and expiry < today else "open"
        conf = _confidence(row)
        shown = "  —" if conf is None else f"{conf:.2f}"
        lane = str(row.get("lane", "—"))
        print(f"  {expiry or '—'!s:<10} {shown:>5}  {state:<8} {lane:<16} {row.get('id')}")
    return EXIT_OK


def cmd_expired(predictions, judged, today) -> int:
    rows = [
        item
        for item in _open_rows(predictions, judged, today)
        if item["expiry"] and item["expiry"] < today
    ]
    if not rows:
        print("claims: 0 expired — every open claim is still inside its expiry")
        sys.stderr.write("claims: exit 0 — nothing overdue\n")
        return EXIT_OK
    print(
        f"EXPIRED claims ({len(rows)}) — an expired claim is an unmeasured prediction,"
        f" so this is red"
    )
    for item in rows:
        row = item["row"]
        print(
            f"  {item['expiry']}  {row.get('lane', '—')!s:<16} {row.get('id')}"
            f"  — {row.get('falsifier', '')}"
        )
    print(
        "  record held/failed with: make claims ARGS='--judge <id>=held --evidence <pointer>'",
        file=sys.stderr,
    )
    sys.stderr.write(f"claims: exit 1 — {len(rows)} claim(s) expired without an outcome\n")
    return EXIT_RED


def cmd_judge(predictions, path: Path, spec: str, evidence: str) -> int:
    ident, _, verdict = spec.partition("=")
    ident, verdict = ident.strip(), verdict.strip().lower()
    if verdict not in VERDICTS:
        sys.stderr.write("claims: exit 2 — --judge takes ID=held or ID=failed\n")
        return EXIT_USAGE
    known = {row.get("id") for row in predictions}
    if ident not in known:
        sys.stderr.write(f"claims: exit 2 — no prediction with id {ident!r}\n")
        return EXIT_USAGE
    if not evidence.strip():
        sys.stderr.write("claims: exit 2 — an outcome needs the evidence pointer that decided it\n")
        return EXIT_USAGE
    row = {
        "outcome_of": ident,
        "verdict": verdict,
        "evidence": evidence.strip(),
        "judged": _utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "judge": os.environ.get("LANE", "lane"),
    }
    _append(path, row)
    print(f"claims: appended outcome {verdict} for {ident} (the prediction row is unchanged)")
    print(f"  evidence {row['evidence']}")
    return EXIT_OK


def _resolved(predictions: list[dict], judged: dict[str, dict], today: datetime.date) -> list[dict]:
    """Every claim the score may count: judged ones, plus expired-unjudged ones read as failed."""
    out = []
    for row in predictions:
        ident = row.get("id")
        # `judged` is keyed by the id string, so a row with no id can never have an outcome; the
        # conditional says that in the type as well (pyrefly: `dict.get` takes a `str` key).
        verdict_row = judged.get(ident) if isinstance(ident, str) else None
        conf = _confidence(row)
        if verdict_row is not None:
            verdict = str(verdict_row.get("verdict", "")).strip().lower()
            if verdict not in VERDICTS:
                continue
            out.append({"row": row, "conf": conf, "held": verdict == "held", "how": "judged"})
            continue
        expiry = _parse_day(row.get("expires"))
        if expiry is not None and expiry < today and conf is not None:
            out.append({"row": row, "conf": conf, "held": False, "how": "expired"})
    return out


def _brier(items: list[dict]) -> tuple[int, float, float]:
    scored = [item for item in items if item["conf"] is not None]
    if not scored:
        return 0, 0.0, 0.0
    total = sum((item["conf"] - (1.0 if item["held"] else 0.0)) ** 2 for item in scored)
    hits = sum(1 for item in scored if item["held"])
    return len(scored), hits / len(scored), total / len(scored)


def _calibration(items: list[dict]) -> str:
    n, hit, _ = _brier(items)
    if n == 0:
        return (
            "calibration: nothing resolved yet — 0 of the register has an outcome, so no lane's "
            "confidence means anything in a brief until a row is judged."
        )
    mean_conf = sum(item["conf"] for item in items if item["conf"] is not None) / n
    gap = (mean_conf - hit) * 100.0
    if abs(gap) <= 10.0:
        return (
            f"calibration: lanes that predict at {mean_conf:.2f} are right {hit * 100:.0f} % "
            f"of the time over {n} resolved claim(s) — within 10 points, so their confidences are "
            f"usable as estimates."
        )
    direction = "over-confident" if gap > 0 else "under-confident"
    return (
        f"calibration: lanes that predict at {mean_conf:.2f} are right {hit * 100:.0f} % of the "
        f"time over {n} resolved claim(s) — {abs(gap):.0f} points {direction}, so a lane at "
        f"{mean_conf:.1f} confidence with a {hit * 100:.0f} % record is miscalibrated and its "
        f"estimates should not be trusted in a brief."
    )


def cmd_score(predictions, judged, today, lane: str | None = None) -> int:
    if lane is not None:
        print(_lane_line(predictions, judged, today))
    resolved = _resolved(predictions, judged, today)
    expired = [item for item in resolved if item["how"] == "expired"]
    backfilled = [item for item in resolved if item["row"].get("backfilled") is True]
    honest = [item for item in resolved if item["row"].get("backfilled") is not True]
    print(
        f"claim score — {len(predictions)} prediction(s): {len(judged)} judged, "
        f"{len(expired)} expired-unjudged (scored failed), "
        f"{len(predictions) - len(resolved)} still open"
    )
    lanes: dict[str, list[dict]] = {}
    for item in resolved:
        lanes.setdefault(str(item["row"].get("lane", "—")), []).append(item)
    print(f"  {'lane':<18} {'n':>3} {'hit':>6} {'brier':>7}")
    if not resolved:
        print("  (nothing resolved)")
    for name, items in sorted(lanes.items(), key=lambda pair: (-_brier(pair[1])[2], pair[0]))[
        :MAX_GROUPS
    ]:
        n, hit, brier = _brier(items)
        print(f"  {name:<18} {n:>3} {hit * 100:>5.0f}% {brier:>7.4f}")
    n, hit, brier = _brier(resolved)
    print(
        f"  {'OVERALL':<18} {n:>3} {hit * 100:>5.0f}% {brier:>7.4f}  "
        f"(Brier: 0 = perfect, 0.25 = a coin)"
    )
    n_h, hit_h, brier_h = _brier(honest)
    if backfilled:
        n_b, hit_b, brier_b = _brier(backfilled)
        print(
            f"  {'backfilled':<18} {n_b:>3} {hit_b * 100:>5.0f}% {brier_b:>7.4f}  "
            f"QUARANTINED — predicted after the fact, not evidence of calibration"
        )
    print(f"  {'forward-only':<18} {n_h:>3} {hit_h * 100:>5.0f}% {brier_h:>7.4f}")
    if not honest and backfilled:
        print(
            f"calibration: no forward claim has resolved, and the {len(backfilled)} resolved "
            f"claim(s) were backfilled — so the register has no calibration evidence at all. "
            f"A quarantined number is not a quote."
        )
    else:
        print(_calibration(honest))
    if expired:
        print(
            f"  note: {len(expired)} claim(s) expired with no outcome and were scored failed — "
            f"silence is not a pass"
        )
    return EXIT_OK


def _defects(predictions: list[dict], root: Path | None) -> list[tuple[str, str]]:
    """Every defect a reader would have to find by hand, as (id, code) with a fixed vocabulary."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for row in predictions:
        ident = str(row.get("id", "—"))
        if ident in seen:
            found.append((ident, "duplicate-id"))
        seen.add(ident)
        confidence = _confidence(row)
        if confidence is None:
            found.append((ident, "no-confidence (a prediction without a number cannot be scored)"))
        falsifier = row.get("falsifier")
        if not isinstance(falsifier, str) or not falsifier.strip():
            found.append((ident, "no-falsifier (nothing could refute it)"))
        if _parse_day(row.get("expires")) is None:
            found.append((ident, "no-expiry (an open claim with no date never has to be measured)"))
        written = _parse_instant(row.get("written"))
        if written is None:
            found.append(
                (ident, "no-written (cannot tell whether this was written before the work)")
            )
        elif written > _utc_now():
            found.append((ident, "written-in-future"))
        elif row.get("backfilled") is not True and root is not None:
            retro = _retro_fit(row, root)
            if retro is not None:
                target, when, committed = retro
                found.append(
                    (
                        ident,
                        f"retro-fit — written {when:%Y-%m-%dT%H:%MZ} is later than {target} "
                        f"committed {committed:%Y-%m-%dT%H:%MZ}; a claim written after the merge "
                        f"is a story (declare backfilled:true to quarantine it instead)",
                    )
                )
    return found


def cmd_check(
    predictions,
    judgements,
    broken,
    root: Path | None,
    lane: str | None = None,
    today: datetime.date | None = None,
) -> int:
    if lane is not None:
        print(_lane_line(predictions, _verdicts(judgements), today or _utc_now().date()))
    defects = _defects(predictions, root)
    guardable = [
        row
        for row in predictions
        if isinstance(row.get("implements"), list)
        and row["implements"]
        and row.get("backfilled") is not True
    ]
    forward = (
        [
            row
            for row in guardable
            if all(
                _last_commit(root, str(t)) is None for t in row["implements"] if isinstance(t, str)
            )
        ]
        if root is not None
        else []
    )
    backfilled = [row for row in predictions if row.get("backfilled") is True]
    print(f"claims: check — {len(predictions)} prediction(s), {len(judgements)} outcome row(s)")
    if root is None and guardable:
        print(
            f"  NOT MEASURED: the retro-fit guard is inactive — {len(guardable)} claim(s) "
            f"name a target, "
            f"and the register is not inside a git checkout, so no commit could be compared"
        )
    for line in broken:
        print(f"  ✗ {line}")
    for ident, code in defects:
        print(f"  ✗ {ident}\n      {code}")
    if forward:
        print(
            f"  · {len(forward)} forward claim(s): target absent, so the retro-fit guard is "
            f"inactive "
            f"(not a pass) — {', '.join(str(row.get('id')) for row in forward)}"
        )
    if backfilled:
        print(
            f"  · {len(backfilled)} backfilled claim(s) quarantined in the score — "
            f"{', '.join(str(row.get('id')) for row in backfilled)}"
        )
    if not defects and not broken:
        print(
            "  ✓ every claim carries a confidence, a falsifier and an expiry; none was retro-fitted"
        )
        sys.stderr.write("claims: exit 0 — register sound\n")
        return EXIT_OK
    sys.stderr.write(
        f"claims: exit 1 — {len(defects) + len(broken)} defect(s) in "
        f"{len(predictions)} prediction(s)\n"
    )
    return EXIT_RED


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="claims", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--file", type=Path, default=REGISTER, help=f"the register (default {REGISTER.name})"
    )
    parser.add_argument(
        "--expired", action="store_true", help="the overdue claims; exit 1 when any exists"
    )
    parser.add_argument("--judge", metavar="ID=held|failed", help="append an outcome as a new row")
    parser.add_argument(
        "--evidence", default="", help="the evidence pointer that decided a --judge"
    )
    parser.add_argument(
        "--score", action="store_true", help="hit rate and Brier score per lane and overall"
    )
    parser.add_argument(
        "--check", action="store_true", help="fail on a claim that cannot be falsified"
    )
    parser.add_argument(
        "--lane",
        metavar="NAME",
        help="only this lane's rows, with --check or --score; prints `lane/NAME: N rows, ...`",
    )
    parser.add_argument("--today", help="score as if today were this day (YYYY-MM-DD); for tests")
    args = parser.parse_args(argv)

    path = args.file
    if not path.exists() and not args.judge:
        print(f"claims: resolved {denominator(None, None, reason=f'no register at {path}')}")
        sys.stderr.write(f"claims: exit 2 — no register at {path}\n")
        return EXIT_USAGE
    predictions, judgements, broken = load(path)
    today = _parse_day(args.today) or _utc_now().date()
    judged = _verdicts(judgements)

    if args.lane is not None:
        if not (args.check or args.score):
            sys.stderr.write(
                "claims: exit 2 — --lane narrows a --check or a --score; with neither it would "
                "print nothing, and a filter that prints nothing is green for the wrong reason\n"
            )
            return EXIT_USAGE
        lane_rows = _for_lane(predictions, args.lane)
        if not lane_rows:
            known = sorted({str(row.get("lane", "—")) for row in predictions})
            sys.stderr.write(
                f"claims: exit 2 — no row for lane '{args.lane}'; the register names: "
                f"{', '.join(known) or '(none)'}\n"
            )
            return EXIT_USAGE
        predictions = lane_rows

    if args.judge:
        if not predictions:
            sys.stderr.write(f"claims: exit 2 — no register at {path}\n")
            return EXIT_USAGE
        return cmd_judge(predictions, path, args.judge, args.evidence)
    if args.check:
        return cmd_check(predictions, judgements, broken, _git_root(path.parent), args.lane, today)
    if args.score:
        return cmd_score(predictions, judged, today, args.lane)
    if args.expired:
        return cmd_expired(predictions, judged, today)
    return cmd_list(predictions, judged, today)


if __name__ == "__main__":
    sys.exit(main())
