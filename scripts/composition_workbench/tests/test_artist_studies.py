from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path

from composition_workbench.artist_studies import render_artist_studies
from composition_workbench.model import load_scenario

SCENARIO = Path(__file__).resolve().parents[1] / "scenarios" / "harbour-issue.json"


class Items(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "article" and "data-item" in values:
            self.ids.append(values["data-item"])


def test_three_deterministic_directions_keep_every_item_in_authored_order():
    scenario = load_scenario(SCENARIO)
    html = render_artist_studies(scenario)
    assert html == render_artist_studies(scenario)
    assert all(f'data-direction="{name}"' in html for name in ("paired", "ink", "passage"))
    parser = Items()
    parser.feed(html)
    assert parser.ids == scenario.all_item_ids() * 3
    assert "not measured" in html.lower()


def test_missing_cover_is_text_led_and_headlines_are_escaped():
    scenario = load_scenario(SCENARIO)
    lead = scenario.all_item_ids()[0]
    items = dict(scenario.items)
    items[lead] = replace(items[lead], image=None, title="<script>unsafe</script>")
    html = render_artist_studies(replace(scenario, items=items))
    assert "<script>unsafe</script>" not in html
    assert "&lt;script&gt;unsafe&lt;/script&gt;" in html
    assert 'class="hero"' not in html
    assert html.count(f'data-item="{lead}" data-visual="text-led"') == 3


def test_workbench_flag_writes_a_private_study(tmp_path):
    from composition_workbench.run import main

    args = ["--artist-studies", "--experiment", "production-solver", "--out", str(tmp_path)]
    assert main(args) == 0
    study = tmp_path / "artist-studies.private.html"
    assert study.exists()
    assert study.stat().st_mode & 0o777 == 0o600
    assert 'data-direction="paired"' in study.read_text()


def test_each_body_block_is_kept_once_per_direction():
    scenario = load_scenario(SCENARIO)
    item = scenario.item(scenario.all_item_ids()[0])
    text = next(block["text"] for block in item.body if block["kind"] == "paragraph")
    assert render_artist_studies(scenario).count(text) == 3
