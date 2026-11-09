"""The judge, the studio, the department label, and the panels.

These tests are the instrument's own checks: they hold the composer to the brief's
numbers instead of to a feeling about a page. A change that makes a page prettier
and the numbers worse fails here, which is the point.
"""

from pathlib import Path

import pytest
from composition_workbench.experimental import (
    designers,
    devices,
    judge,
    kinds,
    look,
    rules,
    search,
    studio,
)
from composition_workbench.experimental.devices import PageState, Pending, picture_panel
from composition_workbench.experimental.measure import BAND_ROWS, Measure
from composition_workbench.experimental.select import _queues as queues
from composition_workbench.experimental.select import compose
from composition_workbench.experimental.verify import check
from composition_workbench.model import load_scenario

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"
LOOKS = Path(__file__).resolve().parents[1] / "looks"


@pytest.fixture(scope="module")
def harbour():
    return load_scenario(SCENARIOS / "harbour-issue.json")


@pytest.fixture(scope="module")
def breadth():
    """A weekly with three of every kind, a long read and pictures across the sheet."""
    return load_scenario(SCENARIOS / "breadth.json")


@pytest.fixture(scope="module")
def mixed():
    return load_scenario(SCENARIOS / "mixed-kinds.json")


def test_the_judge_passes_a_plan_it_should(harbour):
    """A look that reaches the numbers passes every check it can read."""
    plan = compose(
        harbour,
        name="quiet",
        chosen_look=look.load(LOOKS / "paper-7-warm.toml"),
        designer=designers.of("picture-editor"),
    )
    verdict = judge.judge(harbour, plan)
    unreadable = [check.name for check in verdict.checks if check.state == "unknown"]
    assert unreadable == ["drift"], "only the browser probe may be unproven"
    assert verdict.passed, [(check.name, check.detail) for check in verdict.checks]
    # Fill is reported, not gated: a page may end short when its next block cannot
    # fit, so the gate is that every short page has a reason (below).
    assert 0.0 < verdict.numbers["fill"] <= 1.0
    # A page may end short when its next block cannot fit it, but it must say so:
    # the rule is that every short page explains itself (owner's decision).
    assert verdict.numbers["unexplained_gaps"] == [], verdict.numbers["gaps"]


def test_the_judge_fails_a_plan_that_breaks_a_rule(harbour):
    """Take a passing plan and lose a page: the judge must refuse it."""
    plan = compose(
        harbour,
        name="quiet",
        chosen_look=look.load(LOOKS / "book-quiet.toml"),
        designer=designers.of("picture-editor"),
    )
    trimmed = type(plan)(
        name=plan.name,
        label=plan.label,
        caveat=plan.caveat,
        tokens=plan.tokens,
        pages=plan.pages[:-1],
        meta=plan.meta,
    )
    verdict = judge.judge(harbour, trimmed)
    states = {check.name: check.state for check in verdict.checks}
    assert states["coverage"] == "fail", "the last page holds blocks that must print"
    assert not verdict.passed


def test_the_drift_check_is_unknown_until_the_probe_runs(harbour):
    plan = compose(harbour, name="x")
    assert judge.judge(harbour, plan).checks[-1].state == "unknown"
    probed = judge.judge(harbour, plan, drift=[{"page": 1, "worst": 2, "where": "lead"}])
    assert probed.checks[-1].state == "pass"
    broken = judge.judge(harbour, plan, drift=[{"page": 1, "worst": 40, "where": "lead"}])
    assert broken.checks[-1].state == "fail"


def test_a_department_may_open_on_a_sheet_that_ended_short(mixed):
    """The design doc's department label, and the room the search finds for it.

    Whether a corpus closes a page short is an accident of its material, so this
    asks the mechanism directly: give a page the tail of one story and nothing else,
    and the next department should be able to open underneath its own label.
    """
    m = Measure(mixed)
    section = mixed.sections[0]
    stories, _briefs = queues(section, mixed, m)
    assert stories
    item = mixed.item(stories[0].item_id)
    exhausted = Pending(item.id, len(item.body) - 1, "story", 2)
    state = PageState(3, section.title, (exhausted,), (), False)
    # The sheet above has printed the story; the tail of it is what is left.
    row = 8
    draft = devices.department_tail(m, state, row=row, limit=m.capacity_for(3))
    if draft is None:
        pytest.skip("this corpus leaves no room for a second department on the sheet")
    # The label costs two rows at `row`; the department has to start below it, or
    # the label would print on top of the opening paragraph.
    assert min(region.row for region in draft.regions) >= row + BAND_ROWS
    assert draft.stories == () or all(region.row >= row + BAND_ROWS for region in draft.regions)
    plan = compose(mixed, name="share", chosen_look=look.load(LOOKS / "paper-7.toml"))
    for page in plan.pages:
        if page.labels:
            assert page.number > 1, "the opening page stands alone"


