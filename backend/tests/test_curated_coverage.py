"""Coverage: every eligible identity has one emitted home, and every promise points at it."""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.curated.contracts.editorial import Ledger
from app.curated.contracts.facts import Measure
from app.curated.flow.book import compose
from app.curated.flow.more_entries import collect_more
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_more import _number, _plan
from tests.test_reader_desk_choices import STYLE, topic_story

FRAMES = {frame.frame_id: frame for frame in STYLE.frames}


def test_five_held_items_from_one_source_each_get_their_own_more_row() -> None:
    pool = [facts(f"s{n}", minutes=2, source="src1", title=f"Story {n}") for n in range(5)]
    plan = edit(edition(*pool, source_desks={"src1": "news"}))
    by_id = {item.item_id: item for item in pool}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert set(entries.item_ids) == {item.item_id for item in pool}
    assert not any(r.code == "more.curated_out" for r in entries.reasons)


def test_grouped_source_and_floods_keep_every_member_without_folds() -> None:
    grouped = [
        facts(f"g{n}", minutes=2, source="src-g", group_rows=True, title=f"Show {n}")
        for n in range(5)
    ]
    plan = edit(edition(*grouped, source_desks={"src-g": "news"}))
    by_id = {item.item_id: item for item in grouped}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert set(entries.item_ids) == {item.item_id for item in grouped}
    assert not any(
        r.code in ("more.grouped_source", "more.curated_out", "more.batch_line")
        for r in entries.reasons
    )
    assert all(by_id[item_id].group_rows for item_id in entries.item_ids)


def test_episodes_and_repeated_titles_stay_individual_rows() -> None:
    pool = [
        facts(
            "e7",
            kind="episode",
            minutes=2,
            series="The Apothecary Diaries",
            series_id="s1",
            episode=7,
            source="src1",
            title="The Apothecary Diaries: Episode 7",
        ),
        facts(
            "e8",
            kind="episode",
            minutes=2,
            series="The Apothecary Diaries",
            series_id="s1",
            episode=8,
            source="src1",
            title="The Apothecary Diaries: Episode 8",
        ),
        facts("d1", minutes=None, title="Coming up on your list", source="src1"),
        facts("d2", minutes=None, title="Coming up on your list", source="src1"),
    ]
    plan = edit(edition(*pool, source_desks={"src1": "news"}))
    by_id = {item.item_id: item for item in pool}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert set(entries.item_ids) == {item.item_id for item in pool}
    assert not any(r.code in ("more.batch_line", "more.duplicate_title") for r in entries.reasons)


def test_hidden_winner_has_strictly_one_more_home_and_no_body_home() -> None:
    hidden_item = topic_story("technology")
    kept = facts("kept", kind="article", minutes=4, source="src2")
    base = replace(edition(hidden_item, kept), source_desks={})
    plan = edit(replace(base, desk_hidden=frozenset({"technology"})))
    by_id = {item.item_id: item for item in (hidden_item, kept)}
    paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
    from tests.curated_fixture import semantic

    homes = [
        home
        for home in semantic.observe(paper, by_id).homes
        if home.item_id == hidden_item.item_id and home.primary
    ]
    assert len(homes) == 1, homes
    assert homes[0].kind == "more", homes[0]
    assert homes[0].section == "more"
    for page in paper.pages:
        if page.section in ("more",):
            continue
        for part in page.primitives:
            assert part.item_id != hidden_item.item_id, (page.section, part.group_id, part.role)


