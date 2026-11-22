"""A briefing row's one line: the source's own words, cut at a sentence end, never chrome.

The sections paper prints a briefing row as title, one line, source (`docs/mockups`,
desks.html). At HEAD `ItemFacts` had no such field (`grep -c "brief"
backend/app/curated/contracts/facts.py` at HEAD is 0), so every case here fails on HEAD by
construction; the mechanism was written first in this round.

The corpus cases below are the real summaries and openings of the private days.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.facts import build_facts
from app.curated.facts.body import cleaned
from app.curated.facts.body_summary import BRIEF_LABELS, BRIEF_MAX_CHARS, brief
from app.curated.facts.types import StoredVersion

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "harness-local" / "corpus" / "real"

TITLE = "Jensen Huang allies build a \"war room\" to get him back at Nvidia"
OPENING = (
    "Jensen Huang is considering a comeback as Nvidia\u2019s chief executive, as allies in "
    "Silicon Valley pressure the company\u2019s board to reinstate him days after the tech "
    "executive resigned over reports he had affairs with a suspected Chinese spy and a "
    "subordinate."
)


def paragraphs(*texts: str) -> list:
    return cleaned([{"kind": "paragraph", "text": text} for text in texts]).blocks


def test_the_sources_own_summary_is_the_line() -> None:
    assert brief("Nvidia's board meets on Monday.", TITLE, paragraphs(OPENING)) == (
        "Nvidia's board meets on Monday."
    )


def test_with_no_summary_the_first_real_paragraph_is_the_line() -> None:
    line = brief("", TITLE, paragraphs(OPENING))
    assert line is not None
    assert line.startswith("Jensen Huang is considering a comeback")


def test_a_summary_that_repeats_the_title_is_not_a_line() -> None:
    assert brief(TITLE, TITLE, paragraphs(OPENING)) is not None
    line = brief(f"{TITLE}. The rest of it.", TITLE, paragraphs(OPENING))
    assert line is None or not line.casefold().startswith(TITLE.casefold()[:20])


def test_nothing_honest_is_no_line() -> None:
    assert brief("", TITLE, []) is None
    assert brief("Read more", TITLE, []) is None
    assert brief("Subscribe to our newsletter", TITLE, []) is None


@pytest.mark.parametrize("label", BRIEF_LABELS)
def test_a_wrapper_label_is_never_the_end_of_the_line(label: str) -> None:
    line = brief(f"The board met on Tuesday. {label}", TITLE, [])
    assert line == "The board met on Tuesday."


def test_the_line_ends_at_a_sentence_within_the_limit() -> None:
    """A line longer than the limit is cut at the last full stop it can hold."""
    first = "The board met on Tuesday and said nothing at all about the plan it had."
    second = (
        "Analysts expect the vote to slip to December, two people familiar with the "
        "schedule said. Some of them asked not to be named before the board meets."
    )
    line = brief(f"{first} {second}", "A title", [])
    assert line == first


def test_a_long_sentence_is_cut_at_a_word_end_with_an_ellipsis() -> None:
    long = " ".join(f"word{index}" for index in range(60))
    line = brief(long.strip(), "A title", [])
    assert line is not None
    assert len(line) <= BRIEF_MAX_CHARS
    assert line.endswith("\u2026")


def test_the_line_is_sanitised() -> None:
    line = brief("A \ufeffzero-width\u200b space&#8217;s test of the sanitiser.", "A title", [])
    assert line == "A zero-width space\u2019s test of the sanitiser."


def test_a_line_needs_five_words() -> None:
    """"Qwen4-Max", "Application" and "Where to Download" are labels, not a line."""
    assert brief("Qwen", "Qwen4-Max", []) is None
    assert brief("Where to Download", "A title", []) is None
    assert brief("How do we keep the feeling of powerlessness at bay?", "A title", []) is not None


# --- the property over every corpus day ------------------------------------------------


def _days() -> list[Path]:
    if not CORPUS.is_dir():
        return []
    return sorted(path for path in CORPUS.glob("*.json") if "refetched" not in path.name)


def _version(item: dict) -> StoredVersion:
    return StoredVersion(
        item_id=item["item_id"],
        version_id=item.get("version_id") or item["item_id"],
        source_id=item.get("source") or "corpus",
        plugin_id=item.get("plugin") or "rss",
        type=item.get("kind") or "article",
        payload=dict(item.get("payload") or {}),
        title=item.get("title"),
        url=item.get("url"),
    )


def _facts(path: Path) -> list:
    doc = json.loads(path.read_text())
    out = []
    for item in doc["items"]:
        if not (item.get("payload") or {}).get("body"):
            continue
        try:
            out.append(build_facts(_version(item)))
        except Exception:  # noqa: S112 - a source the builder refuses is another lane's
            continue
    return out


@pytest.mark.parametrize("path", _days(), ids=lambda path: path.stem)
def test_no_real_line_is_its_title_chrome_or_too_long(path: Path) -> None:
    from app.curated.facts.body import comparable_words

    for facts in _facts(path):
        line = facts.brief
        if line is None:
            continue
        assert len(line) <= BRIEF_MAX_CHARS, f"{path.stem}: {len(line)} chars"
        assert comparable_words(line) != comparable_words(facts.title), (
            f"{path.stem}: the title again"
        )
        assert not comparable_words(line).startswith(comparable_words(facts.title)), path.stem
        low = line.casefold()
        assert "\u00a9" not in low and "all rights reserved" not in low, path.stem
        assert "loading comments" not in low, path.stem
        for label in BRIEF_LABELS:
            assert not low.endswith(label), f"{path.stem}: {line}"
