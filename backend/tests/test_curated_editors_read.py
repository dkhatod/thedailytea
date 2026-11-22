"""Independent display-list probes for the checks implemented so far."""

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, TextLine
from app.curated.dev.editors_read import editors_read


def primitive(role: str, text: str, item_id: str | None = None) -> Primitive:
    return Primitive.model_construct(
        type="text", role=role, lines=[TextLine(text=text, width_px=1)], item_id=item_id
    )


def check(*primitives: Primitive, role: str = "body") -> list[dict]:
    page = Page.model_construct(n=1, role=role, primitives=list(primitives))
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    findings = editors_read(
        plan, EditorialPlan.model_construct(desks=[], label="Weekend", lead=None), {}
    )
    return [finding for finding in findings if not finding["check"].startswith("gap.")]


def test_chrome_patterns_and_preserve_cases() -> None:
    for bad, code in [
        ("The VergeThe Verge logo.", "logo_alt"),
        ("<- notes", "backref"),
        ("about//news", "crumb"),
    ]:
        assert any(f["detail_code"] == code for f in check(primitive("body", bad)))
    for clean in [
        "The company logo.",
        "A logo appears here.",
        "Notes about news.",
        "A < b and c > d",
    ]:
        assert check(primitive("body", clean)) == []


def test_backref_marker_in_code_is_not_chrome() -> None:
    code = primitive("body", "return value; // <- explains this line").model_copy(
        update={"kind": "code"}
    )
    assert not any(f["check"] == "text.chrome" for f in check(code))
    assert any(f["detail_code"] == "backref" for f in check(primitive("body", "Footnote. <-︎")))


def test_repeated_deck_and_clean_deck() -> None:
    assert (
        check(primitive("deck", "One paragraph."), primitive("body", "One paragraph."))[0][
            "detail_code"
        ]
        == "deck_repeats_body"
    )
    assert check(primitive("deck", "A deck."), primitive("body", "A paragraph.")) == []


def test_contents_ordinals_are_not_destination_page_numbers() -> None:
    def row(number: int, destination: int) -> list[Primitive]:
        return [
            primitive("label", str(number)),
            primitive("heading", "Desk"),
            primitive("label", str(destination)),
        ]

    bad = check(*(row(1, 3) + row(3, 9) + row(5, 11)), role="contents")
    assert bad[0]["detail_code"] == "ordinal_gap"
    assert check(*(row(1, 3) + row(2, 9) + row(3, 11)), role="contents") == []


def test_contents_ordinals_continue_across_pages() -> None:
    def page(n: int, numbers: list[int]) -> Page:
        return Page.model_construct(
            n=n,
            role="contents",
            primitives=[
                p
                for number in numbers
                for p in (primitive("label", str(number)), primitive("heading", "Desk"))
            ],
        )

    plan = PagePlan.model_construct(frame_id="a4", pages=[page(2, [1, 2]), page(3, [3, 4])])
    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    assert not any(
        f["check"] == "furniture.contents_numbering" for f in editors_read(plan, editorial, {})
    )
    plan.pages[1] = page(3, [4, 5])
    assert any(
        f["check"] == "furniture.contents_numbering" for f in editors_read(plan, editorial, {})
    )


def test_over_sitting_uses_printed_cover_and_qualified_aggregate() -> None:
    cover = Page.model_construct(
        n=1, role="cover", primitives=[primitive("label", "SIXTY MINUTES FOR A READER")]
    )
    contents = Page.model_construct(
        n=2,
        role="contents",
        primitives=[primitive("heading", "News"), primitive("label", "40 briefs · 164 min")],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[cover, contents])
    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    findings = editors_read(plan, editorial, {})
    assert next(f for f in findings if f["check"] == "numbers.over_sitting")["params"] == {
        "figure": 164,
        "sitting": 60,
        "role": "desk_aggregate",
    }
    contents.primitives[1] = primitive("label", "164 min if you read every story")
    assert not any(f["check"] == "numbers.over_sitting" for f in editors_read(plan, editorial, {}))


