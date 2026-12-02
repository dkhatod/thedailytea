"""Cut the page's own words out of a paragraph, and keep the writer's.

A fetched page welds its furniture to the article. The Verge writes one `<div>` per
paragraph, with its digest line inside the same run ("…public trust.Posts from this author
will be added to your daily email digest and your homepage feed.Thirty minutes outside
Atlanta…"), and Ars welds a control bar in front of the writer's disclosure ("Learn more
Minimize to nav Mercedes-Benz provided flights from Washington, DC…"). The whole-paragraph
judgement (`body_chrome.page_chrome`) convicts such a block, and dropping it takes the
writer's sentences with it.

This module asks the same vocabulary of smaller pieces, and answers what to keep:

- **a link row** — the page's control bar after a sentence, or a page that is only the
  row (`chrome_vocab.row_span`);
- **an edge run** — the first or last two to sixteen words that are page controls, when a
  sentence follows or precedes them (`_edge_run`);
- **a sentence** — a whole sentence that is the page's or the publisher's plug, when the
  paragraph prints another sentence (`_page_sentence`);
- **the same sentence twice** — the page printed one sentence twice in a row (a caption and
  its copy); the writer wrote it once (`_doubled`).

Every rule needs the paragraph to keep a sentence: a block that is only furniture is the
whole-block judgement's, not this one's. What is cut is returned so the body can record it
with the edit kind it already has (`chrome`); the words that stay are never rewritten.
"""

from __future__ import annotations

import re

from .body_chrome import (
    FEED_CHROME_PHRASES,
    RIGHTS_MAX_WORDS,
    RIGHTS_PHRASES,
    RIGHTS_SIGN,
    SENTENCE_END,
    UI_PHRASE_LINE_WORDS,
    _label_run,
    _ui_phrase_line,
    page_chrome,
)
from .chrome_vocab import row_span
from .clean import install_line, promotion_kind
from .frame_signals import credit_only

#: The shortest run of words that is prose after an edge control has been cut.
MIN_PROSE_WORDS = 6

#: The longest edge run one cut may take: a control bar, not a paragraph.
CONTROL_RUN_WORDS = 16

#: The shortest sentence a source has to print twice for the second copy to be the page's.
DOUBLED_MIN_WORDS = 8

#: How many pieces one paragraph may lose before the result is furniture in prose's clothes.
MAX_CUTS = 8

#: A word a sentence does not begin with: the run cut before it was mid-sentence.
_CONTINUATION = frozenset(
    [
        "to",
        "and",
        "or",
        "but",
        "that",
        "which",
        "of",
        "for",
        "with",
        "in",
        "on",
        "at",
        "by",
        "from",
        "as",
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "you",
        "we",
        "our",
        "your",
        "his",
        "her",
        "their",
        "its",
        "they",
        "he",
        "she",
        "i",
        "my",
        "me",
        "us",
        "it",
        "this",
        "these",
        "those",
    ]
)

#: Where a sentence ends: a full stop, a question mark, an exclamation mark or an ellipsis.
_SENTENCE_END = re.compile(r"[.!?\u2026]+")

#: What a sentence may begin with: a space, a capital, a number or an opening quote. A full
#: stop inside an address ("https://apps.apple.com") is followed by none of them.
_SENTENCE_START = frozenset("\"'([\u2018\u201c")


def excise_chrome(text: str) -> tuple[str, str] | None:
    """The paragraph without the page's own words, and the words removed, or `None`.

    `None` when nothing was cut, or when nothing would be left: a block that is only the
    page's furniture stays whole for `body._removal`, which drops it with its own reason.
    """
    if not any(mark in text for mark in SENTENCE_END):
        return None  # a line with no sentence is not prose: it stays or goes whole
    if _whole_page_line(text):
        return None  # the page's plug or its terms: one line, and the whole-block rule's
    kept = " ".join(text.split())
    removed: list[str] = []
    for _ in range(MAX_CUTS):
        cut = _cut_once(kept)
        if cut is None:
            break
        kept, piece = cut
        removed.append(piece)
    if not removed or not _prose(kept):
        return None
    return kept, " ".join(removed)


