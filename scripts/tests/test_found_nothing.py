"""The sentence an empty result prints, and the sha that makes it evidence.

The class: a tool that prints nothing and exits 0 reads exactly like a tool that did not run
(`recon/traps.md`, 14 December 2026). One owner for the wording, so the next reader copies no
second phrasing of it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from found_nothing import found_nothing, head_sha  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_sentence_names_the_search_and_the_sha() -> None:
    """What was searched, and the tree it was searched at: a reader can act on both."""
    assert found_nothing("page 999 of day-1", sha="db5085eb") == (
        "found nothing (searched page 999 of day-1, at db5085eb)"
    )


def test_the_sha_is_this_tree_s_when_the_caller_gives_none() -> None:
    """The default is measured, not a placeholder: a sentence with no sha proves nothing."""
    assert re.fullmatch(r"[0-9a-f]{7,40}", head_sha()), head_sha()
