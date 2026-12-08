"""Source extraction can repeat an article's opening as two adjacent blocks."""

from app.curated.facts.body import cleaned

PARAGRAPH = (
    "Investors obeyed a gag order on the proposed merger, opting instead to ask "
    "softball questions about robotaxis and post-scarcity utopias."
)


def _paragraph(text: str) -> dict[str, str]:
    return {"kind": "paragraph", "text": text}


def test_adjacent_long_duplicate_is_removed_and_stated() -> None:
    body = cleaned([_paragraph(PARAGRAPH), _paragraph(PARAGRAPH)])
    assert [block.text for block in body.blocks] == [PARAGRAPH]
    assert ("duplicate_paragraph", PARAGRAPH) in body.edits


def test_refrains_and_separated_repeats_are_preserved() -> None:
    body = cleaned(
        [
            _paragraph("Never again."),
            _paragraph("Never again."),
            _paragraph(PARAGRAPH),
            _paragraph("A different paragraph."),
            _paragraph(PARAGRAPH),
        ]
    )
    assert [block.text for block in body.blocks] == [
        "Never again.",
        "Never again.",
        PARAGRAPH,
        "A different paragraph.",
        PARAGRAPH,
    ]
