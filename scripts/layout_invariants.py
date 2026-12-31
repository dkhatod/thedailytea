#!/usr/bin/env python3
"""Canonical deterministic layout-invariant harness.

Three tiers, one judge (`app.curated.critic.invariants::check_invariants`):

* `--fixtures` (default): the synthetic clean corpus must pass every invariant and
  each known-defect witness must still fire its expected code; frame parity runs over
  both declared frames. No database, network, compose or clock.
* `--offline`: compose every fixture edition in `backend/tests/curated_fixture` for
  every declared frame through the engine, offline, and judge the fresh plans. A
  blocker makes the exit nonzero, so an unfixed owner shows as red rather than hidden.
* `--bundle PATH`: read a stored station bundle (<day>.json with editorial, items and
  per-frame plans), judge the stored plans without a DB, and report any
  declared frame absent as `frames.parity`.

Machine JSON carries `commit`, mode, per-frame verdict/findings (code, page, frame,
value, threshold, params) and summary counts; stdout is the human summary. Exit 0 only
when every measured frame passes and every calibration expectation held; 1 on blockers
or calibration drift; 2 on unreadable/unmeasured input.

Usage:
  uv run python scripts/layout_invariants.py --fixtures --json-out out.json
  uv run python scripts/layout_invariants.py --offline [--day suffix]
  uv run python scripts/layout_invariants.py --bundle <day>.json --json-out out.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from app.curated.contracts.editorial import EditorialPlan  # noqa: E402
from app.curated.contracts.facts import ItemFacts  # noqa: E402
from app.curated.contracts.page_plan import PagePlan  # noqa: E402
from app.curated.critic.invariants import (  # noqa: E402
    INVARIANT_CODES,
    InvariantOutcome,
    check_invariants,
    frame_parity,
)
from app.curated.styles import load_style  # noqa: E402
from tests.curated_layout_invariants_fixtures import (  # noqa: E402
    Scenario,
    clean_scenarios,
    witness_scenarios,
)

TOOL = "layout_invariants"
SCHEMA = 1


def _commit(explicit: str | None) -> str:
    if explicit:
        return explicit
    from harness.core import proc

    done = proc.run(["git", "rev-parse", "HEAD"], cwd=ROOT, timeout=10)
    return done.stdout.strip() if done.code == 0 else "unknown"


def _outcome_dict(edition: str, outcome: InvariantOutcome) -> dict[str, Any]:
    data = outcome.to_dict()
    data["edition"] = edition
    return data


def _summary(frame_dicts: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    pages = 0
    for frame in frame_dicts:
        pages += int(frame.get("pages") or 0)
        for finding in frame.get("findings") or []:
            counts[str(finding.get("code"))] += 1
    return {
        "frames": len(frame_dicts),
        "pages": pages,
        "blockers": sum(counts.values()),
        "by_code": dict(sorted(counts.items())),
    }


def _payload(
    mode: str,
    commit: str,
    frames: Sequence[Mapping[str, Any]],
    *,
    editions: Sequence[Mapping[str, Any]] = (),
    scenarios: Sequence[Mapping[str, Any]] = (),
    exit_code: int,
    error: str = "",
) -> dict[str, Any]:
    summary = _summary(frames)
    if scenarios:
        summary["scenarios"] = len(scenarios)
        summary["scenarios_ok"] = sum(1 for one in scenarios if one.get("ok"))
    verdict = (
        "pass"
        if exit_code == 0
        and not summary["blockers"]
        and all(one.get("ok", True) for one in scenarios)
        else "blocked"
    )
    if exit_code == 2:
        verdict = "unmeasured"
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "mode": mode,
        "commit": commit,
        "frames": list(frames),
        "editions": list(editions),
        "scenarios": list(scenarios),
        "summary": summary,
        "verdict": verdict,
        "exit_code": exit_code,
        "error": error,
    }


def _run_scenario(scenario: Scenario) -> tuple[InvariantOutcome, dict[str, Any]]:
    world = scenario.world
    outcome = check_invariants(world.plan, world.editorial, world.facts, world.style)
    codes = sorted({one.code for one in outcome.findings})
    ok = scenario.expected in codes if scenario.expected else not outcome.findings
    record = {
        "name": scenario.name,
        "expected": scenario.expected or "clean",
        "observed": codes,
        "findings": [one.to_dict() for one in outcome.findings],
        "verdict": outcome.verdict,
        "ok": ok,
        "frame": world.plan.frame_id,
    }
    return outcome, record


def run_fixtures(commit: str) -> dict[str, Any]:
    scenarios: list[dict[str, Any]] = []
    frames: list[dict[str, Any]] = []
    for scenario in clean_scenarios():
        outcome, record = _run_scenario(scenario)
        scenarios.append(record)
        frames.append(_outcome_dict("fixture:" + scenario.name, outcome))
    for scenario in witness_scenarios():
        _outcome, record = _run_scenario(scenario)
        scenarios.append(record)
    style = load_style("magazine")
    measured = [frame.frame_id for frame in style.frames]
    parity_missing = frame_parity(style, measured)
    parity_fires = frame_parity(style, measured[:1])
    scenarios.append(
        {
            "name": "calibration-frames-parity",
            "expected": "missing frame fires",
            "observed": sorted({one.code for one in parity_fires}),
            "findings": [one.to_dict() for one in parity_missing],
            "verdict": "pass" if not parity_missing else "blocked",
            "ok": not parity_missing and bool(parity_fires),
            "frame": "all",
        }
    )
    code = 0 if all(one["ok"] for one in scenarios) else 1
    return _payload(
        "fixtures",
        commit,
        frames,
        scenarios=scenarios,
        exit_code=code,
    )


def _edition_frames(
    edition: str,
    plans: Mapping[str, PagePlan],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Any,
    commit: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    frame_dicts: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for frame_id in sorted(plans):
        outcome = check_invariants(plans[frame_id], editorial, facts, style)
        data = _outcome_dict(edition, outcome)
        frame_dicts.append(data)
        findings.extend(data["findings"])
    for missing in frame_parity(style, list(plans)):
        data = missing.to_dict()
        data["edition"] = edition
        findings.append(data)
        frame_dicts.append(
            {
                "frame": missing.frame,
                "pages": 0,
                "measured": [code for code in INVARIANT_CODES if code != "frames.parity"],
                "unmeasured": {"frames.parity": "frame absent from this run"},
                "findings": [data],
                "verdict": "blocked",
                "edition": edition,
            }
        )
    entry = {
        "edition": edition,
        "frames": [one["frame"] for one in frame_dicts],
        "findings": findings,
        "verdict": "blocked" if findings else "pass",
    }
    return frame_dicts, [entry]


def run_offline(commit: str, day: str) -> tuple[dict[str, Any], int]:
    from app.curated.errors import Refusal
    from app.curated.flow import FlowError, compose, cuts_for
    from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
    from app.curated.probes.review import _placed, _station_goodbye

    style = load_style("magazine")
    pool = fixture_facts()
    frames: list[dict[str, Any]] = []
    editions: list[dict[str, Any]] = []
    error = ""
    for plan in fixture_editions():
        if day and day not in plan.edition_id:
            continue
        facts = {item_id: pool[item_id] for item_id in _placed(plan) if item_id in pool}
        cuts = cuts_for(style)
        goodbye = _station_goodbye(plan)
        plans: dict[str, PagePlan] = {}
        for frame in style.frames:
            try:
                plans[frame.frame_id] = compose(
                    style=style,
                    plan=plan,
                    facts=facts,
                    cuts=cuts,
                    frame_id=frame.frame_id,
                    goodbye=goodbye,
                )
            except (Refusal, FlowError) as refusal:
                error = f"{plan.edition_id}/{frame.frame_id}: refused: {refusal}"
                break
        if error:
            break
        frame_dicts, edition_entries = _edition_frames(
            plan.edition_id, plans, plan, facts, style, commit
        )
        frames.extend(frame_dicts)
        editions.extend(edition_entries)
    if error:
        return _payload("offline", commit, frames, editions=editions, exit_code=2, error=error), 2
    if not editions:
        return (
            _payload(
                "offline",
                commit,
                frames,
                editions=editions,
                exit_code=2,
                error=f"no fixture edition matches --day {day!r}",
            ),
            2,
        )
    code = 1 if _summary(frames)["blockers"] else 0
    return _payload("offline", commit, frames, editions=editions, exit_code=code), code


def _bundle_inputs(
    path: Path,
) -> tuple[str, dict[str, PagePlan], EditorialPlan, dict[str, ItemFacts], Any]:
    document = json.loads(path.read_text())
    if not isinstance(document, dict):
        raise ValueError(f"{path} is not a station bundle object")
    frames = document.get("frames")
    editorial_doc = document.get("editorial")
    if not isinstance(frames, list) or not frames or not isinstance(editorial_doc, dict):
        raise ValueError(
            f"{path} lacks frames or editorial; a bare plan cannot measure editorial truth"
        )
    editorial = EditorialPlan.model_validate(editorial_doc)
    plans: dict[str, PagePlan] = {}
    style_name = "magazine"
    for entry in frames:
        if not isinstance(entry, dict) or not isinstance(entry.get("plan"), dict):
            continue
        plan = PagePlan.model_validate(entry["plan"])
        frame_id = plan.frame_id
        plans[frame_id] = plan
        style_name = plan.provenance.style_name
    if not plans:
        raise ValueError(f"{path} holds no frame plan")
    items = document.get("items") if isinstance(document.get("items"), dict) else {}
    facts = {
        str(item_id): ItemFacts.model_construct(
            item_id=str(item_id),
            title=(record.get("title") if isinstance(record, dict) else ""),
        )
        for item_id, record in items.items()
    }
    edition = str(document.get("edition_id") or path.stem)
    return edition, plans, editorial, facts, load_style(style_name)


def run_bundle(paths: Sequence[Path], commit: str) -> tuple[dict[str, Any], int]:
    frames: list[dict[str, Any]] = []
    editions: list[dict[str, Any]] = []
    for path in paths:
        try:
            edition, plans, editorial, facts, style = _bundle_inputs(path)
        except Exception as error:
            return (
                _payload(
                    "bundle",
                    commit,
                    frames,
                    editions=editions,
                    exit_code=2,
                    error=f"{path}: {error}",
                ),
                2,
            )
        frame_dicts, entries = _edition_frames(edition, plans, editorial, facts, style, commit)
        frames.extend(frame_dicts)
        editions.extend(entries)
    code = 1 if _summary(frames)["blockers"] else 0
    return _payload("bundle", commit, frames, editions=editions, exit_code=code), code


def _print_summary(payload: Mapping[str, Any]) -> None:
    summary = payload["summary"]
    print(
        f"layout-invariants: {str(payload['verdict']).upper()} (exit {payload['exit_code']}) "
        f"mode={payload['mode']} commit={payload['commit']} "
        f"frames={summary['frames']} pages={summary['pages']} blockers={summary['blockers']}"
    )
    if payload.get("error"):
        print(f"  error: {payload['error']}")
    for code, count in summary.get("by_code", {}).items():
        print(f"  {code}: {count}")
    for scenario in payload.get("scenarios", []):
        mark = "OK" if scenario["ok"] else "FAIL"
        print(
            f"  [{mark}] {scenario['name']} frame={scenario['frame']} "
            f"expected={scenario['expected']} observed={','.join(scenario['observed']) or 'clean'}"
        )
        if not scenario["ok"]:
            for finding in scenario.get("findings") or []:
                print(
                    f"      {finding['code']} p{finding['page']} "
                    f"check={finding.get('params', {}).get('check')} "
                    f"value={finding.get('value')} threshold={finding.get('threshold')}"
                )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Canonical deterministic layout-invariant harness."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--fixtures", action="store_true", help="run the synthetic clean/witness corpus (default)"
    )
    mode.add_argument(
        "--offline", action="store_true", help="compose fixture editions offline and judge them"
    )
    mode.add_argument(
        "--bundle", action="append", type=Path, default=[], help="judge a stored station bundle"
    )
    parser.add_argument(
        "--day", default="", help="with --offline, keep editions whose id contains this"
    )
    parser.add_argument(
        "--json-out", type=Path, default=None, help="write the machine JSON report here"
    )
    parser.add_argument(
        "--commit", default=None, help="commit sha recorded in the report (default: git HEAD)"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    commit = _commit(args.commit)
    if args.offline:
        payload, code = run_offline(commit, args.day)
    elif args.bundle:
        payload, code = run_bundle(args.bundle, commit)
    else:
        payload = run_fixtures(commit)
        code = int(payload["exit_code"])
    if args.json_out is not None:
        try:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        except OSError as error:
            print(f"layout-invariants: cannot write {args.json_out}: {error}", file=sys.stderr)
            payload["exit_code"] = 2
            payload["verdict"] = "unmeasured"
            payload["error"] = f"cannot write {args.json_out}: {error}"
            code = 2
    _print_summary(payload)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