def test_colophon_cue_points_at_first_colophon_page_after_route_closing(monkeypatch) -> None:
    import app.curated.flow.book as book

    plan, by_id = _plan()
    by_id = {
        item_id: item.model_copy(
            update={"measures": (Measure(code="words", value=100.0, unit="min"),)}
        )
        for item_id, item in by_id.items()
    }
    route = plan.art.route
    assert route is not None
    plan = plan.model_copy(
        update={
            "art": plan.art.model_copy(
                update={"route": route.model_copy(update={"page_slot": "closing"})}
            )
        }
    )
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    monkeypatch.setattr(book, "spilled_from", lambda _sections: spilled)
    monkeypatch.setattr(book, "printed_ids", lambda *_pages: frozenset({"a1"}))
    paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
    first_colophon = next(page.n for page in paper.pages if page.section == "colophon")
    cues = [
        " ".join(line.text for line in part.lines)
        for page in paper.pages
        if page.section == "more"
        for part in page.primitives
        if part.group_id == "more:colophon"
    ]
    assert cues
    assert f"p. {first_colophon}" in cues[-1].lower(), (cues, first_colophon)
    assert any(page.section == "news" or page.role == "closing" for page in paper.pages)


def test_impossible_more_row_refuses_instead_of_overflowing() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.placement_errors import FlowError

    plan, by_id = _plan()
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    entries = collect_more(
        plan, by_id, Ledger(), printed=frozenset({"a1"}), spilled=spilled, style=STYLE
    )
    frame = FRAMES["a4"].model_copy(update={"height_px": 90})
    with pytest.raises(FlowError) as caught:
        more_pages(
            STYLE,
            plan,
            by_id,
            entries,
            frame,
            __import__("app.curated.flow.book", fromlist=["cuts_for"]).cuts_for(STYLE),
        )
    message = str(caught.value)
    assert "v1" in message or "r1" in message
    assert "fit" in message.lower() or "tall" in message.lower() or "page" in message.lower()


def test_band_transfer_reconciles_more_ledger_refs_and_tail() -> None:
    from tests.curated_band_fixtures import _bands, _with_band_share, _with_spares
    from tests.test_curated_edition_shape import STYLE as SHAPE_STYLE
    from tests.test_curated_edition_shape import _one_page_cap

    style = _with_band_share(_one_page_cap(SHAPE_STYLE), 0.0, per_edition=1)
    plan, by_id = _with_spares(style, spares=1)
    paper = compose(style=style, plan=plan, facts=by_id, frame_id="a4")
    bands = {one.item_id for one in _bands(paper) if one.item_id}
    rows_by_page = {
        page.n: {
            part.item_id
            for part in page.primitives
            if (part.group_id or "").startswith("more:desk:") and part.item_id
        }
        for page in paper.pages
        if page.section == "more"
    }
    more_ids = {item for ids in rows_by_page.values() for item in ids}
    assert bands, "the band drew the only spare"
    assert bands <= set(by_id)
    assert not (bands & more_ids)
    assert "m0" not in more_ids
    assert all(ids for ids in rows_by_page.values()), "no empty More tail page"
    ledger = paper.ledger
    assert ledger is not None
    for n, ids in rows_by_page.items():
        del n
        assert ids
    for key, number in ledger.numbers.items():
        if key.startswith("more.desk."):
            desk = key.split(".", 2)[2]
            assert number.value == sum(
                1
                for page in paper.pages
                if page.section == "more"
                for part in page.primitives
                if (part.group_id or "").startswith(f"more:number:{desk}:")
            )
    for page in paper.pages:
        for part in page.primitives:
            if part.numbers:
                for number in part.numbers:
                    if number.key.startswith("more.desk.") and number.value == 0:
                        assert "in More" not in " ".join(line.text for line in part.lines)


def _hidden_paper():
    hidden_item = topic_story("technology")
    kept = facts("kept", kind="article", minutes=4, source="src2")
    base = replace(edition(hidden_item, kept), source_desks={})
    plan = edit(replace(base, desk_hidden=frozenset({"technology"})))
    by_id = {item.item_id: item for item in (hidden_item, kept)}
    paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
    return plan, by_id, paper


def test_adapter_observes_hidden_more_home_with_a_real_target_and_passes() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities, identity_index

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    report = coverage_report(paper, by_id, expected)
    assert report.violations == [], report.violations
    assert report.more_keys == {identity_index(by_id["i-technology"])}


