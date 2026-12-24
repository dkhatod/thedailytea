"""Repeated pictures are the author's section breaks, from fact to printed ornament.

The red cases name the boundaries: all copies go (not just later ones), copies with content
between them are the author's marks and copies printed one after the other are one picture,
edge breaks collapse, a band is a break, cross-post furniture is not an author break, a lead
that is a repeated divider is no lead, a break at a divider outranks a subhead, and the flow
prints an accent ornament rather than a picture or an empty box.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.curated.contracts.body_edges import without_edge_dividers
from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.facts import BodyBlock
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.body import cleaned
from app.curated.facts.pictures import photo_key
from app.curated.flow.block_parts import Part
from app.curated.flow.book import cuts_for
from app.curated.flow.column_items import body_items
from app.curated.styles import load_style

A = "https://photos.test/section-a.jpg"
B = "https://photos.test/other-b.jpg"

STYLE = load_style()
CUTS = cuts_for(STYLE)


def image(url: str, width: int = 600, height: int = 400) -> dict[str, object]:
    return {"kind": "image", "url": url, "width": width, "height": height}


def para(text: str = "A sentence the author wrote about the subject.") -> dict[str, object]:
    return {"kind": "paragraph", "text": text}


def version(body: list[dict[str, object]], *, lead: str | None = None) -> StoredVersion:
    return StoredVersion(
        item_id="item-1",
        version_id="v-1",
        source_id="src-news",
        plugin_id="rss",
        type="article",
        payload={"body": body, "image": {"url": lead} if lead else None},
        title="An article",
        url="https://news.test/story",
        published_at=datetime(2026, 11, 16, tzinfo=UTC),
        outlet="news",
    )


def repeated_body() -> list[dict[str, object]]:
    return [para(), image(A), para(), image(A), para()]


def test_every_copy_becomes_a_content_free_divider() -> None:
    body = cleaned(repeated_body())
    assert [block.kind for block in body.blocks] == [
        "paragraph",
        "divider",
        "paragraph",
        "divider",
        "paragraph",
    ]
    assert all(
        block.text == "" and not block.items and block.picture is None
        for block in body.blocks
        if block.kind == "divider"
    )
    assert [kind for kind, _ in body.edits].count("author_divider") == 2
    assert [block.text for block in body.blocks if block.kind == "paragraph"] == [
        para()["text"],
        para()["text"],
        para()["text"],
    ]


def test_copies_separated_by_body_content_are_the_author_s_break() -> None:
    body = cleaned([para(), image(A), para(), image(A), para()])
    assert [block.kind for block in body.blocks] == [
        "paragraph",
        "divider",
        "paragraph",
        "divider",
        "paragraph",
    ]
    assert [kind for kind, _ in body.edits] == ["author_divider", "author_divider"]


def test_two_sizes_of_one_photograph_in_a_row_are_one_picture() -> None:
    """Adjacent copies are markup duplication, not the author's section break."""
    body = cleaned([para(), image(A, 640, 427), image(A, 1152, 648), para()])
    assert [block.kind for block in body.blocks] == ["paragraph", "image", "paragraph"]
    assert [kind for kind, _ in body.edits] == ["duplicate_picture"]
    assert body.blocks[1].picture is not None and body.blocks[1].picture.url == A


def test_a_lead_repeated_in_two_sizes_keeps_its_lead() -> None:
    facts = build_facts(version([para(), image(A), image(A), para()], lead=A))
    assert facts.picture is not None and facts.picture.url == A
    assert all(block.kind != "divider" for block in facts.body)
    assert [edit.kind for edit in facts.body_edits] == ["duplicate_picture", "duplicate_picture"]


def test_separated_marks_collapse_at_the_edges_but_duplicates_stay() -> None:
    body = cleaned([image(A), para(), image(A), image(B), image(B), para(), image(A)])
    assert [block.kind for block in body.blocks] == ["paragraph", "divider", "image", "paragraph"]
    assert [kind for kind, _ in body.edits].count("author_divider") == 3
    assert [kind for kind, _ in body.edits].count("duplicate_picture") == 1


def test_a_divider_band_is_an_author_break() -> None:
    body = cleaned([para(), image(B, 1503, 65), para()])
    assert [block.kind for block in body.blocks] == ["paragraph", "divider", "paragraph"]
    assert "author_divider" in [kind for kind, _ in body.edits]


