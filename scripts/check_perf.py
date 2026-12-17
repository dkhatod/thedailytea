"""Gate the reader's waits: the measured eval snapshot against the committed perf baseline pin.

JSON vs JSON (CI-safe, ~0.05 s, no database): `harness/perf/eval.json` (written by `make eval
--record` / the compose bench) is compared to `scripts/perf_baseline.json`:

- `pool_sha` differs from the pin -> **NOT COMPARABLE** (exit 2, never green)
- the snapshot or its bench section is missing/partial, or a gated family is `measured: false`
  -> **NOT MEASURED** (exit 2, never a zero)
- a family `share_pct` above its pinned share -> red naming the family (shares are load-robust,
  gated with no band)
- a journey p50 above `pin x tolerance` -> red naming the measured, the pin and the limit
- a malformed or expired row in `scripts/perf_raise_reasons.json` -> red

`--write` records lower values only; a raise (or a new `pool_sha` re-baseline) needs an unexpired
row `{reason, owner, expiry}` in `scripts/perf_raise_reasons.json`. Exit: 0 green · 1 red · 2 NOT
MEASURED / NOT COMPARABLE.

What it cannot see: the bench itself (it trusts `eval.json`; `make eval` measures it), the lake's
live jobs, or a profiled/derived regression the snapshot does not name — no desk, candidate or
content dimension exists in the snapshot by design.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "scripts" / "perf_baseline.json"
MEASURED = ROOT / "harness" / "perf" / "eval.json"
RAISES = ROOT / "scripts" / "perf_raise_reasons.json"

MIN_N = 5
REQUIRED_MEASURED = (
    "pool_sha",
    "profile",
    "workers",
    "n",
    "journeys",
    "family_share_pct",
    "families",
    "bench",
)
REQUIRED_PIN = ("pool_sha", "profile", "tolerance", "journeys", "family_share_pct")


def _today() -> date:
    return date.today()


def _load(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _known_metrics(pin: dict[str, Any] | None, measured: dict[str, Any] | None) -> set[str]:
    keys: set[str] = {"pool_sha"}
    for doc in (pin, measured):
        if not doc:
            continue
        keys |= set(doc.get("journeys") or {})
        keys |= set(doc.get("bytes") or {})
        keys |= set(doc.get("family_share_pct") or {})
    return keys


def _raise_problems(raises: dict[str, Any], known: set[str], today: date) -> list[str]:
    """Malformed, stale-key or expired rows in the raise door — every one is a red."""
    problems: list[str] = []
    for metric, row in sorted(raises.items()):
        if metric not in known:
            problems.append(f"raise reason names unknown metric {metric!r}")
            continue
        if not isinstance(row, dict):
            problems.append(f"raise reason for {metric} is not a reason row")
            continue
        for field in ("reason", "owner", "expiry"):
            if not str(row.get(field, "")).strip():
                problems.append(f"raise reason for {metric} has no {field}")
        raw_expiry = str(row.get("expiry", "")).strip()
        if not raw_expiry:
            continue
        try:
            expiry = date.fromisoformat(raw_expiry)
        except ValueError:
            problems.append(f"raise reason for {metric} has unreadable expiry {raw_expiry!r}")
            continue
        if today > expiry:
            problems.append(
                f"raise reason for {metric} expired on {raw_expiry} (owner {row.get('owner')})"
            )
    return problems


def _measured_problems(measured: dict[str, Any], pin: dict[str, Any]) -> list[str]:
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
        bytes_pins = pin.get("bytes") or {}
        snapshot_bytes = measured.get("bytes")
        if bytes_pins and not isinstance(snapshot_bytes, dict):
            problems.append("snapshot has no bytes section for the pinned byte rows")
        elif isinstance(snapshot_bytes, dict):
            for key, pin_value in sorted(bytes_pins.items()):
                if isinstance(pin_value, (int, float)) and not isinstance(
                    snapshot_bytes.get(key), (int, float)
                ):
                    problems.append(f"bytes {key} is NOT MEASURED in this snapshot")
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
    return problems


def _compare(measured: dict[str, Any], pin: dict[str, Any]) -> list[str]:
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
    pin_bytes = pin.get("bytes") or {}
    cur_bytes = measured.get("bytes") or {}
    for key in sorted(pin_bytes):
        pinned = pin_bytes[key]
        current = cur_bytes.get(key)
        if not isinstance(pinned, (int, float)) or not isinstance(current, (int, float)):
            continue
        limit = float(pinned) * tolerance
        if float(current) > limit + 1e-9:
            reds.append(
                f"{key}: {float(current):,.0f} B > pin {float(pinned):,.0f} B"
                f" x tolerance {tolerance:.2f} = {limit:,.0f} B"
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
    measured = _load(measured_file)
    if measured is None:
        return _not_measured(
            [f"no measured snapshot at {measured_file} — run `make eval --record`"]
        )
    problems = _measured_problems(measured, pin)
    if problems:
        return _not_measured(problems)
    raises = _load(raises_file)
    if raises is not None and not isinstance(raises, dict):
        print(f"perf: RED — {raises_file} is not an object of reason rows")
        return 1
    reasons = _raise_problems(raises or {}, _known_metrics(pin, measured), _today())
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
    reds = _compare(measured, pin)
    if reds:
        for line in reds:
            print(f"perf: RED — {line}")
        return 1
    print(
        f"perf: green — {len(pin.get('journeys') or {})} journey(s),"
        f" {len(pin.get('bytes') or {})} byte pin(s) and"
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
        pin = {**pin, "journeys": {}, "bytes": {}, "family_share_pct": {}}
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
    new_bytes: dict[str, Any] = dict(pin.get("bytes") or {})
    for key, value in (measured.get("bytes") or {}).items():
        if value is None:
            continue
        old = new_bytes.get(key)
        if isinstance(old, (int, float)) and float(value) > float(old) + 1e-9:
            if key not in raises:
                refused.append(
                    f"bytes {key}: pin {old} -> measured {value} (raise has no reason row)"
                )
            else:
                changed.append(
                    f"bytes {key}: {old} -> {value} (raised, reason: {raises[key]['reason'][:60]})"
                )
        elif old != value:
            changed.append(f"bytes {key}: {old} -> {value}")
        new_bytes[key] = value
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
    if refused:
        for line in refused:
            print(f"perf: --write refused: {line}", file=sys.stderr)
        print(
            "perf: a raise needs {reason, owner, expiry} in scripts/perf_raise_reasons.json;"
            " nothing was written"
        )
        return 1
    doc["journeys"] = new_journeys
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
    snapshot_problems = _measured_problems(measured, pin if pin is not None else template)
    if snapshot_problems:
        return _not_measured(snapshot_problems)
    raises = _load(raises_file)
    if raises is not None and not isinstance(raises, dict):
        print(f"perf: RED — {raises_file} is not an object of reason rows")
        return 1
    reasons = _raise_problems(raises or {}, _known_metrics(pin, measured), _today())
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