def test_plural_count() -> None:
    assert check(primitive("label", "1 features"))[0]["detail_code"] == "singular_plural"
    assert check(primitive("label", "1 feature")) == []
    assert check(primitive("label", "11 features")) == []


def test_folio_names_section_not_preset() -> None:
    from app.curated.contracts.editorial import DeskPlan, EditorialPlan

    desk = DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=["a"])
    editorial = EditorialPlan.model_construct(desks=[desk], label="Weekend", lead="a")
    page = Page.model_construct(
        n=1,
        role="body",
        section="lead",
        primitives=[
            primitive("body", "Article.", "a"),
            primitive("folio", "THE DAILY TEA"),
            primitive("folio", "1"),
            primitive("folio", "WEEKEND"),
        ],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(
        f["check"] == "furniture.folio_not_section" for f in editors_read(plan, editorial, {})
    )
    page.primitives[-1] = primitive("folio", "NEWS")
    assert not any(
        f["check"] == "furniture.folio_not_section" for f in editors_read(plan, editorial, {})
    )


def test_commerce_lead_is_advisory_and_clean_headline_preserved() -> None:
    from app.curated.contracts.editorial import EditorialPlan

    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead="a")
    cover = Page.model_construct(
        n=1,
        role="cover",
        section="cover",
        primitives=[primitive("title", "The best deals to shop today", "a")],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[cover])
    result = editors_read(plan, editorial, {})
    assert any(f["check"] == "lead.form" and f["params"]["advisory"] for f in result)
    cover.primitives[0] = primitive("title", "The city opens a new library", "a")
    assert not any(f["check"] == "lead.form" for f in editors_read(plan, editorial, {}))


def test_list_only_cover_and_lead_cover() -> None:
    from app.curated.contracts.editorial import EditorialPlan

    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    cover = Page.model_construct(
        n=1,
        role="cover",
        section="cover",
        primitives=[
            primitive("heading", "First", "a"),
            primitive("heading", "Second", "b"),
            primitive("heading", "Third", "c"),
        ],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[cover])
    assert any(f["check"] == "cover.list_only" for f in editors_read(plan, editorial, {}))
    cover.primitives[0] = primitive("title", "First", "a")
    assert not any(f["check"] == "cover.list_only" for f in editors_read(plan, editorial, {}))


def test_video_row_without_still_and_video_with_still() -> None:
    from app.curated.contracts.editorial import DeskPlan, EditorialPlan
    from app.curated.contracts.facts import ItemFacts, Picture

    desk = DeskPlan.model_construct(
        desk_id="watching", name="Watching", format="watch_grid", item_ids=["a"]
    )
    editorial = EditorialPlan.model_construct(desks=[desk], label="Weekend", lead=None)
    facts = {
        "a": ItemFacts.model_construct(
            kind="video",
            picture=Picture.model_construct(kind="video still", url="https://example.test/a"),
        )
    }
    page = Page.model_construct(
        n=1, role="body", section="watch_grid", primitives=[primitive("title", "Film", "a")]
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(f["check"] == "watch.no_stills" for f in editors_read(plan, editorial, facts))
    page.primitives.append(
        Primitive.model_construct(
            type="picture", role="picture", lines=[], item_id="a", picture_item_id="a"
        )
    )
    assert not any(f["check"] == "watch.no_stills" for f in editors_read(plan, editorial, facts))


def test_desk_minutes_name_their_units() -> None:
    from app.curated.contracts.editorial import DeskPlan

    editorial = EditorialPlan.model_construct(
        desks=[
            DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=[])
        ],
        label="Weekend",
        lead=None,
    )
    page = Page.model_construct(
        n=2,
        role="contents",
        section="contents",
        primitives=[
            primitive("label", "1"),
            primitive("heading", "News"),
            primitive("label", "40 briefs · 164 min"),
            primitive("label", "3"),
            primitive("label", "News"),
            primitive("label", "36 min of the sitting"),
        ],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(f["check"] == "numbers.unit_ambiguous" for f in editors_read(plan, editorial, {}))
    page.primitives[2] = primitive("label", "164 min if you read every story")
    assert not any(
        f["check"] == "numbers.unit_ambiguous" for f in editors_read(plan, editorial, {})
    )


def test_lead_advisory_preserves_diplomatic_deals() -> None:
    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead="a")
    cover = Page.model_construct(
        n=1,
        role="cover",
        section="cover",
        primitives=[primitive("title", "World leaders discuss climate deals", "a")],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[cover])
    assert not any(f["check"] == "lead.form" for f in editors_read(plan, editorial, {}))