def test_adapter_rejects_missing_target_even_when_no_targets_are_observed() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities, target_report
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    observed = semantic.observe(paper, by_id)
    empty = replace(observed, targets=())
    report = target_report(paper, by_id, expected, empty)
    assert any(v.startswith("missing_target:") for v in report.violations), report.violations
    assert coverage_report(paper, by_id, expected, empty).violations


def test_adapter_rejects_wrong_url_version_null_owner_and_wrong_heading() -> None:
    from tests.curated_coverage_adapter import expected_identities, target_report
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    hidden = by_id["i-technology"]
    wrong_url = {**by_id, hidden.item_id: hidden.model_copy(update={"url": "https://wrong.test/x"})}
    assert target_report(paper, wrong_url, expected, semantic.observe(paper, wrong_url)).violations
    wrong_version = {
        **by_id,
        hidden.item_id: hidden.model_copy(update={"version_id": "v-wrong"}),
    }
    assert target_report(
        paper, wrong_version, expected, semantic.observe(paper, wrong_version)
    ).violations
    null_owner = _mutate_primitive(
        paper,
        lambda part: part.item_id == hidden.item_id and part.role == "title",
        lambda part: part.model_copy(update={"item_id": None, "open_item_id": None}),
    )
    assert target_report(
        null_owner, by_id, expected, semantic.observe(null_owner, by_id)
    ).violations
    wrong_heading = _mutate_primitive(
        paper,
        lambda part: part.item_id == hidden.item_id and part.role == "title",
        lambda part: part.model_copy(
            update={"lines": [part.lines[0].model_copy(update={"text": "Wrong heading"})]}
        ),
    )
    assert target_report(
        wrong_heading, by_id, expected, semantic.observe(wrong_heading, by_id)
    ).violations


def _mutate_primitive(paper, match, change):
    pages = []
    for page in paper.pages:
        primitives = [change(part) if match(part) else part for part in page.primitives]
        pages.append(page.model_copy(update={"primitives": primitives}))
    return paper.model_copy(update={"pages": pages})


def test_adapter_rejects_phantom_batch_id_and_duplicate_masked_missing() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    hidden = by_id["i-technology"].item_id
    expected = expected_identities(by_id, forced={hidden: ("more",)})
    phantom_pages = []
    for page in paper.pages:
        if page.section == "more":
            kept = [
                part.model_copy(update={"item_id": None}) if part.item_id == hidden else part
                for part in page.primitives
            ]
            page = page.model_copy(update={"primitives": kept})
        phantom_pages.append(page)
    phantom = paper.model_copy(update={"pages": phantom_pages})
    report = coverage_report(phantom, by_id, expected, semantic.observe(phantom, by_id))
    assert any(
        v.startswith(("phantom_home:", "missing_target:", "missing_primary_home:"))
        for v in report.violations
    ), report.violations
    assert report.violations


def test_adapter_rejects_duplicate_rows_on_one_page_and_across_pages() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    hidden = by_id["i-technology"].item_id
    expected = expected_identities(by_id, forced={hidden: ("more",)})
    more = next(page for page in paper.pages if page.section == "more")
    title = next(
        part for part in more.primitives if part.item_id == hidden and part.role == "title"
    )
    duplicate = paper.model_copy(
        update={
            "pages": [
                page.model_copy(update={"primitives": [*page.primitives, title]})
                if page is more
                else page
                for page in paper.pages
            ]
        }
    )
    report = coverage_report(duplicate, by_id, expected, semantic.observe(duplicate, by_id))
    assert any("duplicate" in v for v in report.violations), report.violations


