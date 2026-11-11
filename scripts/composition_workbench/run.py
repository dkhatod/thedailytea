#!/usr/bin/env python
"""Run a composition experiment set and write a local gallery.

    # the committed synthetic corpus, every registered experiment
    PYTHONPATH=backend uv run python scripts/composition_workbench/run.py

    # one experiment, a named scenario, an explicit output directory
    uv run python scripts/composition_workbench/run.py \
        --scenario harbour-issue --experiment dispatch --out /tmp/workbench

    # an owner-authorized private snapshot (converted, never published)
    uv run python scripts/composition_workbench/run.py \
        --private-snapshot harness-local/experiments/embeddinggemma/real-results.private.json

Output is written as `index.private.html` plus `run.private.json` in an ignored
directory. Nothing here writes an edition, a database row, or a served route.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from composition_workbench.emit import (  # noqa: E402
    page_rows,
    write_run,
)
from composition_workbench.experiments import (  # noqa: E402
    EXPERIMENTS,
    FAMILIES,
    RENDERED_LAYOUTS,
)
from composition_workbench.model import (  # noqa: E402
    Scenario,
    load_scenario,
    scenario_from_private_snapshot,
)
from composition_workbench.render import results_json, write_gallery  # noqa: E402
from composition_workbench.results import ExperimentResult, check  # noqa: E402
from composition_workbench.visual_study import render_visual_study  # noqa: E402

DEFAULT_OUT = HERE / ".out"
SCENARIOS = HERE / "scenarios"


@dataclass(frozen=True, slots=True)
class Run:
    scenario: Scenario
    results: dict[str, ExperimentResult]
    problems: dict[str, list[str]]


def _load(args: argparse.Namespace) -> Scenario:
    if args.private_snapshot:
        return scenario_from_private_snapshot(Path(args.private_snapshot))
    candidate = Path(args.scenario)
    if candidate.exists():
        return load_scenario(candidate)
    named = SCENARIOS / f"{args.scenario}.json"
    if named.exists():
        return load_scenario(named)
    raise SystemExit(
        f"unknown scenario {args.scenario!r}; available: "
        + ", ".join(sorted(path.stem for path in SCENARIOS.glob("*.json")))
    )


def _experiments(names: list[str]) -> dict[str, object]:
    if not names or names == ["all"]:
        return dict(EXPERIMENTS)
    chosen: dict[str, object] = {}
    for name in names:
        if name not in EXPERIMENTS:
            raise SystemExit(
                f"unknown experiment {name!r}; available: " + ", ".join(sorted(EXPERIMENTS))
            )
        chosen[name] = EXPERIMENTS[name]
    return chosen


def run(scenario: Scenario, experiment_names: list[str]) -> Run:
    results: dict[str, ExperimentResult] = {}
    problems: dict[str, list[str]] = {}
    for name, module in _experiments(experiment_names).items():
        result = module.compose(scenario)  # type: ignore[attr-defined]
        unknown = {
            segment.layout
            for page in result.pages
            for segment in page.segments
            if segment.layout not in RENDERED_LAYOUTS
        }
        found = check(result, scenario)
        found.extend(f"layout {layout!r} has no renderer" for layout in sorted(unknown))
        results[name] = result
        problems[name] = found
    return Run(scenario=scenario, results=results, problems=problems)


def _fill_summary(index: Path) -> str:
    """How full each experiment's pages are. A page mostly of air is a finding."""
    entry = json.loads(index.read_text())["experiments"]
    lines = []
    for experiment in entry:
        fill = experiment["fill"]
        state = "full" if not fill["short"] else f"{len(fill['short'])} short"
        over = fill.get("over") or []
        excess = (
            ", OVER by " + ", ".join(f"{o['page']} +{o['excess']}" for o in over)
            if over
            else ""
        )
        lines.append(
            f"  {experiment['name']}: {fill['pages']} pages, {state}, "
            f"{fill['blank_rows']} blank rows ({fill['wasted_outside_last']} not on the last page)"
            f"{excess}"
        )
    return "page fill:\n" + "\n".join(lines)