def test_a_repeated_lead_leaves_no_lead_picture() -> None:
    facts = build_facts(version(repeated_body(), lead=A))
    assert facts.picture is None
    assert [block.kind for block in facts.body].count("divider") == 2
    assert [edit.kind for edit in facts.body_edits].count("author_divider") == 3
    assert not any(block.picture and block.picture.url == A for block in facts.body)


def test_a_lead_picture_repeated_once_keeps_its_lead() -> None:
    """The Substack hero printed again at the top of the body is a layout duplicate."""
    facts = build_facts(version([para(), image(A), para()], lead=A))
    assert facts.picture is not None and facts.picture.url == A
    assert all(block.kind != "divider" for block in facts.body)
    assert [(edit.kind, edit.text) for edit in facts.body_edits] == [("duplicate_picture", A)]


def test_a_lead_repeated_in_the_body_twice_is_a_divider() -> None:
    """Two body copies make the mark the author's, so the lead loses it."""
    facts = build_facts(version([para(), image(A), para(), image(A), para()], lead=A))
    assert facts.picture is None
    assert [block.kind for block in facts.body].count("divider") == 2
    assert [edit.kind for edit in facts.body_edits].count("author_divider") == 3


def test_cross_post_picture_is_removed_without_a_break() -> None:
    body = [para(), image(A), para()]
    kept = build_facts(version(body, lead=B))
    assert any(block.kind == "image" for block in kept.body)
    stripped = build_facts(version(body, lead=B), source_pictures={"src-news": {photo_key(A): 4}})
    assert [block.kind for block in stripped.body] == ["paragraph", "paragraph"]
    assert [
        (edit.kind, edit.text) for edit in stripped.body_edits if edit.kind == "source_furniture"
    ] == [("source_furniture", A)]
    assert stripped.picture is not None and stripped.picture.url == B
    no_lead = build_facts(
        version([para()], lead=A), source_pictures={"src-news": {photo_key(A): 4}}
    )
    assert no_lead.picture is None


def test_author_divider_outranks_a_subhead() -> None:
    long = " ".join(f"word{i}" for i in range(79)) + "."
    blocks = [
        BodyBlock(kind="paragraph", text=long, words=80),
        BodyBlock(kind="paragraph", text=long, words=80),
        BodyBlock(kind="divider"),
        BodyBlock(kind="paragraph", text=long, words=80),
        BodyBlock(kind="heading", text="A subhead", level=2),
        BodyBlock(kind="paragraph", text=long, words=80),
    ]
    breaks = state_breaks(blocks, words_per_minute=238)
    best = max(breaks, key=lambda found: found.score)
    assert best.after_block == 1
    assert "author_divider" in {reason.code for reason in best.reasons}
    assert all(
        "author_divider" not in {reason.code for reason in found.reasons}
        for found in breaks
        if found.after_block != 1
    )


def test_build_states_scored_breaks_with_real_reasons() -> None:
    long = " ".join(
        [
            "The committee met on Tuesday evening to weigh the harbour proposal, and the room "
            "filled with neighbours who had read the plan in the paper and come to say what "
            "they thought of it.",
            "Half of them spoke about the ferries, the timetables and the long wait at the pier "
            "on a wet morning, which nobody on the panel had costed.",
            "The chair answered that the budget allows for one berth this year and that a "
            "second would need a decision from the county, which sits again in March.",
            "Outside, the tide was coming in over the slipway, and the last speaker said the "
            "water will settle the argument before any of them do.",
        ]
    )
    # A synthetic `word0 word1 …` fixture is not neutral: `facts/body_text.py` strips a digit
    # welded to a lower-case word (`Pump1`), so ten numbered placeholders collapse into one
    # repeated token and the whole body reads as the page's furniture (gate 23).
    facts = build_facts(
        version(
            [
                {"kind": "paragraph", "text": long},
                image(A),
                {"kind": "paragraph", "text": long},
                image(A),
                {"kind": "paragraph", "text": long},
            ],
            lead=A,
        )
    )
    assert facts.breaks
    author = [
        break_
        for break_ in facts.breaks
        if any(reason.code == "author_divider" for reason in break_.reasons)
    ]
    assert author
    reason = next(reason for reason in author[0].reasons if reason.code == "author_divider")
    assert reason.params == {"copies": 2, "source": "src-news"}