def test_adapter_same_title_and_same_url_pairs_stay_distinct_and_swap_fails() -> None:
    from tests.curated_coverage_adapter import expected_identities, target_report
    from tests.curated_fixture import semantic

    shared = "https://example.test/shared"
    hidden_item = topic_story("technology").model_copy(update={"title": "Same", "url": shared})
    kept = facts("kept", kind="article", minutes=4, source="src2").model_copy(
        update={"title": "Same", "url": shared, "version_id": "v-kept"}
    )
    base = replace(edition(hidden_item, kept), source_desks={})
    plan = edit(replace(base, desk_hidden=frozenset({"technology"})))
    facts_map = {item.item_id: item for item in (hidden_item, kept)}
    expected = expected_identities(facts_map, forced={hidden_item.item_id: ("more",)})
    paper = compose(style=STYLE, plan=plan, facts=facts_map, frame_id="a4")
    assert (
        target_report(paper, facts_map, expected, semantic.observe(paper, facts_map)).violations
        == []
    )
    swapped = _mutate_primitive(
        paper,
        lambda part: part.item_id == hidden_item.item_id and part.role == "title",
        lambda part: part.model_copy(update={"open_item_id": kept.item_id}),
    )
    report = target_report(swapped, facts_map, expected, semantic.observe(swapped, facts_map))
    assert report.violations, report.violations


def test_adapter_intentional_pointer_binds_promised_destination() -> None:
    from tests.curated_coverage_adapter import expected_identities, target_report
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    more = next(page for page in paper.pages if page.section == "more")
    kept = by_id["kept"]
    pointer = next(
        part for part in more.primitives if part.item_id == "i-technology" and part.role == "title"
    )
    extra = pointer.model_copy(
        update={
            "item_id": None,
            "open_item_id": kept.item_id,
            "role": "body",
            "lines": [pointer.lines[0].model_copy(update={"text": "Read the kept story"})],
        }
    )
    with_pointer = paper.model_copy(
        update={
            "pages": [
                page.model_copy(update={"primitives": [*page.primitives, extra]})
                if page is more
                else page
                for page in paper.pages
            ]
        }
    )
    report = target_report(with_pointer, by_id, expected, semantic.observe(with_pointer, by_id))
    assert not [v for v in report.violations if v.startswith("foreign_target")], report.violations
    assert not [v for v in report.violations if v.startswith("missing_target")], report.violations
    bad = extra.model_copy(update={"open_item_id": "missing-item"})
    broken = paper.model_copy(
        update={
            "pages": [
                page.model_copy(update={"primitives": [*page.primitives, bad]})
                if page is more
                else page
                for page in paper.pages
            ]
        }
    )
    assert any(
        v.startswith("foreign_target")
        for v in target_report(broken, by_id, expected, semantic.observe(broken, by_id)).violations
    )


def test_adapter_page_shift_passes_and_page_actions_resolve_separately() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities, target_report
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    shift = 7
    pages = []
    for page in paper.pages:
        refs = {key: value + shift for key, value in page.refs.items()}
        primitives = [
            part.model_copy(
                update={"page_ref": part.page_ref + shift if part.page_ref is not None else None}
            )
            for part in page.primitives
        ]
        pages.append(
            page.model_copy(update={"n": page.n + shift, "refs": refs, "primitives": primitives})
        )
    shifted = paper.model_copy(update={"pages": pages})
    assert coverage_report(shifted, by_id, expected).violations == []
    assert (
        target_report(shifted, by_id, expected, semantic.observe(shifted, by_id)).violations == []
    )


