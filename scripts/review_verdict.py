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
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ("lane", "sha", "verdict", "blockers", "followups", "could_not_check")
LANDABLE = ("trustworthy", "trustworthy with the stated gap")
GAPFUL = "trustworthy with the stated gap"
NOT_LANDABLE = "not yet worth reading"
BLOCKER_KEYS = ("claim", "command", "exit")
FOLLOWUP_KEYS = ("finding", "owner", "reversal")
MARKERS = ("class", "one-off")
ROSTER = Path(__file__).resolve().parent / "defect_classes.json"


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


def check(data: dict[str, Any], *, roster: Path = ROSTER) -> str:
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check", metavar="PATH", help="validate a verdict file and print its follow-ups"
    )
    mode.add_argument("--followups", metavar="PATH", help="print only the follow-up rows")
    args = parser.parse_args(argv)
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
