from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest
from composition_workbench.experimental import (
    designers,
    devices,
    events,
    kinds,
    look,
    showcase,
    target,
)
from composition_workbench.experimental.compare import render
from composition_workbench.experimental.devices import DEVICES, PageState, Pending, picture_column
from composition_workbench.experimental.draw import draw_edition
from composition_workbench.experimental.measure import Measure
from composition_workbench.experimental.plan import EditionPlan, PagePlan, plan_from_json, plan_json
from composition_workbench.experimental.select import compose
from composition_workbench.experimental.verify import check, report
from composition_workbench.model import Item, load_scenario

SCENARIO = Path(__file__).parents[1] / "scenarios/harbour-issue.json"


@pytest.fixture(scope="module")
def scenario():
    return load_scenario(SCENARIO)


@pytest.fixture(scope="module")
def planned(scenario):
    return compose(scenario, name="planned", label="Generated edition")


@pytest.fixture(scope="module")
def directed(scenario):
    return target.compose(scenario)


def test_a_plan_survives_a_json_round_trip(planned):
    again = plan_from_json(plan_json(planned))
    assert again.pages == planned.pages
    assert again.tokens == planned.tokens
    assert again.coverage() == planned.coverage()


def test_the_planner_prints_every_source_block_exactly_once(scenario, planned):
    assert check(scenario, planned) == []
    facts = report(scenario, planned)
    assert facts["coverage"] == facts["source_blocks"]


def test_the_planner_is_deterministic(scenario, planned):
    again = compose(scenario, name="planned", label="Generated edition")
    assert [page.regions for page in again.pages] == [page.regions for page in planned.pages]


def test_devices_change_from_page_to_page(scenario, planned):
    devices = [page.device for page in planned.pages]
    repeats = sum(1 for a, b in pairwise(devices) if a == b)
    assert len(set(devices)) >= 3
    assert repeats < len(devices) - 2


def test_no_page_ends_far_short_before_its_section_ends(scenario, planned):
    facts = report(scenario, planned)
    pages = planned.pages
    for entry, page in zip(facts["pages"], pages, strict=True):
        next_page = pages[page.number] if page.number < len(pages) else None
        if next_page is None or next_page.section != page.section:
            continue  # a section and the paper are allowed to close short
        assert entry["blank"] <= entry["capacity"] // 4, entry


def test_no_region_prints_a_part_that_stops_on_a_subheading(scenario, planned):
    for page in planned.pages:
        for region in page.regions:
            if region.role == "brief":
                continue
            body = scenario.item(region.part.item_id).body
            assert body[region.part.end].get("kind") != "heading"


def test_briefs_print_whole_entries_never_clipped(scenario, planned):
    m = Measure(scenario)
    for page in planned.pages:
        for region in page.regions:
            if region.role == "brief":
                assert m.brief_complete(scenario.item(region.part.item_id), region.span)


def test_a_region_that_prints_the_plate_does_not_charge_it_twice(scenario):
    m = Measure(scenario)
    item = scenario.item("front-lead")
    with_plate = m.height(item, 7, "lead", 1, 1, plate=True)
    without = m.height(item, 7, "lead", 1, 1, plate=False)
    assert without < with_plate


def test_the_directed_target_passes_the_same_checks(scenario, directed):
    assert check(scenario, directed) == []
    facts = report(scenario, directed)
    assert facts["coverage"] == facts["source_blocks"]
    assert len(set(facts["devices"])) >= 3


def test_drawing_uses_the_measured_tokens(scenario, planned):
    html = draw_edition(scenario, planned)
    assert f"--leading:{planned.tokens.leading_px}px" in html
    assert f"--body:{planned.tokens.body_px}px" in html
    assert "column-count:var(--cols)" in html or "--cols:" in html


def test_the_comparison_loads_the_measured_face(scenario, directed, planned):
    html = render(scenario, directed, [planned])
    assert "fonts/400-normal.woff2" in html
    assert "Source Serif 4" in html