def test_a_front_page_never_carries_a_second_department(harbour):
    """A front page is one department; the label appears only from page two."""
    for stance in designers.DESIGNERS:
        plan = compose(harbour, name="x", designer=stance)
        assert not plan.pages[0].labels, stance.name


def test_the_panels_print_their_kind_as_one_unit(mixed):
    """A picture story prints as tiles, a data report as bars, both whole."""
    m = Measure(mixed)
    pictures = next(
        item
        for item in (mixed.item(i) for i in mixed.all_item_ids())
        if kinds.of(item).name == "picture-story"
    )
    state = PageState(3, "Culture", (Pending(pictures.id, 0, "story", 1),), (), False)
    draft = picture_panel(m, state)
    assert draft is not None and draft.device == "picture-panel"
    region = draft.regions[0]
    assert region.part.start == 0 and region.part.end == len(pictures.body) - 1, (
        "a panel prints the item whole, never a slice"
    )
    assert region.layout == "tiles"
    assert region.rows > 0


def test_a_chart_panel_draws_its_own_figures(mixed):
    """A chart panel is the report's numbers, not a stylist's invention."""
    m = Measure(mixed)
    reports = [
        item
        for item in (mixed.item(i) for i in mixed.all_item_ids())
        if kinds.of(item).name == "data-report"
    ]
    if not reports:
        pytest.skip("this corpus has no data report")
    state = PageState(3, "Science Desk", (Pending(reports[0].id, 0, "story", 1),), (), False)
    draft = devices.chart_panel(m, state)
    if draft is None:
        pytest.skip("this report states fewer than two figures")
    assert draft.regions[0].layout == "bars"
    assert draft.regions[0].part.end == len(reports[0].body) - 1


def test_a_look_is_data_and_needs_no_python(tmp_path):
    """A new artist is a file: one device switched on changes the edition."""
    base = (LOOKS / "paper-7.toml").read_text()
    # Switch off the device the house paper gives a data report, where the material
    # can print another page instead. A device the material *needs* is a different
    # claim: mixed kinds opens on a picture story that only `opening-pair` can
    # print, so the look is too narrow there and the plan records it.
    # Switch off two devices this corpus really prints with, so the claim is about
    # the look and not about a device the material never needed.
    quiet = (
        base.replace('name = "paper-7"', 'name = "quiet-test"')
        .replace('"stacked-bands", ', "")
        .replace('"picture-panel", ', "")
    )
    (tmp_path / "quiet-test.toml").write_text(quiet)
    scenario = load_scenario(SCENARIOS / "mixed-kinds.json")
    plain = look.load(LOOKS / "paper-7.toml")
    curated = look.load(tmp_path / "quiet-test.toml")
    assert curated.devices != plain.devices
    one = compose(scenario, name="one", chosen_look=plain)
    two = compose(scenario, name="two", chosen_look=curated)
    assert [page.device for page in one.pages] != [page.device for page in two.pages] or (
        one.pages != two.pages
    ), "switching a device off must change the edition without editing the planner"


def test_every_device_in_the_catalogue_is_drawable():
    """A device cannot exist without a layout the drawing knows."""
    from composition_workbench.experimental.draw import DRAWN_LAYOUTS

    for device in devices.DEVICES:
        missing = set(device.layouts) - DRAWN_LAYOUTS
        assert not missing, f"{device.name} declares a layout with no drawing: {missing}"
    for tail in devices.TAILS:
        assert set(tail.layouts) <= DRAWN_LAYOUTS, tail.name


def test_the_studio_compares_artists_and_designers(harbour):
    """Every artist, every designer, one judged cell each."""
    cells = studio.studio(harbour)
    assert len(cells) == len(look.load_all(LOOKS)) * len(designers.DESIGNERS)
    for cell in cells:
        assert cell.verdict is not None or cell.error, cell.name
        if cell.verdict is not None:
            assert cell.verdict.numbers["pages"] > 0
    reached = [cell for cell in cells if cell.verdict and cell.verdict.passed]
    # The studio is allowed to find no passing cell. What it may not do is hide a
    # failure: every cell reports the checks it broke.
    for cell in cells:
        if cell.verdict is not None and not cell.verdict.passed:
            assert cell.verdict.worst(1)[0].state in {"fail", "unknown"}, cell.name
    assert reached or all(cell.verdict for cell in cells), "every cell must be judged"


def test_the_search_never_prints_a_block_twice(mixed):
    """A page that opens a department must not leave its material queued twice."""
    for stance in designers.DESIGNERS:
        plan = compose(mixed, name=stance.name, designer=stance)
        assert check(mixed, plan) == [], stance.name