def _whole_page_line(text: str) -> bool:
    """Whether the whole paragraph is one of the page's own lines, not prose around one."""
    return promotion_kind(text) is not None or install_line(text) or rights_line(text)


def _prose(text: str) -> bool:
    """Whether the words left are the writer's: a sentence, and not the page's own line.

    A paragraph that still prints the same run of words twice is the page's repetition,
    not the writer's prose: the cut must not rescue it into the paper.
    """
    return len(text.split()) >= MIN_PROSE_WORDS and not page_chrome(text) and not _repeats(text)


def _repeats(text: str) -> bool:
    """Whether a run of `DOUBLED_MIN_WORDS` words stands twice in the paragraph."""
    words = [_fold(word) for word in text.split()]
    seen: set[tuple[str, ...]] = set()
    for start in range(len(words) - DOUBLED_MIN_WORDS + 1):
        run = tuple(words[start : start + DOUBLED_MIN_WORDS])
        if run in seen:
            return True
        seen.add(run)
    return False


def _cut_once(text: str) -> tuple[str, str] | None:
    """One cut: a link row, an edge control run, a page sentence, or a doubled sentence."""
    return _link_row(text) or _edge_run(text) or _page_sentence(text) or _doubled(text)


def _link_row(text: str) -> tuple[str, str] | None:
    """The text without the link row it ends with, and that row.

    A paragraph may end in the page's own control bar after the writer's sentence
    (`… on your own server. Try the demo · Install · Docs · Website`). The row is the
    page's; the sentence is the writer's, and it stays. A paragraph that is only the row
    has no sentence to keep: `chrome_vocab.row_span` starts it at zero and this cut
    declines, leaving the whole block to `body_chrome.page_chrome`.
    """
    span = row_span(text)
    if span is None or span[0] == 0:
        return None
    start = span[0]
    return text[:start].rstrip(), text[start:]


def _edge_run(text: str) -> tuple[str, str] | None:
    """The text without a control bar welded to its head or tail, and the bar removed."""
    words = text.split()
    most = min(CONTROL_RUN_WORDS, len(words) - MIN_PROSE_WORDS)
    for count in range(most, 1, -1):
        head = " ".join(words[:count])
        if _control_run(head) and _opens_sentence(words[count]):
            return " ".join(words[count:]), head
    for count in range(most, 1, -1):
        tail = " ".join(words[-count:])
        if _control_run(tail) and _opens_sentence(tail.split()[0]):
            return " ".join(words[:-count]), tail
    return None


def _opens_sentence(word: str) -> bool:
    """Whether a word begins a new sentence or label: the cut is a weld, not mid-phrase.

    "Learn more Minimize to nav Mercedes-Benz provided flights" is a control welded to a
    sentence. "Posts from this author will be added to your daily email digest" is the same
    sentence cut in half, so the word after the run is lower case and the cut is refused.
    """
    if word.casefold() in _CONTINUATION:
        return False
    return word[:1].isupper() or word[:1].isdigit() or word[:1] in "\"'(\u2018\u201c"


def _control_run(piece: str) -> bool:
    """Whether a run of words is the page's control, never a sentence."""
    return control_run(piece)


def _page_sentence(text: str) -> tuple[str, str] | None:
    """The text without one of the page's own sentences, and that sentence.

    A credit is not one of them: it names the picture's maker, which is a fact about the
    picture and prints beside it (`frame_signals.credit_only`).
    """
    sentences = _sentences(text)
    if len(sentences) < 2:
        return None
    for index, sentence in enumerate(sentences):
        if _controlling(sentence) and not credit_only(sentence):
            return " ".join(sentences[:index] + sentences[index + 1 :]), sentence
    return None