def test_repeated_story_and_continuation_preserved() -> None:
    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    pages = [
        Page.model_construct(
            n=1, role="body", section="", primitives=[primitive("title", "A story", "a")]
        ),
        Page.model_construct(
            n=2, role="body", section="", primitives=[primitive("title", "A story", "a")]
        ),
    ]
    plan = PagePlan.model_construct(frame_id="a4", pages=pages)
    assert any(
        f["check"] == "story.repeat" and f.get("item_id") == "a"
        for f in editors_read(plan, editorial, {})
    )
    pages[1].primitives[:] = [primitive("body", "Continuation.", "a")]
    assert not any(f["check"] == "story.repeat" for f in editors_read(plan, editorial, {}))


def test_cross_source_overlap_is_advisory_only() -> None:
    from app.curated.contracts.facts import ItemFacts

    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    page = Page.model_construct(
        n=1,
        role="body",
        section="",
        primitives=[
            primitive("title", "Major discovery changes medical research", "a"),
            primitive("title", "Major discovery changes medical research", "b"),
        ],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    facts = {
        "a": ItemFacts.model_construct(source_id="one"),
        "b": ItemFacts.model_construct(source_id="two"),
    }
    assert any(
        f["check"] == "story.repeat" and f["params"].get("advisory")
        for f in editors_read(plan, editorial, facts)
    )
    facts["b"] = ItemFacts.model_construct(source_id="one")
    assert not any(f["check"] == "story.repeat" for f in editors_read(plan, editorial, facts))


def test_printed_desk_aggregate_disagreement() -> None:
    from app.curated.contracts.editorial import DeskPlan

    desk = DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=["a"])
    editorial = EditorialPlan.model_construct(desks=[desk], label="Weekend", lead=None)
    contents = Page.model_construct(
        n=1,
        role="contents",
        section="contents",
        primitives=[
            primitive("label", "1"),
            primitive("heading", "News"),
            primitive("label", "40 briefs · 164 min"),
        ],
    )
    body = Page.model_construct(
        n=2,
        role="body",
        section="briefing",
        primitives=[primitive("title", "Story", "a"), primitive("label", "40 briefs · 100 min")],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[contents, body])
    assert any(f["check"] == "numbers.disagree" for f in editors_read(plan, editorial, {}))
    body.primitives[-1] = primitive("label", "40 briefs · 164 min")
    assert not any(f["check"] == "numbers.disagree" for f in editors_read(plan, editorial, {}))


def test_cut_short_preview_and_complete_short_story_preserved() -> None:
    from app.curated.contracts.editorial import Feature
    from app.curated.contracts.facts import BodyBlock, ItemFacts

    feature = Feature.model_construct(item_id="a", mode="preview")
    editorial = EditorialPlan.model_construct(
        desks=[], label="Weekend", lead=None, features=[feature]
    )
    text = " ".join(["word"] * 70) + "."
    facts = {
        "a": ItemFacts.model_construct(
            body=[BodyBlock.model_construct(kind="paragraph", text=text, items=[])]
        )
    }
    run = primitive("body", " ".join(["word"] * 20), "a").model_copy(update={"group_id": "body:0"})
    page = Page.model_construct(n=1, role="body", section="", primitives=[run])
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(f["check"] == "cut.bad" for f in editors_read(plan, editorial, facts))
    facts["a"] = ItemFacts.model_construct(
        body=[BodyBlock.model_construct(kind="paragraph", text=" ".join(["word"] * 20), items=[])]
    )
    assert not any(f["check"] == "cut.bad" for f in editors_read(plan, editorial, facts))


