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


CLOSING = (
    "There\u2019s a reason why Amazon executives are so document-obsessed; "
    "a glossy PowerPoint can hide a multitude of sins."
)
PULL_QUOTE = "A glossy PowerPoint can hide a multitude of sins"


def test_adjacent_closing_clause_repeat_is_removed_and_stated() -> None:
    body = cleaned([_paragraph(CLOSING), _paragraph(PULL_QUOTE)])
    assert [block.text for block in body.blocks] == [CLOSING]
    assert ("duplicate_paragraph", PULL_QUOTE) in body.edits


def test_a_quote_block_repeating_the_closing_clause_is_preserved() -> None:
    body = cleaned(
        [
            _paragraph(CLOSING),
            {"kind": "quote", "text": PULL_QUOTE},
        ]
    )
    assert [(block.kind, block.text) for block in body.blocks] == [
        ("paragraph", CLOSING),
        ("quote", PULL_QUOTE),
    ]


def test_short_and_separated_clause_repeats_are_preserved() -> None:
    body = cleaned(
        [
            _paragraph(
                "There\u2019s a reason why executives are document-obsessed; "
                "a glossy deck hides sins."
            ),
            _paragraph("A glossy deck hides sins."),
            _paragraph(CLOSING),
            _paragraph("A different paragraph."),
            _paragraph(PULL_QUOTE),
        ]
    )
    assert [block.text for block in body.blocks] == [
        "There\u2019s a reason why executives are document-obsessed; a glossy deck hides sins.",
        "A glossy deck hides sins.",
        CLOSING,
        "A different paragraph.",
        PULL_QUOTE,
    ]
