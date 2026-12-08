"""Whether a whole paragraph is the page's pointer to the rest of the story."""

from __future__ import annotations

import re

from .chrome_vocab import POINTER_LABELS

# --- the page's pointer to the rest of the story -------------------------------------
#
# A feed that carries only a teaser prints its last line as the page's own instruction to
# leave: "Read the full story at The Verge." It is a whole paragraph of one sentence, so
# the excising cut (`chrome_cut._page_sentence`) never examined it -- that cut needs a
# second sentence to have something left. 11 paragraphs a day printed it on each of the
# four measured nights (BRIEF-FX2 §1), always the same shape.

#: The longest a page's pointer can be. A pointer names where the story continues; it does
#: not argue. The measured shape is 7 words.
POINTER_MAX_WORDS = 16

#: A determiner opens a description, never an instruction: "The full story is long" is the
#: writer describing, "Read the full story" is the page pointing.
_DETERMINERS = frozenset({"the", "a", "an"})

#: The one word a page uses to point at its own link without naming it.
_LINK_PRONOUNS = frozenset({"here"})

#: The words a page puts between its pointer label and the name the story continues at: a
#: place, or the road to it ("read more at The Verge", "read more from Vox"). A
#: comparison ("read more than I had in years") is the writer's, so it opens nothing.
_DESTINATION_LEADS = frozenset({"at", "on", "in", "from", "via"})

#: Where one sentence stops: a full stop, a question mark or an exclamation mark before a
#: space or the end. A dot inside a word ("example.com") stops nothing.
_SENTENCE_STOP = re.compile(r"[.!?](?=\s|$)")


def pointer_line(text: str) -> bool:
    """Whether the whole paragraph is the page's instruction to read the story elsewhere.

    Four facts, and none of them names a site, an outlet or a phrase list of its own:

    - it prints **one sentence** and that sentence ends the paragraph: a second sentence is
      the article, and a colon says the content it introduces is still to come ("Read more
      about US intervention in Venezuela:" is a list's introduction, not the page's line);
    - it is **short** (`POINTER_MAX_WORDS`);
    - it opens with a **pointer label** (`chrome_vocab.POINTER_LABELS`, the one list a brief
      already trims a summary with), and that label opens with a verb;
    - the label is followed by a **destination**: a name, an address, or the word that points
      at the link, introduced by a word of place. "Read more books this year." is advice and
      stays.
    """
    flat = " ".join(text.split())
    words = flat.split()
    if not words or len(words) > POINTER_MAX_WORDS:
        return False
    if not flat.endswith((".", "!", "?")):
        return False
    if len(_SENTENCE_STOP.findall(flat)) != 1:
        return False
    low = flat.casefold()
    label = next((label for label in POINTER_LABELS if low.startswith(f"{label} ")), None)
    if label is None or label.split()[0] in _DETERMINERS:
        return False
    return _names_a_destination(flat[len(label) :])


def _names_a_destination(rest: str) -> bool:
    """Whether the words after a pointer label name where the story continues.

    A destination arrives through a word of place ("at The Verge", "on example.com") or
    is the pronoun that stands for the link ("here"). A comparison names nothing: "Read
    more than I had in years." is one sentence, short and capitalised, and every word of
    it is the writer's. A determiner closes no destination either ("Read more in the
    appendix."): the page points at a name, not at a description.
    """
    words = rest.split()
    if not words:
        return False
    lead = words[0].casefold().strip(".,;:!?\"'()[]")
    if lead in _LINK_PRONOUNS:
        return True
    if lead not in _DESTINATION_LEADS or len(words) < 2:
        return False
    tail = words[1:]
    if any("." in word.strip(".,;:!?\"'()[]") or "://" in word for word in tail):
        return True  # an address: "on example.com"
    return any(word[:1].isupper() for word in tail)  # a name: "at The Verge"