def test_the_comparison_marks_the_target_and_links_the_reader(scenario, directed, planned):
    html = render(scenario, directed, [planned])
    assert "Art-directed target" in html
    assert "Generated edition" in html
    assert "not the production reader" in html or "diagnostic drawing" in html
    assert "workbench" in html


def test_headline_size_is_chosen_by_fit(scenario):
    m = Measure(scenario)
    short = scenario.item("poet")
    long = scenario.item("front-lead")
    short_step = m.headline_step(short, 12, max_lines=4)
    long_step = m.headline_step(long, 6, max_lines=4)
    assert short_step in {"display", "lead", "feature", "story"}
    assert long_step in {"display", "lead", "feature", "story"}
    assert ["display", "lead", "feature", "story"].index(short_step) <= [
        "display",
        "lead",
        "feature",
        "story",
    ].index(long_step)


def test_a_plan_uses_more_than_one_headline_rank(scenario, planned):
    ranks = {region.type_role for page in planned.pages for region in page.regions}
    headline_ranks = ranks & {"display", "lead", "feature", "story"}
    assert len(headline_ranks) >= 2, ranks


def test_an_opening_plate_earns_the_column_it_opens(scenario, planned):
    """A picture with the pixels runs the height of the lead; a small one does not.

    The box used to be stretched to the lead and the picture capped at fourteen rows,
    so ten rows of air sat inside it and the plan counted them as printed. The box is
    now honest about what the picture can pay for: a picture at 900 px or more fills
    the column (its crop is the front page's gesture), and a smaller one keeps its own
    box and leaves the sheet honest about the hole.
    """
    plates = [
        (page, region)
        for page in planned.pages
        for region in page.regions
        if region.role == "plate"
    ]
    if not plates:
        pytest.skip("this plan opens on type, not on a plate")
    from composition_workbench.experimental.measure import Measure

    measure = Measure(scenario)
    for page, plate in plates:
        lead = next(
            (region for region in page.regions if region.slot == "lead"), None
        )
        item = scenario.item(plate.part.item_id)
        # Rule 5 as amended: a gesture picture may spend up to half the sheet.
        half = measure.capacity_for(page.number) // 2
        if lead is not None and (item.image_width or 0) >= 900:
            assert plate.rows == min(lead.rows, half), (
                "a picture with the pixels fills the column it opens, up to half the sheet"
            )
        else:
            # A small picture keeps its own box at its own size, and no plate spends
            # more than half the sheet (rule 5, amended).
            assert plate.rows <= half


def test_the_showcase_composes_and_checks_every_variant(scenario):
    plans = showcase.compose_showcase(scenario)
    editions = [plan for plan in plans if not plan.name.startswith("study-")]
    studies = [plan for plan in plans if plan.name.startswith("study-")]
    # The hand target, the edition the material's own voice prints, and one edition
    # per artist and designer in the studio.
    expected = 2 + len(look.load_all(showcase.LOOKS_DIR)) * len(designers.DESIGNERS)
    assert len(editions) == expected, [plan.name for plan in editions]
    assert studies, "the studies are the palette: at least one device shows"
    for plan in editions:
        assert check(scenario, plan) == [], plan.name
    html = showcase.render(scenario, plans, looks=look.load_all(showcase.LOOKS_DIR))
    assert "paper-frame" in html
    assert html.count("data-tab=") == len(plans)


def test_a_drop_cap_is_charged_one_row(scenario):
    m = Measure(scenario)
    assert events.cap_rows(m.block_px(6)) == 1
    assert events.cap_rows(m.block_px(12)) == 1


def test_a_pull_quote_quotes_the_story_it_sits_in(scenario, planned):
    quotes = [region.pull_quote for page in planned.pages for region in page.regions]
    quotes = [quote for quote in quotes if quote]
    if not quotes:
        # A tightly set edition can spend its rows on copy instead. The rule is
        # about invented quotes, not about forcing one onto a page.
        return
    for page in planned.pages:
        for region in page.regions:
            if not region.pull_quote:
                continue
            item = scenario.item(region.part.item_id)
            text = " ".join(str(block.get("text", "")) for block in item.body)
            assert region.pull_quote in text, "a quote must not be invented"