def test_matrix_zero_one_five_sources_desks_and_floods_lose_nothing() -> None:
    from app.curated.flow.book import cuts_for
    from app.curated.flow.furniture.more import more_pages

    def entries_for(pool, sources):
        plan = edit(edition(*pool, source_desks=sources))
        by_id = {item.item_id: item for item in pool}
        return plan, by_id, collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)

    for count in (0, 1):
        pool = [facts(f"one{n}", minutes=2, source="src1") for n in range(count)]
        if not pool:
            continue
        _plan0, _by, entries = entries_for(pool, {"src1": "news"})
        assert len(entries.entries) == count
    one = [facts("only", minutes=2, source="src1")]
    plan1, by1, entries1 = entries_for(one, {"src1": "news"})
    assert entries1.item_ids == ("only",)
    assert more_pages(STYLE, plan1, by1, entries1, FRAMES["a4"], cuts_for(STYLE))[0].rids == [
        "only"
    ]

    five_sources = [
        facts(f"fs{s}", minutes=2, source=f"src{s}", title=f"Source story {s}") for s in range(5)
    ]
    _plan5, _by5, entries5 = entries_for(five_sources, {f"src{s}": "news" for s in range(5)})
    assert set(entries5.item_ids) == {item.item_id for item in five_sources}

    desks = [
        facts(f"d{n}", minutes=2, source=f"src{n % 2}", title=f"Desk story {n}") for n in range(35)
    ]
    _plan35, _by35, entries35 = entries_for(desks, {"src0": "news", "src1": "watching"})
    assert set(entries35.item_ids) == {item.item_id for item in desks}

    flood = [facts(f"f{n}", minutes=2, source="src1", title=f"Flood story {n}") for n in range(100)]
    plan100, by100, entries100 = entries_for(flood, {"src1": "news"})
    assert len(entries100.entries) == 100
    phone = more_pages(STYLE, plan100, by100, entries100, FRAMES["phone"], cuts_for(STYLE))
    assert len(phone) > 1
    assert [item for page in phone for item in page.rids] == list(entries100.item_ids)

    flood322 = [
        facts(f"x{n}", minutes=2, source="src1", title=f"Big flood story {n}") for n in range(322)
    ]
    _plan322, _by322, entries322 = entries_for(flood322, {"src1": "news"})
    assert len(entries322.entries) == 322
    assert len({entry.item_id for entry in entries322.entries}) == 322


def test_multilingual_titles_and_phone_same_title_pairs_keep_ten_distinct_rows() -> None:
    from app.curated.flow.book import cuts_for
    from app.curated.flow.furniture.more import more_pages

    pool = []
    for pair in range(5):
        for episode in (1, 2):
            pool.append(
                facts(
                    f"p{pair}e{episode}",
                    kind="episode",
                    minutes=2,
                    source="src1",
                    title=f"Die lange Nacht der Rückkehr {pair} — 東京の夜",
                    series=f"Series {pair}",
                    series_id=f"s{pair}",
                    episode=episode * (pair + 1),
                )
            )
    plan = edit(edition(*pool, source_desks={"src1": "news"}))
    by_id = {item.item_id: item for item in pool}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert len(entries.entries) == 10
    titles = [entry.title for entry in entries.entries]
    assert len(set(titles)) == 10, titles
    assert sum("Ep " in title for title in titles) == 10
    pages = more_pages(STYLE, plan, by_id, entries, FRAMES["phone"], cuts_for(STYLE))
    rows = {part.item_id for page in pages for part in page.primitives if part.item_id}
    assert rows >= {item.item_id for item in pool}
    assert all("東京" in title for title in titles)


def test_same_title_duplicate_without_distinguishing_fact_reports_missing() -> None:
    from app.curated.flow.more_entries import collect_more

    a = facts("samea", minutes=None, source="src1", title="Identical")
    b = facts("sameb", minutes=None, source="src1", title="Identical")
    for item in (a, b):
        assert item.episode is None and item.when is not None
    a = a.model_copy(update={"when": None, "series": None})
    b = b.model_copy(update={"when": None, "series": None})
    plan = edit(edition(a, b, source_desks={"src1": "news"}))
    by_id = {"samea": a, "sameb": b}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert len(entries.entries) == 2
    assert any(
        reason.code == "more.fact_missing" and reason.params.get("field") == "discriminator"
        for reason in entries.reasons
    )