def test_clean_paper_has_no_fault_findings() -> None:
    from app.curated.contracts.editorial import DeskPlan

    desk = DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=["a"])
    editorial = EditorialPlan.model_construct(desks=[desk], label="Weekend", lead="a")
    pages = [
        Page.model_construct(
            n=1,
            role="cover",
            section="cover",
            primitives=[
                primitive("label", "SIXTY MINUTES FOR A READER"),
                primitive("title", "Library opens", "a"),
            ],
        ),
        Page.model_construct(
            n=2,
            role="contents",
            section="contents",
            primitives=[
                primitive("label", "1"),
                primitive("heading", "News"),
                primitive("label", "1 brief · 30 min"),
                primitive("label", "3"),
                primitive("label", "News"),
                primitive("label", "30 min of the sitting"),
            ],
        ),
        Page.model_construct(
            n=3,
            role="body",
            section="briefing",
            primitives=[
                primitive("label", "News"),
                primitive("title", "Library opens", "a"),
                primitive("folio", "THE DAILY TEA"),
                primitive("folio", "3"),
                primitive("folio", "NEWS"),
            ],
        ),
    ]
    findings = editors_read(PagePlan.model_construct(frame_id="a4", pages=pages), editorial, {})
    assert [f for f in findings if not f["check"].startswith("gap.")] == []
    assert [f["check"] for f in findings] == ["gap.sitting"]


def test_doubled_byline_and_preserve() -> None:
    assert any(
        f["detail_code"] == "doubled_byline"
        for f in check(primitive("credit", "By Jane Doe By Jane Doe"))
    )
    assert not any(
        f["detail_code"] == "doubled_byline"
        for f in check(primitive("credit", "By Jane Doe and Jane Roe"))
    )


