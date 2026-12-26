"""Committed perf snapshot pin: compare the recorded eval snapshot with the committed baseline pin.

This is a snapshot pin, not a live gate and not a timing veto: it does not measure. It compares
`harness/perf/eval.json` (a committed snapshot written by `make eval --record`) as JSON against
`scripts/perf_baseline.json`, with contract keys/targets in `harness/perf/journeys.toml`
(`[contract]`, `[targets]`) and the docs owner in `docs/tooling.md` ("Performance snapshot pin"):

- `pool_sha` differs from the pin -> **NOT COMPARABLE** (exit 2, never green)
- the snapshot or its bench section is missing/partial, a pinned journey/p95/rss_mb field is
  missing or null, or a gated family is `measured: false` -> **NOT MEASURED** (exit 2, never a zero)
- a family `share_pct` above its pinned share -> red naming the family (shares are load-robust,
  gated with no band)
- a journey p50 or p95 above `pin x tolerance` -> red naming the measured, the pin and the limit
- an rss_mb field above `pin x tolerance` or the absolute per-frame target -> red
- a malformed or expired row in `scripts/perf_raise_reasons.json` -> red

`--write` records lower values only; a raise (or a new `pool_sha` re-baseline) needs an unexpired
row `{reason, owner, expiry}` in `scripts/perf_raise_reasons.json`. Exit: 0 committed snapshot
within pin · 1 red · 2 NOT MEASURED / NOT COMPARABLE.

What it cannot see: the live system. It trusts the committed `eval.json` (a fresh `make eval`
re-measures it), cannot see the lake's live jobs, and the snapshot carries no desk, candidate or
content dimension by design. A stale snapshot is honestly labelled a snapshot pin, never a live
measurement.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from datetime import date
from pathlib import Path
from typing import Any

from check_perf_rules import (  # pyrefly: ignore[missing-import] - sibling rules
    byte_compare,
    byte_merge,
    byte_problems,
    known_metrics,
    map_compare,
    map_merge,
    map_problems,
    raise_problems,
)

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "scripts" / "perf_baseline.json"
MEASURED = ROOT / "harness" / "perf" / "eval.json"
RAISES = ROOT / "scripts" / "perf_raise_reasons.json"
REGISTRY = ROOT / "harness" / "perf" / "journeys.toml"

MIN_N = 5
REQUIRED_MEASURED = (
    "pool_sha",
    "profile",
    "workers",
    "n",
    "journeys",
    "p95",
    "rss_mb",
    "family_share_pct",
    "families",
    "bench",
)
REQUIRED_PIN = (
    "pool_sha",
    "profile",
    "tolerance",
    "journeys",
    "p95",
    "rss_mb",
    "family_share_pct",
)


def _contract() -> tuple[list[str], list[str], list[str], float | None]:
    """Registry-owned p95/RSS required keys and targets; missing registry is NOT MEASURED."""
    try:
        registry = tomllib.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return (["perf contract registry is unreadable or missing"], [], [], None)
    contract = registry.get("contract") or {}
    targets = registry.get("targets") or {}
    p95_keys = [str(key) for key in contract.get("p95_keys") or [] if isinstance(key, str)]
    rss_keys = [str(key) for key in contract.get("rss_keys") or [] if isinstance(key, str)]
    target = targets.get("compose_per_frame_rss_mb")
    problems: list[str] = []
    if not p95_keys:
        problems.append("perf contract has no p95_keys")
    if not rss_keys:
        problems.append("perf contract has no rss_keys")
    if not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0:
        problems.append("perf targets have no compose_per_frame_rss_mb")
        target = None
    return problems, p95_keys, rss_keys, target


def _today() -> date:
    return date.today()


def _load(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _measured_problems(
    measured: dict[str, Any],
    pin: dict[str, Any],
    p95_keys: list[str] | None = None,
    rss_keys: list[str] | None = None,
) -> list[str]:
    """Missing or partial snapshot/bench facts: every one is NOT MEASURED, never a zero."""
    missing = [key for key in REQUIRED_MEASURED if key not in measured]
    if missing:
        return [f"snapshot is missing {', '.join(missing)}"]
    problems: list[str] = []
    if not isinstance(measured.get("pool_sha"), str) or not measured["pool_sha"].strip():
        problems.append("snapshot has no pool_sha")
    if not isinstance(measured.get("n"), int) or measured["n"] < MIN_N:
        problems.append(f"bench n={measured.get('n')} < {MIN_N} (partial bench)")
    if not isinstance(measured.get("profile"), str) or not measured["profile"].strip():
        problems.append("snapshot has no profile")
    if not isinstance(measured.get("workers"), int) or measured["workers"] < 1:
        problems.append("snapshot has no workers width")
    bench = measured.get("bench")
    if not isinstance(bench, dict) or not isinstance(bench.get("compose_p50_ms"), (int, float)):
        problems.append("bench section has no compose_p50_ms (partial bench)")
    families = measured.get("families")
    shares = measured.get("family_share_pct")
    journeys = measured.get("journeys")
    if (
        not isinstance(families, dict)
        or not isinstance(shares, dict)
        or not isinstance(journeys, dict)
    ):
        problems.append("snapshot journeys/families/family_share_pct are not objects")
    else:
        for family in sorted(pin.get("family_share_pct") or {}):
            row = families.get(family)
            if not isinstance(row, dict) or row.get("measured") is not True:
                why = row.get("why") if isinstance(row, dict) else "absent from the bench"
                problems.append(f"family {family} is NOT MEASURED: {why}")
            elif not isinstance(shares.get(family), (int, float)):
                problems.append(f"family {family} has no share_pct")
        for key, pin_value in sorted((pin.get("journeys") or {}).items()):
            if isinstance(pin_value, (int, float)) and not isinstance(
                journeys.get(key), (int, float)
            ):
                problems.append(f"journey {key} is NOT MEASURED in this snapshot")
        problems.extend(byte_problems(pin, measured))
    problems.extend(map_problems(measured, "p95", list(p95_keys or []), "snapshot"))
    problems.extend(map_problems(measured, "rss_mb", list(rss_keys or []), "snapshot"))
    return problems


def _pin_problems(pin: dict[str, Any]) -> list[str]:
    problems = [f"pin is missing {key}" for key in REQUIRED_PIN if key not in pin]
    if problems:
        return problems
    if not isinstance(pin.get("tolerance"), (int, float)) or float(pin["tolerance"]) <= 1.0:
        problems.append("pin tolerance must be a number above 1.0")
    if (
        not isinstance(pin.get("journeys"), dict)
        or not isinstance(pin.get("bytes", {}), dict)
        or not isinstance(pin.get("family_share_pct"), dict)
    ):
        problems.append("pin journeys/bytes/family_share_pct are not objects")
    for section in ("p95", "rss_mb"):
        if not isinstance(pin.get(section), dict):
            problems.append(f"pin {section} is not an object")
    return problems


def _compare(
    measured: dict[str, Any],
    pin: dict[str, Any],
    p95_keys: list[str] | None = None,
    rss_keys: list[str] | None = None,
    rss_target: float | None = None,
) -> list[str]:
    reds: list[str] = []
    tolerance = float(pin["tolerance"])
    pin_shares = pin.get("family_share_pct") or {}
    cur_shares = measured.get("family_share_pct") or {}
    for family in sorted(pin_shares):
        pinned = pin_shares[family]
        current = cur_shares.get(family)
        if not isinstance(pinned, (int, float)) or not isinstance(current, (int, float)):
            continue
        if float(current) > float(pinned) + 1e-9:
            reds.append(
                f"family {family}: share {float(current):.1f} % > pin {float(pinned):.1f} %"
            )
    pin_journeys = pin.get("journeys") or {}
    cur_journeys = measured.get("journeys") or {}
    for key in sorted(pin_journeys):
        pinned = pin_journeys[key]
        current = cur_journeys.get(key)
        if not isinstance(pinned, (int, float)) or not isinstance(current, (int, float)):
            continue
        limit = float(pinned) * tolerance
        if float(current) > limit + 1e-9:
            reds.append(
                f"{key}: {float(current):.0f} ms > pin {float(pinned):.0f} ms"
                f" x tolerance {tolerance:.2f} = {limit:.0f} ms"
            )
    reds.extend(byte_compare(pin, measured, tolerance))
    reds.extend(map_compare(pin, measured, "p95", list(p95_keys or []), tolerance, unit="ms"))
    reds.extend(
        map_compare(
            pin,
            measured,
            "rss_mb",
            list(rss_keys or []),
            tolerance,
            unit="MB",
            target=rss_target,
        )
    )
    return reds


def _not_measured(lines: list[str]) -> int:
    for line in lines:
        print(f"perf: NOT MEASURED — {line}")
    return 2


def _not_comparable(lines: list[str]) -> int:
    for line in lines:
        print(f"perf: NOT COMPARABLE — {line}")
    return 2


def check(
    *,
    measured_path: Path | None = None,
    pin_path: Path | None = None,
    raises_path: Path | None = None,
) -> int:
    pin_file = pin_path or PIN
    measured_file = measured_path or MEASURED
    raises_file = raises_path or RAISES
    pin = _load(pin_file)
    if pin is None:
        return _not_measured([f"no pin at {pin_file} — run `make check-perf ARGS=--write` first"])
    problems = _pin_problems(pin)
    if problems:
        return _not_measured(problems)
    contract_problems, p95_keys, rss_keys, rss_target = _contract()
    if contract_problems:
        return _not_measured(contract_problems)
    pin_measure = map_problems(pin, "p95", p95_keys, "pin") + map_problems(
        pin, "rss_mb", rss_keys, "pin"
    )
    if pin_measure:
        return _not_measured(pin_measure)
    measured = _load(measured_file)
    if measured is None:
        return _not_measured(
            [f"no measured snapshot at {measured_file} — run `make eval --record`"]
        )
    problems = _measured_problems(measured, pin, p95_keys, rss_keys)
    if problems:
        return _not_measured(problems)
    raises = _load(raises_file)
    if raises is not None and not isinstance(raises, dict):
        print(f"perf: RED — {raises_file} is not an object of reason rows")
        return 1
    reasons = raise_problems(raises or {}, known_metrics(pin, measured), _today())
    if reasons:
        for line in reasons:
            print(f"perf: RED — {line}")
        return 1
    if measured["pool_sha"] != pin["pool_sha"]:
        return _not_comparable(
            [
                f"pool_sha {measured['pool_sha'][:16]} != pin {str(pin['pool_sha'])[:16]}"
                " — a re-frozen pool is a new baseline, never a green comparison"
            ]
        )
    if measured["profile"] != pin["profile"]:
        return _not_comparable(
            [
                f"profile {measured['profile']!r} != pin {pin['profile']!r}"
                " — the tolerance is calibrated per profile"
            ]
        )
    reds = _compare(measured, pin, p95_keys, rss_keys, rss_target)
    if reds:
        for line in reds:
            print(f"perf: RED — {line}")
        return 1
    print(
        f"perf: snapshot-pin — committed snapshot within pin (not a live measurement;"
        f" run `make eval ARGS=--record` to re-measure):"
        f" {len(pin.get('journeys') or {})} journey(s),"
        f" {len(pin.get('bytes') or {})} byte pin(s),"
        f" {len(pin.get('p95') or {})} p95 pin(s),"
        f" {len(pin.get('rss_mb') or {})} rss pin(s) and"
        f" {len(pin.get('family_share_pct') or {})} family share(s) within pin"
        f" (pool {str(pin['pool_sha'])[:12]}, profile {pin['profile']}, n={measured['n']})"
    )
    return 0


def _write_pin(
    measured: dict[str, Any],
    pin: dict[str, Any] | None,
    raises: dict[str, Any],
    pin_file: Path,
) -> int:
    tolerance = (pin or {}).get("tolerance", measured.get("tolerance"))
    if not isinstance(tolerance, (int, float)) or float(tolerance) <= 1.0:
        tolerance = 1.5
    basis = (pin or {}).get("tolerance_basis", measured.get("tolerance_basis", ""))
    doc: dict[str, Any] = {
        "schema": "tdt.perf.baseline.v1",
        "owner": (pin or {}).get("owner", measured.get("owner", "owner")),
        "why": (pin or {}).get("why", measured.get("why", "")),
        "command": measured.get("command", ""),
        "commit": measured.get("commit", ""),
        "profile": measured.get("profile", ""),
        "workers": measured.get("workers"),
        "n": measured.get("n"),
        "pool_sha": measured.get("pool_sha", ""),
        "tolerance": float(tolerance),
        "tolerance_basis": basis,
        "tools": dict(measured.get("tools") or (pin or {}).get("tools") or {}),
        "machine": dict(measured.get("machine") or (pin or {}).get("machine") or {}),
        "journeys": dict(measured.get("journeys") or {}),
        "p95": dict(measured.get("p95") or {}),
        "rss_mb": dict(measured.get("rss_mb") or {}),
        "bytes": dict(measured.get("bytes") or {}),
        "family_share_pct": dict(measured.get("family_share_pct") or {}),
    }
    if pin is None:
        pin_file.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"perf: pin written (bootstrap) at {pin_file}")
        return 0
    changed: list[str] = []
    refused: list[str] = []
    if measured.get("pool_sha") != pin.get("pool_sha"):
        if "pool_sha" not in raises:
            return _not_comparable(
                [
                    f"pool_sha {str(measured.get('pool_sha'))[:16]} != pin"
                    f" {str(pin.get('pool_sha'))[:16]} — re-baselining needs a row for"
                    " `pool_sha` in scripts/perf_raise_reasons.json"
                ]
            )
        changed.append(
            f"pool_sha {str(pin.get('pool_sha'))[:12]} -> {str(measured.get('pool_sha'))[:12]}"
        )
        pin = {
            **pin,
            "journeys": {},
            "p95": {},
            "rss_mb": {},
            "bytes": {},
            "family_share_pct": {},
        }
    new_journeys: dict[str, Any] = dict(pin.get("journeys") or {})
    for key, value in (measured.get("journeys") or {}).items():
        if value is None:
            continue
        old = new_journeys.get(key)
        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:
            if key not in raises:
                refused.append(f"{key}: pin {old} -> measured {value} (raise has no reason row)")
            else:
                changed.append(
                    f"{key}: {old} -> {value} (raised, reason: {raises[key]['reason'][:60]})"
                )
        elif old != value:
            changed.append(f"{key}: {old} -> {value}")
        new_journeys[key] = value
    new_bytes, byte_changes, byte_refused = byte_merge(pin, measured, raises)
    changed.extend(byte_changes)
    refused.extend(byte_refused)
    new_shares: dict[str, Any] = dict(pin.get("family_share_pct") or {})
    for key, value in (measured.get("family_share_pct") or {}).items():
        if value is None:
            continue
        old = new_shares.get(key)
        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:
            if key not in raises:
                refused.append(
                    f"family {key}: pin share {old} -> measured {value} (raise has no reason row)"
                )
            else:
                changed.append(
                    f"family {key}: {old} -> {value} (raised, reason: {raises[key]['reason'][:60]})"
                )
        elif old != value:
            changed.append(f"family {key}: {old} -> {value}")
        new_shares[key] = value
    new_p95, p95_changes, p95_refused = map_merge(pin, measured, "p95", raises)
    changed.extend(p95_changes)
    refused.extend(p95_refused)
    new_rss, rss_changes, rss_refused = map_merge(pin, measured, "rss_mb", raises)
    changed.extend(rss_changes)
    refused.extend(rss_refused)
    if refused:
        for line in refused:
            print(f"perf: --write refused: {line}", file=sys.stderr)
        print(
            "perf: a raise needs {reason, owner, expiry} in scripts/perf_raise_reasons.json;"
            " nothing was written"
        )
        return 1
    doc["journeys"] = new_journeys
    doc["p95"] = new_p95
    doc["rss_mb"] = new_rss
    doc["bytes"] = new_bytes
    doc["family_share_pct"] = new_shares
    pin_file.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if changed:
        for line in changed:
            print(f"perf: pin updated — {line}")
    else:
        print("perf: pin unchanged — every value matches the measured snapshot")
    return 0


def write(
    *,
    measured_path: Path | None = None,
    pin_path: Path | None = None,
    raises_path: Path | None = None,
) -> int:
    pin_file = pin_path or PIN
    measured_file = measured_path or MEASURED
    raises_file = raises_path or RAISES
    measured = _load(measured_file)
    if measured is None:
        return _not_measured(
            [f"no measured snapshot at {measured_file} — run `make eval --record`"]
        )
    pin = _load(pin_file)
    template = pin or measured
    problems = [key for key in REQUIRED_MEASURED if key not in measured]
    if problems:
        return _not_measured([f"snapshot is missing {', '.join(problems)}"])
    if pin is not None:
        problems = _pin_problems(pin)
        if problems:
            return _not_measured(problems)
    contract_problems, p95_keys, rss_keys, _rss_target = _contract()
    if contract_problems:
        return _not_measured(contract_problems)
    snapshot_problems = _measured_problems(
        measured, pin if pin is not None else template, p95_keys, rss_keys
    )
    if snapshot_problems:
        return _not_measured(snapshot_problems)
    raises = _load(raises_file)
    if raises is not None and not isinstance(raises, dict):
        print(f"perf: RED — {raises_file} is not an object of reason rows")
        return 1
    reasons = raise_problems(raises or {}, known_metrics(pin, measured), _today())
    if reasons:
        for line in reasons:
            print(f"perf: RED — {line}")
        return 1
    return _write_pin(measured, pin, raises or {}, pin_file)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="check_perf.py", description=__doc__.splitlines()[0])
    parser.add_argument(
        "--write",
        action="store_true",
        help="record lower values from harness/perf/eval.json into scripts/perf_baseline.json",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.write:
        return write()
    return check()


if __name__ == "__main__":
    raise SystemExit(main())