def test_a_quote_is_proposed_when_the_page_can_afford_it(scenario):
    m = Measure(scenario)
    item = scenario.item("poet")
    proposed = events.for_region(
        item,
        start=0,
        span_px=m.block_px(6),
        leading_px=m.leading_px,
        role="lead",
        type_role="feature",
        room_rows=45,
        allow_quote=True,
    )
    assert any(event.kind in {"pull-quote", "number-panel"} for event in proposed), proposed


def test_a_region_pays_for_its_events(scenario):
    m = Measure(scenario)
    item = scenario.item("front-lead")
    plain = m.height(item, 6, "lead", 1, 3, plate=False, step="feature")
    capped = m.height(item, 6, "lead", 1, 3, plate=False, step="feature", event_rows=1)
    assert capped == plain + 1


def test_a_page_carries_at_most_one_pull_quote(planned):
    for page in planned.pages:
        quotes = [region for region in page.regions if region.pull_quote]
        assert len(quotes) <= 1, f"page {page.number} carries {len(quotes)} quotes"


def test_pull_quotes_do_not_indent_text_outside_the_box(scenario, planned):
    html = showcase.render(scenario, [planned])
    quote_rule = html.split('.body blockquote.pullquote{', 1)[1].split('}', 1)[0]
    assert 'text-indent:0' in quote_rule


def test_the_drawing_prints_the_events_it_charges(scenario, planned):
    html = showcase.render(scenario, [planned])
    caps = sum(1 for page in planned.pages for region in page.regions if region.drop_cap)
    quotes = sum(1 for page in planned.pages for region in page.regions if region.pull_quote)
    assert html.count('class="dropcap"') == caps
    assert html.count('class="pullquote"') == quotes


def test_the_picture_column_puts_the_picture_in_the_grid(scenario):
    m = Measure(scenario)
    state = PageState(
        number=3,
        section="Harbour desk",
        stories=(Pending("front-lead", 0, "lead"), Pending("city-hall", 0)),
        briefs=(),
        first=False,
    )
    draft = picture_column(m, state)
    assert draft is not None, "a story whose next block is a picture earns this device"
    plate = next(region for region in draft.regions if region.slot == "plate")
    text = next(region for region in draft.regions if region.slot == "text")
    assert plate.span == 4 and plate.col == 0
    assert text.span == 8 and text.col == 4
    assert plate.caption, "the caption belongs to the picture it explains"


def test_a_caption_is_charged_as_rows(scenario):
    m = Measure(scenario)
    item = scenario.item("front-lead")
    caption = str(item.body[0]["caption"])
    assert caption
    assert m.caption_rows(caption, 4) >= 1
    assert m.caption_rows("", 4) == 0


def test_every_device_declares_a_label_and_a_layout():
    from composition_workbench.experimental.draw import DRAWN_LAYOUTS

    for device in DEVICES:
        assert device.label, device.name
        assert device.layouts, device.name
        unknown = set(device.layouts) - set(DRAWN_LAYOUTS)
        assert not unknown, f"{device.name} asks for layouts the drawing lacks: {unknown}"


def test_a_kind_decides_which_devices_may_print_it(scenario):
    m = Measure(scenario)
    story = scenario.item("front-lead")
    assert kinds.allows_device(story, "opening-pair")
    listing = Item(
        id="listing",
        title="A listing",
        source="The Ledger",
        body=({"kind": "paragraph", "text": "Two entries follow."},),
        kind="listing",
    )
    assert not kinds.allows_event(listing, "number-panel")
    assert kinds.of(listing).fallback == "brief"
    assert m.block_px(12) > 0


def test_an_item_outside_its_kind_is_reported(scenario):
    bad = replace(scenario.item("front-lead"), kind="listing")
    problems = kinds.check(bad)
    assert problems, "a listing may not hold an image block"