def test_desk_front_requires_head_once() -> None:
    from app.curated.contracts.editorial import DeskPlan

    desk = DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=["a"])
    editorial = EditorialPlan.model_construct(desks=[desk], label="Weekend", lead="a")
    page = Page.model_construct(
        n=1, role="body", section="lead", primitives=[primitive("title", "Article", "a")]
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(f["check"] == "furniture.desk_head" for f in editors_read(plan, editorial, {}))
    page.primitives.insert(0, primitive("label", "News"))
    assert not any(f["check"] == "furniture.desk_head" for f in editors_read(plan, editorial, {}))


def _source_read(
    primitives: list[Primitive],
    *,
    source_id: str,
    source_name: str,
    source_name_kind: str | None = None,
) -> list[dict]:
    from app.curated.contracts.facts import ItemFacts

    page = Page.model_construct(n=1, role="body", section="", primitives=primitives)
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    facts = {
        "a": ItemFacts.model_construct(
            source_id=source_id, source_name=source_name, source_name_kind=source_name_kind
        )
    }
    return [
        f
        for f in editors_read(plan, editorial, facts)
        if f["check"] == "furniture.source_slug"
    ]


def test_owner_label_printed_as_source_line() -> None:
    for role in ("credit", "label"):
        findings = _source_read(
            [primitive(role, "hnrss", "a")],
            source_id="src-hnrss",
            source_name="hnrss",
        )
        assert [(f["detail_code"], f["params"]["source_id"]) for f in findings] == [
            ("owner_label_printed", "src-hnrss")
        ]


def test_platform_prefixed_owner_label_printed() -> None:
    findings = _source_read(
        [primitive("label", "youtube   BBCNEWS", "a")],
        source_id="src-YouTube BBCNews",
        source_name="YouTube BBCNews",
    )
    assert [(f["detail_code"], f["params"]["source_id"]) for f in findings] == [
        ("owner_label_printed", "src-YouTube BBCNews")
    ]


def test_stated_name_is_not_an_owner_label() -> None:
    assert (
        _source_read(
            [primitive("label", "BBC News", "a")],
            source_id="src-bbcnews",
            source_name="BBC News",
            source_name_kind="stated",
        )
        == []
    )


def test_literal_domain_is_not_an_owner_label() -> None:
    assert (
        _source_read(
            [primitive("label", "example.com", "a")],
            source_id="src-examplecom",
            source_name="example.com",
            source_name_kind="domain",
        )
        == []
    )


def test_label_word_inside_headline_is_not_a_source_line() -> None:
    assert (
        _source_read(
            [
                primitive("title", "Feeds help readers follow many newspapers", "a"),
                primitive("body", "The feeds arrived before dawn.", "a"),
            ],
            source_id="src-feeds",
            source_name="feeds",
        )
        == []
    )


def test_preview_midword_and_complete_boundary() -> None:
    from app.curated.contracts.editorial import Feature
    from app.curated.contracts.facts import BodyBlock, ItemFacts

    editorial = EditorialPlan.model_construct(
        desks=[],
        label="Weekend",
        lead=None,
        features=[Feature.model_construct(item_id="a", mode="preview")],
    )
    prefix = " ".join(["word"] * 60) + " alphab"
    body = BodyBlock.model_construct(kind="paragraph", text=prefix + "et more words.", items=[])
    fact = ItemFacts.model_construct(body=[body])
    run = primitive("body", prefix, "a").model_copy(update={"kind": "paragraph", "block_index": 0})
    page = Page.model_construct(n=1, role="body", section="", primitives=[run])
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(f["detail_code"] == "mid_word" for f in editors_read(plan, editorial, {"a": fact}))
    page.primitives[0] = primitive("body", prefix + "et", "a").model_copy(
        update={"kind": "paragraph", "block_index": 0}
    )
    assert not any(
        f["detail_code"] == "mid_word" for f in editors_read(plan, editorial, {"a": fact})
    )


def test_preview_colon_and_structured_blocks() -> None:
    from app.curated.contracts.editorial import Feature
    from app.curated.contracts.facts import BodyBlock, ItemFacts

    editorial = EditorialPlan.model_construct(
        desks=[],
        label="Weekend",
        lead=None,
        features=[Feature.model_construct(item_id="a", mode="preview")],
    )
    prefix = " ".join(["word"] * 61) + ":"
    for kind in ("paragraph", "quote", "code", "list"):
        block = BodyBlock.model_construct(kind=kind, text=prefix + " continued.", items=[])
        fact = ItemFacts.model_construct(body=[block])
        run = primitive("body", prefix, "a").model_copy(update={"kind": kind, "block_index": 0})
        page = Page.model_construct(n=1, role="body", section="", primitives=[run])
        plan = PagePlan.model_construct(frame_id="a4", pages=[page])
        findings = editors_read(plan, editorial, {"a": fact})
        assert any(f["detail_code"] == "ends_after_colon" for f in findings)
        assert any(f["detail_code"] == "ends_inside_block" for f in findings) == (
            kind != "paragraph"
        )


def test_folio_wrong_desk_not_only_wrong_preset() -> None:
    from app.curated.contracts.editorial import DeskPlan

    desk = DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=["a"])
    editorial = EditorialPlan.model_construct(desks=[desk], label="Weekend", lead=None)
    page = Page.model_construct(
        n=1,
        role="body",
        section="lead",
        primitives=[
            primitive("label", "News"),
            primitive("title", "Article", "a"),
            primitive("folio", "THE DAILY TEA"),
            primitive("folio", "1"),
            primitive("folio", "SPORTS"),
        ],
    )
    plan = PagePlan.model_construct(frame_id="a4", pages=[page])
    assert any(
        f["check"] == "furniture.folio_not_section" for f in editors_read(plan, editorial, {})
    )