def _doubled(text: str) -> tuple[str, str] | None:
    """The text without a whole sentence it printed a second time, and that copy.

    The page prints a figure's caption in the figure and again in the text, and an
    extractor can deliver both paragraphs as one block. Only a sentence of eight words or
    more counts, so a short refrain ("The road goes on.") is the writer's and stays.
    """
    sentences = _sentences(text)
    if len(sentences) < 2:
        return None
    seen: set[tuple[str, ...]] = set()
    for index, sentence in enumerate(sentences):
        key = _key(sentence)
        if len(key) >= DOUBLED_MIN_WORDS and key in seen:
            return " ".join(sentences[:index] + sentences[index + 1 :]), sentence
        seen.add(key)
    return None


def _key(sentence: str) -> tuple[str, ...]:
    return tuple(_fold(word) for word in sentence.split())


def _fold(word: str) -> str:
    """One word as the comparison reads it: case and edge punctuation do not count."""
    return word.casefold().strip(".,;:!?\u2019\u2018\"'()[]")


def _sentences(text: str) -> list[str]:
    """A paragraph's sentences, punctuation kept and empty pieces dropped.

    A welded sentence is split without its space ("…homepage feed.Thirty minutes"), and an
    address keeps its dots ("https://apps.apple.com"): a stop ends a sentence only where a
    sentence begins after it.
    """
    sentences: list[str] = []
    start = 0
    for found in _SENTENCE_END.finditer(text):
        end = found.end()
        if end < len(text) and not _begins(text[end]):
            continue
        piece = " ".join(text[start:end].split())
        if piece:
            sentences.append(piece)
        start = end
    tail = " ".join(text[start:].split())
    if tail:
        sentences.append(tail)
    return sentences


def _begins(char: str) -> bool:
    """Whether a character can begin a sentence."""
    return char.isspace() or char.isupper() or char.isdigit() or char in _SENTENCE_START


def _controlling(piece: str) -> bool:
    """Whether one piece is the page's words: a control run, a sentence or a plug."""
    return (
        control_run(piece)
        or page_sentence(piece)
        or promotion_kind(piece) is not None
        or install_line(piece)
    )


def control_run(text: str) -> bool:
    """Whether a short run of words is the page's control: its labels or its stock phrase.

    Narrower than `page_chrome` on purpose: a run welded in front of a sentence is judged
    by its own words, never by the paragraph's opening (`polluted`), because the writer's
    sentence follows it. This module cuts the run and keeps the sentence.
    """
    flat = " ".join(text.split())
    if not flat or flat.rstrip().endswith(SENTENCE_END):
        return False
    labels = _label_run(flat)
    phrase = len(flat.split()) <= UI_PHRASE_LINE_WORDS and _ui_phrase_line(flat, flat.casefold())
    return labels or phrase


def page_sentence(text: str) -> bool:
    """Whether one whole sentence is the page's own line rather than the writer's.

    The stock phrases a feed prints around an article and a rights line convict a sentence
    wherever it stands. A sentence is never convicted by the paragraph-opening rules: the
    writer's own words can open like a menu ("Share is broken") and are still a sentence.
    Neither is a sentence that reads like the page's pointer (`pointer_line`): that rule is
    the whole paragraph's, because the page prints its pointer as a line of its own, while
    a writer teases the reader *inside* a paragraph -- "Read more about both happenings in
    Prestige Junkie this week" is The Ankler's own sentence, and cutting it lost the
    writer's words on eight items of the 1 December night.
    """
    flat = " ".join(text.split())
    low = flat.casefold()
    if not flat:
        return False
    if any(phrase in low for phrase in FEED_CHROME_PHRASES):
        return True
    if any(phrase in low for phrase in RIGHTS_PHRASES):
        return True
    return RIGHTS_SIGN in low and len(flat.split()) <= RIGHTS_MAX_WORDS


def rights_line(text: str) -> bool:
    """Whether a whole paragraph is the site's rights and terms line (the third shape)."""
    low = " ".join(text.split()).casefold()
    if any(phrase in low for phrase in RIGHTS_PHRASES):
        return True
    return RIGHTS_SIGN in low and len(low.split()) <= RIGHTS_MAX_WORDS
