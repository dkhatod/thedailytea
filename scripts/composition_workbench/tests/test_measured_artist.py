from pathlib import Path

from composition_workbench.experiments.measured_artist import EXPERIMENTS
from composition_workbench.model import load_scenario
from composition_workbench.results import check

SCENARIO = Path(__file__).resolve().parents[1] / "scenarios" / "harbour-issue.json"


def test_three_measured_variants_preserve_placement_rectangles_and_coverage():
    scenario = load_scenario(SCENARIO)
    assert set(EXPERIMENTS) == {"artist-paired", "artist-ink", "artist-passage"}
    for experiment in EXPERIMENTS.values():
        result = experiment.compose(scenario)
        assert result.pages
        assert result == experiment.compose(scenario)
        assert all(segment.rect is not None for page in result.pages for segment in page.segments)
        assert check(result, scenario) == []
        assert "not" in result.caveat.lower()


def test_three_recipes_use_distinct_authored_widths():
    scenario = load_scenario(SCENARIO)
    signatures = {tuple(tuple(p) for p in exp.spans(scenario)) for exp in EXPERIMENTS.values()}
    assert len(signatures) == 3
