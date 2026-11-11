from dataclasses import replace
from pathlib import Path

from composition_workbench.experiments.editions import compose_sequence
from composition_workbench.model import load_scenario
from composition_workbench.visual_study import render_visual_study

SCENARIO = Path(__file__).resolve().parents[1] / "scenarios" / "harbour-issue.json"


def test_visual_study_is_deterministic_and_shows_actual_placements():
    scenario = load_scenario(SCENARIO)
    results = compose_sequence(scenario)
    rendered = render_visual_study(scenario, results)
    assert rendered == render_visual_study(scenario, results)
    assert "Experimental renderer" in rendered
    for result in results:
        for page in result.pages:
            for segment in page.segments:
                assert f'data-item="{segment.item_id}"' in rendered
    assert "voice-warm" in rendered and "voice-ink" in rendered and "voice-olive" in rendered
    assert 'class="brief-group"' in rendered
    assert "Briefs" in rendered
    assert "page heights can grow" in rendered


def test_visual_study_escapes_item_content():
    scenario = load_scenario(SCENARIO)
    item_id = next(iter(scenario.items))
    items = dict(scenario.items)
    items[item_id] = replace(items[item_id], title="<script>alert(1)</script>")
    scenario = replace(scenario, items=items)
    rendered = render_visual_study(scenario, compose_sequence(scenario))
    assert "<script>alert(1)</script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered


def test_visual_study_supports_missing_images_and_long_headlines():
    scenario = load_scenario(SCENARIO)
    items = {
        key: replace(item, image=None, image_width=None, image_height=None, title=item.title * 5)
        for key, item in scenario.items.items()
    }
    scenario = replace(scenario, items=items)
    results = compose_sequence(scenario)
    rendered = render_visual_study(scenario, results)
    assert len(results) == 3
    assert 'class="hero"' not in rendered
    assert items["front-lead"].title in rendered