def test_rules_hold_the_page_contract(harbour):
    """The constraints live in one module, and the search only asks."""
    m = Measure(harbour)
    section = harbour.sections[0]
    stories = [
        Pending(item_id=harbour.all_item_ids()[0], start=0),
    ]
    # A rail needs something for its second column: one story alone takes the
    # measure instead, and prints on a device that fills the page.
    second = Pending(item_id=harbour.all_item_ids()[1], start=0)
    state = PageState(2, section.title, (stories[0], second), (), False)
    draft = devices.primary_rail(m, state)
    assert draft is not None
    assert rules.valid(m, state, draft) is None
    # A page that prints nothing is refused: the constraints exist so a plan
    # cannot quietly drop a story onto a page that holds no material.
    empty = devices.Draft(device="nothing", regions=(), stories=(), briefs=())
    assert rules.valid(m, state, empty) == "no regions"

    assert isinstance(search.BEAM, int)


def test_a_media_panel_prints_tiles_and_a_count(mixed):
    """Video and audio print as a panel: a header, tiles, a duration, no text."""
    scenario = load_scenario(SCENARIOS / "media-issue.json")
    m = Measure(scenario)
    videos = [scenario.item(i) for i in scenario.all_item_ids() if scenario.item(i).kind == "video"]
    if not videos:
        pytest.skip("this corpus has no video")
    state = PageState(
        3,
        "Watch",
        tuple(Pending(item.id, 0, "story", 1) for item in videos),
        (),
        False,
    )
    draft = devices.media_panel(m, state)
    assert draft is not None and draft.device == "media-panel"
    tiles = [region for region in draft.regions if region.role == "tile"]
    assert len(tiles) == len(videos), "one tile per item, and no item printed twice"
    assert all(region.caption for region in tiles), "a tile states its duration"
    assert all(
        scenario.item(region.part.item_id).title not in (region.caption or "") for region in tiles
    ), "a tile carries no per-item text, only its duration"
    header = draft.labels[0]
    assert header.kind == "panel"
    assert " of " in header.section, header.section
    assert rules.valid(m, state, draft) is None
    assert scenario.item(videos[0].id).duration_s is not None


def test_a_photo_band_prints_pictures_and_their_captions(mixed):
    """A picture-heavy story gets a band, and the band prints whole blocks."""
    m = Measure(mixed)
    pictures = [
        mixed.item(i)
        for i in mixed.all_item_ids()
        if sum(1 for b in mixed.item(i).body if b.get("kind") == "image") >= 2
    ]
    if not pictures:
        pytest.skip("this corpus has no item with two pictures")
    item = pictures[0]
    state = PageState(3, "Culture", (Pending(item.id, 0, "story", 1),), (), False)
    draft = devices.photo_band(m, state)
    if draft is None:
        pytest.skip("this item's pictures do not fit a band")
    band = draft.regions[0]
    assert band.role == "photo-band"
    printed = [item.body[i].get("kind") for i in range(band.part.start, band.part.end + 1)]
    assert printed.count("image") >= 2
    assert band.part.start == 0, "a band prints a contiguous run from the start"


def test_curation_round_trips_and_refuses_a_word_it_does_not_know(tmp_path):
    """The owner's verdict is data: three verbs, a note, and no silent typo."""
    from composition_workbench.experimental import curation

    sheet = curation.Curation()
    sheet.put(curation.Decision("keep", "this is my voice"), corpus="harbour", look="paper-7")
    sheet.put(curation.Decision("kill", "holes everywhere"), corpus="harbour", look="tabloid")
    path = tmp_path / "curation.json"
    sheet.write(path)

    back = curation.Curation.read(path)
    assert back.get("harbour", "paper-7").verdict == "keep"
    assert back.get("harbour", "paper-7").note == "this is my voice"
    assert back.killed("harbour") == {"tabloid"}, "only the killed look is refused"
    assert back.killed("media") == set(), "a verdict is scoped to its corpus"
    assert curation.summarise(back) == {"keep": 1, "watch": 0, "kill": 1}

    path.write_text('{"schema": 1, "decisions": {"harbour/x": {"verdict": "maybe"}}}')
    with pytest.raises(ValueError):
        curation.Curation.read(path)


def test_the_breadth_corpus_keeps_its_teeth(breadth):
    """A corpus that claims breadth must count for it, and the count must bite."""
    from composition_workbench.experimental import census

    counted = census.census(breadth)
    assert counted.teeth() == [], counted.teeth()
    assert counted.items >= 18
    assert counted.picture_share >= census.MIN_PICTURE_SHARE
    assert set(counted.kinds) >= {
        "article",
        "picture-story",
        "data-report",
        "listing",
        "video",
        "audio",
    }
    # Three of the picture stories carry at least three pictures each, so a band
    # has material and a panel is never empty.
    assert counted.kinds["picture-story"].most_pictures_in_one_item >= 3
    # The teeth bite on a corpus that only has short articles.
    thin = census.census(load_scenario(SCENARIOS / "harbour-issue.json"))
    problems = thin.teeth()
    assert any(problem.startswith("picture-story: no items") for problem in problems)
    assert any("pictures are" in problem for problem in problems)


