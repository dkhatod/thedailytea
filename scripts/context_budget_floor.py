"""The recorded floor of accepted context-budget violations: one owner for the ratchet.

`scripts/context_budget.py` measures the budgets and hands each over-budget fact here as a row
(`id`, `number`, `measure`, `identity`, `line`). The baseline is data in
`evidence/context-budget-baseline.json`; `--check` is green while today's rows are a subset of
the recorded floor and no pinned number grows, and `--write-baseline` lowers only (it refuses to
add a row or raise a recorded number).

An absent baseline is an empty floor: every violation is new, and a clean tree is still green.
A baseline that cannot be read is a refusal (the caller exits 2), never a silent pass.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_BASELINE = "evidence/context-budget-baseline.json"
#: One owner for the accepted floor; a fresh --write-baseline seeds these until edited in the file.
FLOOR_DEFAULTS = {
    "reason": "accepted floor recorded from this tree — see docs/decisions.md",
    "owner": "docs/harness (context-budget gate)",
    "reversal": "trim the page or task route below its budget and run --write-baseline to lower it",
}
BASELINE_NOTE = (
    "Recorded floor of accepted context-budget violations: --check is green while today's "
    "violations are a subset of these rows and no number grows; --write-baseline lowers only."
)


class BaselineError(Exception):
    """A baseline file exists but cannot be read as a recorded floor."""


def load_baseline(path: Path) -> dict[str, dict[str, Any]]:
    """The recorded floor's rows; an absent file is an empty floor (every violation is new)."""
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        rows = document["violations"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BaselineError(f"unreadable baseline {path}: {exc}") from exc
    if not isinstance(rows, dict):
        raise BaselineError(f"baseline {path} has no violations map")
    floor: dict[str, dict[str, Any]] = {}
    for key, entry in rows.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("number"), int):
            raise BaselineError(f"baseline {path} entry {key!r} has no integer number")
        floor[str(key)] = {**entry, "number": int(entry["number"])}
    return floor


def compare_floor(
    rows: list[dict[str, Any]], floor: dict[str, dict[str, Any]]
) -> tuple[list[str], dict[str, Any]]:
    """Compare today's violation rows with the recorded floor; subset or lower is green."""
    current = {row["id"]: row for row in rows}
    findings: list[str] = []
    new = sorted(set(current) - set(floor))
    for key in new:
        findings.append(f"new violation not in the recorded floor: {current[key]['line']}")
    grew = sorted(
        key for key in set(current) & set(floor) if current[key]["number"] > floor[key]["number"]
    )
    for key in grew:
        findings.append(
            f"recorded floor entry grew: {key} {floor[key]['number']} -> "
            f"{current[key]['number']} — {current[key]['line']} (a floor may only lower)"
        )
    accepted = sorted(
        key for key in set(current) & set(floor) if current[key]["number"] <= floor[key]["number"]
    )
    info = {
        "pinned": len(floor),
        "current": len(current),
        "accepted": accepted,
        "new": new,
        "grew": grew,
        "settled": sorted(set(floor) - set(current)),
    }
    return findings, info


def _baseline_document(entries: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": 1,
        "gate": "scripts/context_budget.py",
        "note": BASELINE_NOTE,
        "pinned": len(entries),
        "violations": {key: entries[key] for key in sorted(entries)},
    }


def write_baseline(target: Path, rows: list[dict[str, Any]]) -> int:
    """Record today's violation rows; refuse to add a row or raise a recorded number."""
    current = {row["id"]: row for row in rows}
    prior = load_baseline(target)
    if target.is_file():
        added = sorted(set(current) - set(prior))
        grown = sorted(
            key
            for key in set(current) & set(prior)
            if current[key]["number"] > prior[key]["number"]
        )
        if added or grown:
            for key in added:
                print(
                    f"context-budget baseline: refuses to add {key} "
                    f"({current[key]['number']} {current[key]['measure']}) — fix the violation "
                    "or record it only with review"
                )
            for key in grown:
                print(
                    f"context-budget baseline: refuses to raise {key} "
                    f"({prior[key]['number']} -> {current[key]['number']}) — a recorded floor "
                    "may only lower"
                )
            return 1
    entries: dict[str, dict[str, Any]] = {}
    for key in sorted(current):
        row = current[key]
        old = prior.get(key, {})
        entries[key] = {
            "identity": old.get("identity", row["identity"]),
            "measure": old.get("measure", row["measure"]),
            "number": row["number"],
            "reason": old.get("reason", FLOOR_DEFAULTS["reason"]),
            "owner": old.get("owner", FLOOR_DEFAULTS["owner"]),
            "reversal": old.get("reversal", FLOOR_DEFAULTS["reversal"]),
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(_baseline_document(entries), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"context-budget baseline: pinned {len(entries)} violation(s) -> {target.name}")
    return 0