def test_cli_records_refusals_and_coverage_without_local_rubric(tmp_path, monkeypatch) -> None:
    import json
    import sys

    from app.curated import flow
    from app.curated.dev import review
    from app.curated.dev.editors_read import main

    class EditorialStub:
        def model_dump(self, *, mode):
            return {}

    monkeypatch.setattr(review, "ROOT", tmp_path)
    monkeypatch.setattr(review, "CORPUS", tmp_path / "absent")
    monkeypatch.setattr(review, "REFETCHED", tmp_path / "absent")
    monkeypatch.setattr(review, "MEASURED", tmp_path / "absent")
    monkeypatch.setattr(review, "real_day_plans", lambda: [("day", EditorialStub(), [])])
    monkeypatch.setattr(review, "_frame_bundle", lambda *args: {"plan": None})
    monkeypatch.setattr(flow, "cuts_for", lambda style: {})
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["editors_read", "--out", str(out)])
    main()
    coverage = json.loads((out / "coverage.json").read_text())
    assert coverage["expected"] == 4
    assert not coverage["missing"]
    assert coverage["refusals"] == 4
    assert not coverage["composition_complete_and_matching_fingerprint"]
    findings = json.loads((out / "findings.json").read_text())
    assert sum(f["check"] == "compose.refused" for f in findings) == 4
    assert any(f["check"] == "gap.coverage" for f in findings)
    assert (out / "rubric.md").is_file()


def test_desk_head_on_mixed_page_is_checked_at_first_appearance() -> None:
    from app.curated.contracts.editorial import DeskPlan

    desks = [
        DeskPlan.model_construct(desk_id="news", name="News", format="briefing", item_ids=["a"]),
        DeskPlan.model_construct(desk_id="watch", name="Watching", format="digest", item_ids=["b"]),
    ]
    editorial = EditorialPlan.model_construct(desks=desks, label="Weekend", lead=None)
    pages = [
        Page.model_construct(
            n=1,
            role="body",
            section="mixed",
            primitives=[
                primitive("label", "News"),
                primitive("body", "First.", "a"),
                primitive("body", "Second.", "b"),
            ],
        ),
        Page.model_construct(
            n=2, role="body", section="", primitives=[primitive("body", "Continues.", "b")]
        ),
    ]
    findings = editors_read(PagePlan.model_construct(frame_id="a4", pages=pages), editorial, {})
    missing = [f for f in findings if f["check"] == "furniture.desk_head"]
    assert (
        len(missing) == 1 and missing[0]["page"] == 1 and missing[0]["params"]["desk_id"] == "watch"
    )


def test_unattributed_printed_title_is_reported_as_gap() -> None:
    editorial = EditorialPlan.model_construct(desks=[], label="Weekend", lead=None)
    page = Page.model_construct(
        n=1, role="body", section="lead", primitives=[primitive("title", "Some headline")]
    )
    findings = editors_read(PagePlan.model_construct(frame_id="a4", pages=[page]), editorial, {})
    assert any(f["check"] == "gap.item_identity" for f in findings)


def test_briefing_row_is_not_a_cut_preview() -> None:
    from app.curated.contracts.editorial import Feature
    from app.curated.contracts.facts import BodyBlock, ItemFacts

    editorial = EditorialPlan.model_construct(
        desks=[],
        label="Weekend",
        lead=None,
        features=[Feature.model_construct(item_id="a", mode="preview")],
    )
    fact = ItemFacts.model_construct(
        body=[BodyBlock.model_construct(kind="paragraph", text="word " * 100, items=[])]
    )
    row = primitive("body", "A brief summary.", "a").model_copy(
        update={"group_id": "rundown:desk:news:a"}
    )
    page = Page.model_construct(n=1, role="body", section="briefing", primitives=[row])
    findings = editors_read(
        PagePlan.model_construct(frame_id="a4", pages=[page]), editorial, {"a": fact}
    )
    assert not any(f["check"] == "cut.bad" for f in findings)