def test_every_page_earns_a_role_and_the_edition_opens_and_closes(breadth):
    """A role is earned from material, recorded with a reason, and never invented."""
    from composition_workbench.experimental import roles

    plan = compose(
        breadth,
        name="roles",
        chosen_look=look.load(LOOKS / "paper-7-warm.toml"),
        designer=designers.of("daily"),
    )
    assert all(page.role for page in plan.pages), [page.role for page in plan.pages]
    assert all(page.role in roles.ROLES for page in plan.pages)
    assert plan.pages[0].role == "arrival"
    assert plan.pages[-1].role == "close"
    assert roles.sequence_problems(plan.pages, visual_kind=True) == []
    for page in plan.pages:
        assert page.role_reason is not None, page.number
        assert page.role_reason["kind"] == "role"
        assert page.role_reason["code"].startswith("role-")


def test_a_thin_corpus_is_not_failed_for_monotony_it_could_not_avoid(harbour):
    """Twelve short articles with two pictures cannot earn a picture gesture."""
    from composition_workbench.experimental import roles

    plan = compose(harbour, name="thin", chosen_look=look.load(LOOKS / "book-quiet.toml"))
    thin = roles.sequence_problems(plan.pages, visual_kind=False)
    assert not any("gesture" in problem for problem in thin)
    # The same edition, told that a picture story was available, is held to the
    # gesture. That is the rule; the corpus decides which reading applies.
    offered = roles.sequence_problems(plan.pages, visual_kind=True)
    assert set(thin) <= set(offered)


def test_a_one_page_edition_is_whole_and_is_not_graded_on_fill():
    """One short item: the page must welcome and conclude, and fill cannot grade it."""
    from composition_workbench.experimental import roles

    scenario = load_scenario(SCENARIOS / "gauntlet" / "single-short.json")
    plan = compose(
        scenario,
        name="whole",
        chosen_look=look.load(LOOKS / "paper-7.toml"),
        designer=designers.of("daily"),
    )
    assert len(plan.pages) == 1
    assert plan.pages[0].role == "whole"
    assert plan.pages[0].regions[0].part.end == len(scenario.item("notice").body) - 1, (
        "the whole item prints on the page, not half of it"
    )
    assert roles.sequence_problems(plan.pages) == []
    verdict = judge.judge(scenario, plan)
    assert verdict.numbers["single_page"] is True
    assert verdict.passed, [(check.name, check.detail) for check in verdict.checks]
    assert check(scenario, plan) == []


def test_the_role_chooser_does_not_call_a_one_page_edition_a_close():
    """The order of the checks matters: no material left on page one is `whole`."""
    from composition_workbench.experimental import roles
    from composition_workbench.experimental.devices import Draft, PageState

    scenario = load_scenario(SCENARIOS / "gauntlet" / "single-short.json")
    m = Measure(scenario)
    state = PageState(1, "Front Page", (Pending("notice", 0, "lead", 1),), (), True)
    draft = Draft("text-led", (), (), ())
    chosen = roles.choose(m, state, draft, roles=(), material_after=0, kinds_after=frozenset())
    assert chosen.role == "whole"
    assert chosen.reason["code"] == "role-whole"


def test_a_timetable_is_not_a_statistic():
    """A ferry notice must not print 07 as a figure: an invented emphasis."""
    from composition_workbench.experimental import figures
    from composition_workbench.model import scenario_from_dict

    def build(item: dict[str, object]):
        return scenario_from_dict(
            {
                "schema": 1,
                "name": "figures",
                "sections": [
                    {
                        "key": "front",
                        "title": "Front Page",
                        "blocks": [{"key": "lead", "style": "lead", "items": [item["id"]]}],
                    }
                ],
                "items": [item],
            },
            origin="test",
        ).item(str(item["id"]))

    notice = build(
        {
            "id": "notice",
            "title": "The ferry runs again from Monday",
            "source": "Harbour Notice",
            "kind": "article",
            "body": [
                {
                    "kind": "paragraph",
                    "text": "The 07:10 and the 18:30 are restored from Monday.",
                }
            ],
        }
    )
    assert figures.find(notice) is None, "a clock reading is not a figure"
    assert figures.all(notice) == (), "a timetable draws no bars"
    counted = build(
        {
            "id": "counted",
            "title": "Eleven centimetres",
            "source": "The Ashport Ledger",
            "kind": "data-report",
            "body": [
                {"kind": "paragraph", "text": "The mean has risen by 11 centimetres since 1964."}
            ],
        }
    )
    found = figures.find(counted)
    assert found is not None and found.value == "11"
