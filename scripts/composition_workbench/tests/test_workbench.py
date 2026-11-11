"""Workbench checks: the corpus is valid, every experiment is honest, runs repeat.

These run without a browser. The browser measurement happens in the gallery and is
reported there; these tests prove the parts that must never drift silently: source
fidelity, the labeled caveat, the registry, and determinism.

    PYTHONPATH=backend uv run pytest scripts/composition_workbench/tests -q
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest
from composition_workbench.experiments import EXPERIMENTS, RENDERED_LAYOUTS
from composition_workbench.experiments.dispatch import (
    TREATMENTS,
    brief_end,
    choose_lead,
    paginate,
    usable_art,
)
from composition_workbench.metrics import Metrics, fit
from composition_workbench.model import Scenario, load_scenario, scenario_from_dict
from composition_workbench.render import render_gallery
from composition_workbench.results import check

HERE = Path(__file__).resolve().parent
SCENARIOS = HERE.parent / "scenarios"


def scenario(name: str = "harbour-issue") -> Scenario:
    return load_scenario(SCENARIOS / f"{name}.json")


def test_the_committed_corpus_is_varied_enough_to_break_up_a_paper() -> None:
    corpus = scenario()
    assert len(corpus.all_item_ids()) >= 10
    assert corpus.source_count >= 5
    assert len(corpus.sections) >= 3
    lengths = sorted(len(corpus.item(item_id).body) for item_id in corpus.all_item_ids())
    assert lengths[0] <= 2, "the corpus needs short entries for a support band"
    assert lengths[-1] >= 8, "the corpus needs a long read to exercise continuations"


@pytest.mark.parametrize("name", sorted(EXPERIMENTS))
def test_every_experiment_accounts_for_every_source_block(name: str) -> None:
    corpus = scenario()
    result = EXPERIMENTS[name].compose(corpus)
    problems = check(result, corpus)
    assert problems == [], problems


@pytest.mark.parametrize("name", sorted(EXPERIMENTS))
def test_every_experiment_states_what_it_does_not_prove(name: str) -> None:
    result = EXPERIMENTS[name].compose(scenario())
    assert result.caveat.strip()
    assert result.label.strip()


@pytest.mark.parametrize("name", sorted(EXPERIMENTS))
def test_every_experiment_prints_only_layouts_the_renderer_draws(name: str) -> None:
    result = EXPERIMENTS[name].compose(scenario())
    used = {segment.layout for page in result.pages for segment in page.segments}
    assert used <= RENDERED_LAYOUTS


@pytest.mark.parametrize("name", sorted(EXPERIMENTS))
def test_runs_repeat_page_for_page(name: str) -> None:
    first = EXPERIMENTS[name].compose(scenario())
    second = EXPERIMENTS[name].compose(scenario())
    assert [page.segments for page in first.pages] == [page.segments for page in second.pages]


def test_a_corpus_that_names_an_absent_item_is_rejected() -> None:
    broken = {
        "schema": 1,
        "name": "broken",
        "items": [
            {"id": "a", "title": "A", "source": "S", "body": [{"kind": "paragraph", "text": "x"}]}
        ],
        "sections": [
            {"key": "front", "title": "Front", "blocks": [{"key": "b", "items": ["a", "missing"]}]}
        ],
    }
    with pytest.raises(ValueError, match="unknown item"):
        scenario_from_dict(broken, origin="synthetic")


def test_a_corpus_item_no_section_places_is_rejected() -> None:
    unused = {
        "schema": 1,
        "name": "unused",
        "items": [
            {"id": "a", "title": "A", "source": "S", "body": [{"kind": "paragraph", "text": "x"}]},
            {"id": "b", "title": "B", "source": "S", "body": [{"kind": "paragraph", "text": "y"}]},
        ],
        "sections": [{"key": "front", "title": "Front", "blocks": [{"key": "b", "items": ["a"]}]}],
    }
    with pytest.raises(ValueError, match="never placed"):
        scenario_from_dict(unused, origin="synthetic")


def test_the_renderer_refuses_a_layout_it_cannot_draw() -> None:
    corpus = scenario()
    result = EXPERIMENTS["dispatch"].compose(corpus)
    broken = type(result)(
        name=result.name,
        label=result.label,
        caveat=result.caveat,
        pages=tuple(
            page
            if page.number != 1
            else type(page)(
                number=page.number,
                segments=tuple(
                    type(segment)(
                        item_id=segment.item_id,
                        block_start=segment.block_start,
                        block_end=segment.block_end,
                        layout="invented-layout",
                    )
                    for segment in page.segments
                ),
                section=page.section,
            )
            for page in result.pages
        ),
    )
    with pytest.raises(ValueError, match="does not know layout"):
        render_gallery(corpus, {result.name: broken}, {})


def test_a_range_that_stops_early_is_reported_as_a_problem() -> None:
    corpus = scenario()
    result = EXPERIMENTS["dispatch"].compose(corpus)
    first = result.pages[0]
    trimmed = first.segments[0]
    broken_page = type(first)(
        number=first.number,
        segments=(
            type(trimmed)(
                item_id=trimmed.item_id,
                block_start=trimmed.block_start,
                block_end=trimmed.block_end - 1,
                layout=trimmed.layout,
            ),
            *first.segments[1:],
        ),
        section=first.section,
    )
    damaged = type(result)(
        name=result.name,
        label=result.label,
        caveat=result.caveat,
        pages=(broken_page, *result.pages[1:]),
        omissions=result.omissions,
    )
    problems = check(damaged, corpus)
    assert any("does not cover" in problem for problem in problems)


def test_usable_art_rejects_a_banner_and_a_logo() -> None:
    corpus = scenario()
    gallery = corpus.item("gallery")
    assert gallery.aspect is not None and gallery.aspect > 4
    assert not usable_art(gallery)
    ferry = corpus.item("ferry")
    assert ferry.image is None and not usable_art(ferry)


def test_a_picture_without_dimensions_is_not_a_plate() -> None:
    corpus = scenario()
    theatre = corpus.item("theatre")
    assert theatre.image is not None
    assert theatre.image_width is not None
    # The synthetic corpus declares dimensions, so a missing size is exercised by
    # the item it builds here: metadata absence must not read as "usable".
    from composition_workbench.model import Item

    unknown = Item(
        id="unknown",
        title="Unknown size",
        source="S",
        body=({"kind": "paragraph", "text": "x"},),
        image="art://x",
    )
    assert not usable_art(unknown)


def test_a_picture_that_is_a_little_square_still_earns_a_plate() -> None:
    corpus = scenario()
    tide = corpus.item("tide-study")
    assert usable_art(tide), "a portrait picture inside the range is a plate"


def test_the_section_opens_with_art_when_a_usable_picture_exists() -> None:
    corpus = scenario()
    front = corpus.sections[0]
    items = [corpus.item(item_id) for item_id in front.item_ids]
    lead = choose_lead(items)
    assert lead.id == "front-lead"
    assert usable_art(lead)


def test_a_section_without_a_usable_picture_opens_with_type() -> None:
    corpus = scenario()
    culture = corpus.sections[1]
    items = [corpus.item(item_id) for item_id in culture.item_ids]
    lead = choose_lead(items)
    assert lead.id == "gallery"
    assert not usable_art(lead)


def test_continuations_alternate_pace() -> None:
    corpus = scenario()
    result = EXPERIMENTS["dispatch"].compose(corpus)
    dense = [
        page for page in result.pages if any(s.layout == "dense-columns" for s in page.segments)
    ]
    quiet = [
        page for page in result.pages if any(s.layout == "quiet-measure" for s in page.segments)
    ]
    assert dense, "a long read should set a dense page"
    assert quiet, "a long read should set a calm page"
    # Alternation, not repetition: no three pages in a row share a treatment.
    sequence = [
        next(s.layout for s in page.segments if s.layout not in ("support-brief",))
        for page in result.pages
        if any(s.layout not in ("support-brief",) for s in page.segments)
    ]
    for index in range(len(sequence) - 2):
        assert not (
            sequence[index] == sequence[index + 1] == sequence[index + 2] == "dense-columns"
        )


def test_pagination_never_cuts_a_block_in_half() -> None:
    corpus = scenario()
    item = corpus.item("city-hall")
    parts = paginate(item, "dense-columns", Metrics())
    cursor = 0
    for start, end, _layout in parts:
        assert start == cursor
        assert end >= start
        cursor = end + 1
    assert cursor == len(item.body)


def test_a_bounded_entry_stops_at_its_word_budget() -> None:
    corpus = scenario()
    long_item = corpus.item("city-hall")
    assert brief_end(long_item) < len(long_item.body) - 1


def test_a_short_entry_prints_in_full() -> None:
    corpus = scenario()
    ferry = corpus.item("ferry")
    assert brief_end(ferry) == len(ferry.body) - 1


def test_fit_reports_nothing_when_one_block_is_taller_than_a_page() -> None:
    rows = [100.0, 2.0]
    taken, used = fit(rows, 0, 50.0)
    assert (taken, used) == (0, 0.0)


def test_the_gallery_names_every_experiment_and_claims_no_production_render() -> None:
    corpus = scenario()
    results = {name: module.compose(corpus) for name, module in EXPERIMENTS.items()}
    page = render_gallery(corpus, results, {name: [] for name in results})
    for name in results:
        assert name in page
    assert "workbench renderer" in page
    assert "Synthetic corpus" in page


def test_the_run_record_is_json_serializable() -> None:
    from composition_workbench.render import results_json

    corpus = scenario()
    results = {name: module.compose(corpus) for name, module in EXPERIMENTS.items()}
    record = json.loads(results_json(results, {name: [] for name in results}))
    assert set(record) == set(results)
    assert all(entry["caveat"] for entry in record.values())


def test_every_treatment_declares_a_measure_and_a_capacity() -> None:
    for name, treatment in TREATMENTS.items():
        assert treatment.layout == name
        assert treatment.chars_per_line > 0
        assert treatment.capacity > 0


def test_the_emitted_edition_is_the_shape_the_reader_accepts() -> None:
    from composition_workbench.emit import edition_document

    corpus = scenario()
    result = EXPERIMENTS["dispatch"].compose(corpus)
    document = edition_document(result, corpus, rows_per_page=58)
    entries = document["items"]
    assert entries
    # The page components key their rows by `section:position`.
    keys = [(entry["section_key"], entry["position"]) for entry in entries]
    assert len(keys) == len(set(keys)), "duplicate section:position would break the reader"
    for entry in entries:
        assert entry["page"], "a placement with no page is not a placement"
        assert entry["col_span"] >= 1 and entry["row_span"] >= 1
        assert 0 <= entry["block_start"] <= entry["block_end"] < len(entry["body"])
    assert document["frozen_layout"]["sections"]
    assert document["workbench"]["experiment"] == result.name


def test_emitted_placements_keep_every_source_block() -> None:
    from composition_workbench.emit import edition_document

    corpus = scenario()
    result = EXPERIMENTS["dispatch"].compose(corpus)
    document = edition_document(result, corpus, rows_per_page=58)
    covered: dict[str, list[int]] = {}
    for entry in document["items"]:
        covered.setdefault(entry["item_id"], []).extend(
            range(entry["block_start"], entry["block_end"] + 1)
        )
    for omission in document["workbench"]["omissions"]:
        body = len(
            next(e for e in document["items"] if e["item_id"] == omission["item_id"])["body"]
        )
        start = 0 if omission["block_start"] is None else omission["block_start"]
        end = body - 1 if omission["block_end"] is None else omission["block_end"]
        covered.setdefault(omission["item_id"], []).extend(range(start, end + 1))
    for item_id in corpus.all_item_ids():
        assert sorted(covered[item_id]) == list(range(len(corpus.item(item_id).body))), item_id


def test_synthetic_art_is_written_for_the_reader_to_load(tmp_path) -> None:
    from composition_workbench.emit import write_run

    corpus = scenario()
    results = {name: module.compose(corpus) for name, module in EXPERIMENTS.items()}
    write_run(tmp_path, corpus, results, {name: [] for name in results}, rows_per_page=58)
    art = sorted(path.stem for path in (tmp_path / "art").glob("*.svg"))
    assert art, "synthetic pictures need files: the reader loads http(s) only"
    index = json.loads((tmp_path / "index.json").read_text())
    assert {entry["name"] for entry in index["experiments"]} == set(results)


def test_two_regions_that_print_over_each_other_are_reported() -> None:
    from composition_workbench.results import ExperimentResult, Page, Rect, Segment, grid_problems

    result = ExperimentResult(
        name="probe",
        label="probe",
        caveat="a probe, not a paper",
        pages=(
            Page(
                number=1,
                segments=(
                    Segment("a", 0, 0, "solver-story", rect=Rect(0, 0, 8, 20)),
                    Segment("b", 0, 0, "support-brief", rect=Rect(10, 4, 4, 6)),
                ),
            ),
        ),
    )
    problems = grid_problems(result)
    assert problems, "two rectangles on the same rows and columns must be a problem"
    assert "overlaps" in problems[0]


def test_a_region_that_leaves_the_grid_is_reported() -> None:
    from composition_workbench.results import ExperimentResult, Page, Rect, Segment, grid_problems

    result = ExperimentResult(
        name="probe",
        label="probe",
        caveat="a probe, not a paper",
        pages=(
            Page(
                number=1,
                segments=(Segment("a", 0, 0, "solver-story", rect=Rect(0, 8, 8, 4)),),
            ),
        ),
    )
    assert any("grid" in problem for problem in grid_problems(result))


def test_a_page_that_is_half_run_and_half_region_is_reported() -> None:
    from composition_workbench.results import ExperimentResult, Page, Rect, Segment, grid_problems

    result = ExperimentResult(
        name="probe",
        label="probe",
        caveat="a probe, not a paper",
        pages=(
            Page(
                number=1,
                segments=(
                    Segment("a", 0, 0, "solver-story", rect=Rect(0, 0, 12, 4)),
                    Segment("b", 0, 0, "solver-story"),
                ),
            ),
        ),
    )
    assert any("mixes" in problem for problem in grid_problems(result))


def test_a_region_reaches_the_reader_at_its_own_row_and_column() -> None:
    from composition_workbench.emit import edition_document
    from composition_workbench.experiments.shapes import SHAPE, compose

    corpus = scenario()
    document = edition_document(compose(corpus), corpus, rows_per_page=58)
    opening = [entry for entry in document["items"] if entry["page"] == "A1"]
    assert len(opening) >= 3, "the shaped opening prints a band, a lead and a margin entry"
    lead = next(entry for entry in opening if entry["col_span"] == SHAPE.main_span)
    margin = next(entry for entry in opening if entry["col_span"] == SHAPE.margin_span)
    assert lead["col"] == 0
    assert margin["col"] == SHAPE.main_span, "the margin column starts where the measure ends"
    assert margin["col_span"] == SHAPE.margin_span
    assert margin["row"] == lead["row"], "both regions begin under the band"
    assert margin["row_span"] >= 1


def test_a_continuation_prints_as_a_later_part_not_as_a_new_story() -> None:
    from composition_workbench.experiments.shapes import compose

    corpus = scenario()
    result = compose(corpus)
    by_item: dict[str, list] = {}
    for page in result.pages:
        for segment in page.segments:
            by_item.setdefault(segment.item_id, []).append(segment)
    spread = {item: parts for item, parts in by_item.items() if len(parts) > 1}
    assert spread, "the corpus lead runs past one page, so it must be printed in parts"
    for item_id, parts in spread.items():
        assert {part.parts for part in parts} == {len(parts)}, item_id
        assert [part.part for part in parts] == list(range(1, len(parts) + 1)), item_id


def test_the_declared_page_capacity_is_the_page_contract() -> None:
    """A page that is paginated to a taller page than the reader has clips.

    The workbench declared 58 rows for a page that holds 39, so every placement
    was 33% taller than its box and the reader hid the difference (TASK-DK0189).
    """
    from composition_workbench.emit import page_rows

    assert page_rows() == 39, "the A4 page holds 39 rows at the frozen leading"
    assert page_rows() < 58, "a metric default must never stand in for the contract"


def test_the_emitted_placements_carry_the_composer_drawing_plan() -> None:
    """`display.runs` and `display.brief` are what the reader draws.

    Without them the reader re-breaks the text itself, so a page can look like it
    fits while it clips the end of a story.
    """
    from composition_workbench.emit import edition_document
    from composition_workbench.experiments.shapes import compose

    corpus = scenario()
    document = edition_document(compose(corpus), corpus, rows_per_page=39)
    stories = [entry for entry in document["items"] if entry["display"]["look"] == "story"]
    briefs = [entry for entry in document["items"] if entry["display"]["look"] == "brief"]
    assert stories and briefs
    assert all(entry["display"]["runs"] for entry in stories), "a story draws its runs"
    assert all(entry["display"].get("brief") for entry in briefs), "a brief draws its clip"


def test_page_fill_counts_a_page_that_ends_short_but_excuses_the_last() -> None:
    """Blank paper is a finding, and the paper is allowed to end short.

    `page_check.py` skips continuation pages, which is how a story that stops
    half way leaves a blank sheet and nothing says so (TASK-DK0190).
    """
    from composition_workbench.emit import page_fill

    document = {
        "items": [
            {"page": "A1", "row": 0, "row_span": 35},
            {"page": "A2", "row": 0, "row_span": 6},
            {"page": "A3", "row": 0, "row_span": 5},
        ]
    }
    fill = page_fill(document, rows_per_page=39)
    assert fill["pages"] == 3
    assert [page["page"] for page in fill["short"]] == ["A2"]
    assert fill["short"][0]["used"] == 6
    assert fill["wasted_outside_last"] == 33


def test_a_page_within_the_soft_bottom_is_not_reported() -> None:
    from composition_workbench.emit import page_fill

    document = {
        "items": [{"page": "A1", "row": 0, "row_span": 36}, {"page": "A2", "row": 0, "row_span": 3}]
    }
    assert page_fill(document, rows_per_page=39)["short"] == []


def test_the_index_records_fill_and_the_summary_is_honest(tmp_path) -> None:
    from composition_workbench.emit import write_run

    corpus = scenario()
    results = {name: module.compose(corpus) for name, module in EXPERIMENTS.items()}
    write_run(tmp_path, corpus, results, {name: [] for name in results}, rows_per_page=39)
    index = json.loads((tmp_path / "index.json").read_text())
    for entry in index["experiments"]:
        fill = entry["fill"]
        assert fill["rows_per_page"] == 39
        assert fill["pages"] == entry["pages"]
    shapes = next(entry for entry in index["experiments"] if entry["name"] == "shapes")
    # One page may end short when the next whole block cannot fit; the filler
    # states which unit blocked it, so the number is never unexplained.
    assert len(shapes["fill"]["short"]) <= 1
    assert shapes["fill"]["wasted_outside_last"] <= 5


def test_a_story_cannot_print_at_a_brief_role_in_a_story_block() -> None:
    """The reader types a block from its layout, so the label cannot disagree.

    A story labelled a brief was measured at six rows and drawn at seven, which
    is how a page hid a line of text per placement (TASK-DK0189). A deliberate
    `support-brief` narrowing is allowed; a plain story role swap is not.
    """
    from composition_workbench.results import ExperimentResult, Page, Segment, role_problems

    corpus = scenario()
    theatre = "theatre"  # authored in the culture section's `stories` block
    result = ExperimentResult(
        name="probe",
        label="probe",
        caveat="a probe, not a paper",
        pages=(
            Page(
                number=1,
                segments=(
                    Segment(theatre, 0, 2, "solver-story", role="brief"),
                    Segment(theatre, 0, 2, "solver-story", role="story"),
                    Segment(theatre, 0, 2, "support-brief", role="brief"),
                ),
            ),
        ),
    )
    problems = role_problems(result, corpus)
    assert len(problems) == 1, problems
    assert "theatre on page 1" in problems[0]


def test_a_page_ends_short_only_when_it_says_why() -> None:
    """A page is a budget to spend: the filler must not leave a sheet of air.

    The owner read pages A7-A15 of the shape experiment and saw blank paper. Now
    the paper is eight pages, and a page may end short only when the next whole
    unit cannot fit — and then the decision list names that unit (TASK-DK0191).
    """
    from composition_workbench.emit import edition_document, page_fill
    from composition_workbench.experiments.shapes import compose

    corpus = scenario()
    result = compose(corpus)
    document = edition_document(result, corpus, rows_per_page=39)
    fill = page_fill(document, rows_per_page=39)
    assert len(fill["short"]) <= 1, fill["short"]
    for item in fill["short"]:
        stated = [line for line in result.decisions if "page" in line and item["page"][1:] in line]
        assert stated, f"{item['page']} ends short without saying which unit would not fit"


def test_the_shape_experiment_no_longer_wastes_pages() -> None:
    """Eight pages, not fifteen: the filler spends the material once."""
    from composition_workbench.experiments.shapes import compose

    result = compose(scenario())
    assert len(result.pages) <= 9, len(result.pages)


def test_a_brief_is_atomic_and_never_prints_in_parts() -> None:
    from composition_workbench.experiments.shapes import compose
    from composition_workbench.results import BRIEF_ROLES

    result = compose(scenario())
    briefs = [
        segment for page in result.pages for segment in page.segments if segment.role in BRIEF_ROLES
    ]
    assert briefs
    assert {segment.parts for segment in briefs} == {1}


def test_three_editions_choose_three_different_devices() -> None:
    """A device that carried one of the last two editions is not offered again.

    Without the portfolio the paper picks the same trick until the material runs
    out, which is the one-trick the owner warned about (TASK-DK0192).
    """
    from composition_workbench.experiments.editions import compose_sequence

    results = compose_sequence(scenario())
    assert len(results) == 3
    devices = [result.label.split(":")[1].split(",")[0].strip() for result in results]
    assert len(set(devices)) == 3, devices


def test_every_edition_choice_carries_a_structured_reason() -> None:
    from composition_workbench.experiments.editions import choose, material_of

    material = material_of(scenario())
    history = []
    for _ in range(3):
        score = choose(history, material)
        assert score.reasons, "a choice without a reason cannot be defended"
        for reason in score.reasons:
            assert set(reason) == {"kind", "code", "params"}, reason
            assert isinstance(reason["params"], dict)
            assert reason["kind"] in {"material", "portfolio", "occasion", "reader"}
        history.append(score)


def test_the_chooser_is_deterministic_and_never_repeats_an_opening() -> None:
    from composition_workbench.experiments.editions import choose, material_of

    material = material_of(scenario())
    first = []
    history: list = []
    for _ in range(3):
        score = choose(history, material)
        first.append(score)
        history.append(score)

    again = []
    history = []
    for _ in range(3):
        score = choose(history, material)
        again.append(score)
        history.append(score)

    assert first == again
    openings = [score.rhythm[0] for score in first]
    assert all(left != right for left, right in itertools.pairwise(openings)), openings


def test_the_three_editions_are_drawn_without_clipping_and_stay_filled() -> None:
    from composition_workbench.emit import edition_document, page_fill
    from composition_workbench.experiments.editions import compose_sequence

    corpus = scenario()
    for result in compose_sequence(corpus):
        document = edition_document(result, corpus, rows_per_page=39)
        fill = page_fill(document, rows_per_page=39)
        assert fill["blank_rows"] <= 60, (result.name, fill["blank_rows"])