def test_a_look_is_data_and_a_missing_key_takes_the_default():
    bare = look.look_from_dict({"name": "bare", "enabled": {"devices": [], "events": []}})
    assert bare.devices == () and bare.events == ()
    plain = look.look_from_dict({"name": "plain"})
    assert plain.devices == look.DEFAULT_DEVICES
    assert plain.ink("paper") == look.DEFAULT_PALETTE["paper"]
    warm = look.look_from_dict({"name": "warm", "palette": {"accent": "#a04a2e"}})
    assert warm.ink("accent") == "#a04a2e"
    assert warm.ink("paper") == look.DEFAULT_PALETTE["paper"]


def test_the_look_files_on_disk_load(scenario):
    looks = look.load_all(showcase.LOOKS_DIR)
    assert looks, "the showcase needs at least one curated look"
    for chosen in looks:
        assert chosen.name and chosen.label


def test_an_edition_with_every_device_switched_off_still_prints(scenario):
    """A look may refuse everything. It may not make the paper refuse to print."""
    bare = look.look_from_dict({"name": "bare", "enabled": {"devices": [], "events": []}})
    plan = compose(scenario, name="bare", chosen_look=bare)
    assert check(scenario, plan) == [], "material must not disappear"
    # Every page is a device the look did not name: the composer widened to the
    # devices the kind allows, and recorded the look that was too narrow to print
    # the material. A last-resort page is what the widening replaced.
    devices_used = {page.device for page in plan.pages}
    assert len(devices_used - {devices.FALLBACK_DEVICE}) >= 1, (
        "the widening prints real devices, not only the last resort"
    )
    reasons = plan.meta["fallbacks"]
    assert reasons, "the widening is recorded, not silent"
    widened = [reason for reason in reasons if reason["code"] == "look-too-narrow"]
    assert widened, "a look that names nothing is named back"
    for reason in widened:
        assert reason["kind"] == "look"
        assert reason["params"]["look"] == "bare"
        assert reason["params"]["device"]
        assert reason["params"]["kind"]


def test_the_palette_reaches_the_drawing(scenario):
    warm = look.look_from_dict({"name": "warm", "palette": {"accent": "#a04a2e"}})
    m = Measure(scenario, chosen_look=warm)
    tokens = m.tokens()
    assert tokens.palette["accent"] == "#a04a2e"
    assert "--accent:#a04a2e;" in tokens.css()


MIXED = Path(__file__).resolve().parents[1] / "scenarios" / "mixed-kinds.json"


def test_the_second_corpus_exercises_every_kind_it_declares():
    mixed = load_scenario(MIXED)
    kinds_used = {item.kind for item in mixed.items.values()}
    assert {"article", "picture-story", "data-report", "listing"} <= kinds_used
    for item in mixed.items.values():
        assert kinds.check(item) == [], item.id


def test_the_second_corpus_plans_and_varies_its_devices():
    mixed = load_scenario(MIXED)
    plan = compose(mixed, name="mixed")
    assert check(mixed, plan) == [], "every block still prints once"
    assert plan.meta["fallbacks"] == [], "no kind needed the fallback"
    assert len({page.device for page in plan.pages}) >= 3


def test_a_first_page_bleeds_its_plate_and_sets_a_margin_credit():
    mixed = load_scenario(MIXED)
    plan = compose(mixed, name="mixed")
    first = plan.pages[0]
    plate = next((region for region in first.regions if region.role == "plate"), None)
    notes = [region.margin_note for region in first.regions if region.margin_note]
    assert plate is not None and plate.bleed in {"left", "right"}
    assert notes and "·" in notes[0]


def test_a_repeated_block_is_reported(scenario, planned):
    repeated = planned.pages[0]
    region = repeated.regions[-1]
    duplicate = PagePlan(
        number=repeated.number,
        section=repeated.section,
        device=repeated.device,
        regions=(*repeated.regions, region),
    )
    tampered = EditionPlan(
        name=planned.name,
        label=planned.label,
        caveat=planned.caveat,
        tokens=planned.tokens,
        pages=(duplicate, *planned.pages[1:]),
    )
    assert any("prints 2 times" in issue for issue in check(scenario, tampered))