def test_the_flow_prints_an_accent_ornament_not_a_picture() -> None:
    facts = build_facts(version([para(), image(A), para(), image(A), para()], lead=A))
    items = body_items(STYLE, facts, CUTS, 646)
    stars = [
        item
        for item in items
        if any(part.type == "text" and part.tone == "accent" for part in item.parts)
    ]
    assert len(stars) == 2
    for item in stars:
        parts = [part for part in item.parts if part.type == "text" and part.tone == "accent"]
        assert len(parts) == 3, "the asterism is three separate accent stars"
        assert all(all(line.text == "*" for line in part.lines) for part in parts)
        assert len({part.y_px for part in parts}) == 2, "two above, one below"
        top = [part for part in parts if part.y_px == min(p.y_px for p in parts)]
        low = [part for part in parts if part not in top]
        assert len(top) == 1 and len(low) == 2

        def centre(part: Part) -> float:
            return part.x_px + part.w_px / 2

        assert abs(sum(centre(part) for part in low) / 2 - centre(top[0])) <= 8
        assert abs(centre(top[0]) - 323) <= 8, "the ornament is centred in the column"
        assert item.kind == "box" and all(p.type != "picture" for p in item.parts)


def test_the_ornament_is_one_tight_glyph_group_with_one_line_of_air() -> None:
    """The owner's eye: a compact asterism, not two loose rows of stray marks.

    Geometry is measured on what the plan prints. One body line (24 px) bounds the three
    stars' whole box; their centres stand no more than one 12 px type step apart; and one
    baseline step of air surrounds the group on both sides.
    """
    facts = build_facts(version([para(), image(A), para(), image(A), para()], lead=A))
    items = body_items(STYLE, facts, CUTS, 646)
    stars = [
        (index, item)
        for index, item in enumerate(items)
        if any(part.type == "text" and part.tone == "accent" for part in item.parts)
    ]
    assert len(stars) == 2
    for index, item in stars:
        parts = [part for part in item.parts if part.type == "text" and part.tone == "accent"]
        top = min(part.y_px for part in parts)
        bottom = max(part.y_px + part.height_px for part in parts)
        assert bottom - top <= STYLE.types["body"].line_px, "one line holds all three stars"
        centres = sorted({round(part.y_px + part.height_px / 2) for part in parts})
        assert len(centres) == 2
        assert centres[1] - centres[0] <= 12, "cap-height apart, not a blank line apart"
        assert index > 0 and index + 1 < len(items)
        before, after = items[index - 1], items[index + 1]
        assert before.kind == after.kind == "gap"
        # Re-pinned by the token sheet (D5): the air around an ornament is the FRAME's line
        # (24, the grid's spacing unit), not the body's leading, which grew to 27 with the
        # sheet's 18/27 body. A divider's air is page air, not a line of prose.
        assert before.height_px == after.height_px == STYLE.frames[0].line_px


def test_style_maps_every_body_kind() -> None:
    assert "divider" in STYLE.body_blocks
    assert STYLE.body_blocks["divider"] in STYLE.blocks


@pytest.mark.parametrize("at", ["first", "last"])
def test_no_divider_at_a_column_edge(at: str) -> None:
    marks = [image(A), para(), image(A)]
    raw = [*marks, para(), para()] if at == "first" else [para(), para(), *marks]
    kinds = [block.kind for block in cleaned(raw).blocks]
    assert kinds[0] != "divider" and kinds[-1] != "divider"


def test_flow_refuses_a_divider_facts_should_have_collapsed() -> None:
    facts = build_facts(version([para(), para()]))
    bad = facts.model_copy(update={"body": [BodyBlock(kind="divider"), *facts.body]})
    with pytest.raises(AssertionError, match="edge dividers"):
        body_items(STYLE, bad, CUTS, 646)


def test_the_contract_helper_drops_edge_breaks_and_merges_a_run() -> None:
    """The one edge rule, on the layer both the facts and the flow may read.

    `contracts.blocks.without_edge_dividers` is what `facts.body.cleaned` now calls and what
    the page end calls on a derived tail (flow may not import facts, pyproject's import-linter
    contract): dropped at either edge, one break per run, `divider_copies` carrying the count.
    """
    blocks = [
        BodyBlock(kind="divider", divider_copies=2),
        BodyBlock(kind="paragraph", text="One."),
        BodyBlock(kind="divider", divider_copies=1),
        BodyBlock(kind="divider", divider_copies=3),
        BodyBlock(kind="paragraph", text="Two."),
        BodyBlock(kind="divider", divider_copies=1),
    ]
    kept = without_edge_dividers(blocks)
    assert [block.kind for block in kept] == ["paragraph", "divider", "paragraph"]
    assert kept[1].divider_copies == 4