def test_coming_up_has_one_host_and_no_duplicate_strip() -> None:
    from app.curated.flow.book import cuts_for
    from app.curated.flow.furniture.more import more_pages

    plan, by_id = _plan()
    plan = plan.model_copy(update={"coming_up": ["r1"]})
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset({"a1"}), style=STYLE)
    with_desks = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], cuts_for(STYLE))
    hosted = [
        page.n
        for page in with_desks
        if any(
            part.item_id == "r1" and (part.group_id or "").startswith("rundown:ahead")
            for part in page.primitives
        )
    ]
    assert len(hosted) == 1, hosted
    no_desks = plan.model_copy(update={"desks": []})
    bare = more_pages(STYLE, no_desks, by_id, entries, FRAMES["a4"], cuts_for(STYLE))
    assert not [
        part
        for page in bare
        for part in page.primitives
        if (part.group_id or "").startswith("rundown:ahead")
    ]


def test_hidden_winner_with_runner_up_and_hidden_source_assignment_stay_strict_more() -> None:
    from tests.curated_fixture import semantic

    hidden_item = topic_story("technology")
    runner = facts("runner", kind="article", minutes=4, source="src2")
    for source_desks in ({}, {hidden_item.source_id: "technology"}):
        base = replace(edition(hidden_item, runner), source_desks=source_desks)
        plan = edit(replace(base, desk_hidden=frozenset({"technology"})))
        by_id = {item.item_id: item for item in (hidden_item, runner)}
        paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
        homes = [
            home
            for home in semantic.observe(paper, by_id).homes
            if home.item_id == hidden_item.item_id and home.primary
        ]
        assert len(homes) == 1 and homes[0].kind == "more", homes
        for page in paper.pages:
            if page.section == "more":
                continue
            for part in page.primitives:
                assert part.item_id != hidden_item.item_id, (page.section, part.role)


def test_route_owned_colophon_is_not_appended_twice_and_missing_close_is_supplied_once() -> None:
    from app.curated.contracts.page_plan import Page
    from app.curated.flow.book import cuts_for
    from app.curated.flow.book_furniture import _with_colophon

    plan, by_id, paper = _hidden_paper()
    frame = FRAMES["a4"]
    bare = paper.model_copy(
        update={"pages": [page for page in paper.pages if page.section != "colophon"]}
    )
    closing = Page(n=bare.pages[-1].n + 1, role="colophon", section="colophon", slack_px=0)
    owned = bare.model_copy(update={"pages": [*bare.pages, closing]})
    kept = _with_colophon(STYLE, plan, by_id, cuts_for(STYLE), frame, owned)
    assert sum(page.section == "colophon" for page in kept.pages) == 1
    supplied = _with_colophon(STYLE, plan, by_id, cuts_for(STYLE), frame, bare)
    flags = [page.section == "colophon" for page in supplied.pages]
    assert any(flags)
    first = flags.index(True)
    assert all(flags[first:])


def test_real_day_freeze_reports_candidate_unproved_without_claiming_proof() -> None:
    from tests import curated_eligibility_oracle as oracle

    freeze = oracle.load_freeze()
    total = 0
    for day in oracle.DAYS:
        entries = freeze["days"][day]["identities"]
        total += len(entries)
        for entry in entries.values():
            assert entry["proved"] is False
            assert entry["eligibility"] == "candidate_unproved"
            assert entry["allowed_destinations"] == ["body", "more"]
    assert total == 412
    for day in oracle.DAYS:
        status = freeze["days"][day].get("declaration_status", {})
        assert status.get("exclusions") in ("unavailable", None)
    report = {
        "days": list(oracle.DAYS),
        "frames": list(oracle.FRAMES),
        "identities": total,
        "proved": 0,
        "candidate_unproved": total,
        "unknown_declarations": [
            "reader exclusions",
            "reader mutes",
            "source assignment",
            "rooms",
            "hidden",
            "order",
        ],
    }
    assert report["candidate_unproved"] == 412