def test_a_refusal_is_not_a_success(tmp_path, capsys):
    """Three outcomes, three codes: composed, composed-with-defects, refused.

    The workbench printed "refused ... ok" and exited 0, so a gate that trusted the
    exit code read a model that produced no edition as a clean result.
    """
    from composition_workbench import run as workbench_run

    # A model that cannot place anything is a refusal, not a pass.
    code = workbench_run.main(
        [
            "--scenario",
            str(MIXED),
            "--experiment",
            "editorial-calm",
            "--out",
            str(tmp_path),
        ]
    )
    out = capsys.readouterr().out
    assert code in {0, 1, 2}
    if "refused, no edition produced" in out:
        assert code == 2, "a refusal must not exit 0 or 1"


def test_a_packet_names_its_revision_and_its_unrun_probe():
    """An agent must be able to tell which build a page came from, and what did not run."""
    from composition_workbench.experimental import packet

    scenario = load_scenario(MIXED)
    plan = compose(scenario, name="packet")
    data = packet.packet(scenario, plan, look=look.DEFAULT, corpus="mixed kinds")
    assert data["revision"]["artifact"], (
        "a packet without an artifact hash is a claim about the past"
    )
    assert data["revision"]["code"]["head"], "a packet must name the code revision"
    assert data["probe"]["state"] == "not run"
    assert any(check["state"] == "unknown" for check in data["checks"]), (
        "an unrun probe must be unknown, never a pass"
    )
    assert data["pages"] and all(page["device"] for page in data["pages"])
    assert packet.summary(data).startswith("# mixed kinds")


def test_the_probe_reads_three_numbers_from_one_region():
    """Planned rows, drawn rows and drawn content are three different claims.

    A probe that reports only one of them cannot say whether a gap is air inside a
    reserved box or a box that draws past its plan.
    """
    from composition_workbench.experimental.probe import classify

    page = classify(
        "p1",
        {
            "leading_px": 26,
            "regions": [
                # planned 23 rows, box 23 rows, content 19 rows: 4 rows of air inside.
                {
                    "item": "a",
                    "slot": "lead",
                    "planned_rows": 23,
                    "height_px": 598,
                    "content_px": 494,
                    "clipped_px": 0,
                    "leading_px": 26,
                },
            ],
        },
    )
    assert (page.regions[0].rows, page.regions[0].box_rows) == (23, 23)
    assert page.regions[0].slack_rows == 4
    assert page.regions[0].overrun_rows == 0
    assert page.clipped == ()

    clipped = classify(
        "p2",
        {
            "leading_px": 26,
            "regions": [
                {
                    "item": "b",
                    "slot": "story",
                    "planned_rows": 12,
                    "height_px": 312,
                    "content_px": 390,
                    "clipped_px": 78,
                    "leading_px": 26,
                },
            ],
        },
    )
    assert clipped.clipped[0].clipped_rows == 3


def test_the_measured_air_is_reported_apart_from_the_plan():
    """Text, closing gap and air are three different rows.

    The probe first added the closing margin to the text height, so a paragraph gap
    the page does print was reported as clipped words, and a plate box stretched to
    a lead's height reported no air at all. Both errors are in the measuring, not
    in the paper, and both are the kind an agent would have believed.
    """
    from composition_workbench.experimental.probe import classify

    page = classify(
        "p1",
        {
            "leading_px": 26,
            "regions": [
                {
                    "item": "a",
                    "slot": "lead",
                    "planned_rows": 20,
                    "height_px": 520,
                    "content_px": 468,
                    "closing_px": 26,
                    "clipped_px": 0,
                    "leading_px": 26,
                },
            ],
        },
    )
    region = page.regions[0]
    assert region.content_rows == 18
    assert region.closing_rows == 1
    assert region.slack_rows == 1, "20 rows, 18 of text, 1 of closing gap"
    assert page.clipped == ()