def _summary(run_result: Run) -> str:
    scenario = run_result.scenario
    lines = [
        f"scenario: {scenario.name} ({scenario.origin})",
        f"  {len(scenario.all_item_ids())} stories, {scenario.source_count} sources, "
        f"{len(scenario.sections)} sections",
    ]
    for name, result in run_result.results.items():
        found = run_result.problems[name]
        if not result.pages:
            status = "refused, no edition produced"
        elif not found:
            status = "composed, no structural problems"
        else:
            status = f"composed with {len(found)} problem(s)"
        pages = f"{len(result.pages)} pages" if result.pages else "refused"
        lines.append(
            f"  {name}: {pages}, "
            f"{sum(len(page.segments) for page in result.pages)} placements, {status}"
        )
        for warning in result.warnings:
            lines.append(f"    ! {warning}")
        for problem in found:
            lines.append(f"    - {problem}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--scenario", default="harbour-issue", help="scenario name or JSON path")
    parser.add_argument(
        "--experiment",
        action="append",
        default=[],
        help="experiment name, repeatable; default is every registered experiment",
    )
    parser.add_argument(
        "--private-snapshot", default=None, help="authorized local item snapshot path"
    )
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output directory (ignored by git)")
    parser.add_argument(
        "--html-fallback",
        action="store_true",
        help="also write the standalone HTML gallery (diagnostic; the reader is the real view)",
    )
    parser.add_argument(
        "--visual-study",
        action="store_true",
        help="write an experimental reflowed voice comparison (not production fidelity)",
    )
    parser.add_argument(
        "--artist-studies",
        action="store_true",
        help="write three unpaginated editorial compositions (not production fidelity)",
    )
    parser.add_argument(
        "--plan-comparison",
        action="store_true",
        help="write the experimental plan comparison for the named scenario",
    )
    parser.add_argument("--list", action="store_true", help="list scenarios and experiments")
    args = parser.parse_args(argv)
    if args.plan_comparison and args.private_snapshot is not None:
        # A private snapshot is owner material: it goes to the anonymised run
        # gallery, never to the plan comparison.
        parser.error("The plan comparison does not read private snapshots")
    if args.list:
        print("scenarios:", ", ".join(sorted(path.stem for path in SCENARIOS.glob("*.json"))))
        print("experiments:", ", ".join(sorted(EXPERIMENTS)))
        return 0

    scenario = _load(args)
    run_result = run(scenario, args.experiment)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    record = out / "run.private.json"
    record.write_text(results_json(run_result.results, run_result.problems))
    record.chmod(0o600)
    # The reader draws these; the dashboard reads `index.json`. The capacity is
    # the page contract's, never a metric's convenience default: a page that is
    # paginated to a taller page than the reader has clips every placement.
    rows_per_page = page_rows()
    index = write_run(
        out,
        scenario,
        run_result.results,
        run_result.problems,
        rows_per_page=rows_per_page,
        families={name: family for family, names in FAMILIES.items() for name in names},
    )
    gallery: Path | None = None
    if args.html_fallback:
        gallery = out / "index.private.html"
        write_gallery(gallery, scenario, run_result.results, run_result.problems)

    if args.visual_study:
        from composition_workbench.experiments.editions import compose_sequence

        study = out / "visual-study.private.html"
        study.write_text(render_visual_study(scenario, compose_sequence(scenario)))
        study.chmod(0o600)
        print(f"visual study: {study}")
    if args.plan_comparison:
        from composition_workbench.experimental import showcase

        plan_dir = out / "plans"
        plan_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        showcase.write(scenario, plan_dir)
        print(f"plan showcase: {plan_dir / 'index.html'}")
    if args.artist_studies:
        from composition_workbench.artist_studies import render_artist_studies

        artist_studies = out / "artist-studies.private.html"
        artist_studies.write_text(render_artist_studies(scenario))
        artist_studies.chmod(0o600)
        print(f"artist studies: {artist_studies}")
    print(_summary(run_result))
    print(_fill_summary(index))
    print(f"editions: {out / 'editions'} ")
    print(f"index:    {out / 'index.json'}")
    if gallery is not None:
        print(f"fallback: {gallery}")
    # Three outcomes, three exit codes. A model that refused to compose is not a
    # run that succeeded: printing "refused ... ok" and exiting 0 let a refusal read
    # as a clean result in any gate or dashboard that trusts the exit code.
    refused = [name for name, result in run_result.results.items() if not result.pages]
    defective = [name for name, found in run_result.problems.items() if found]
    if defective:
        print(f"\ndefective: {', '.join(sorted(defective))}")
        return 1
    if refused:
        print(f"\nrefused: {', '.join(sorted(refused))}: no edition produced")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
