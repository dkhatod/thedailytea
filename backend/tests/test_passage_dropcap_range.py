"""Stored-index range verification for a chrome-heavy drop-cap passage."""

from __future__ import annotations

import pytest

from app.core.highlights import HighlightRangeError
from app.repositories.highlight_marks import verify_range

OPENING = "The lighthouse keeper logged the tide at dawn before the ferry left the harbour."


def _payload() -> dict:
    return {
        "body": [
            {"kind": "paragraph", "text": "Loading comments... Prev story Most Read"},
            {"kind": "paragraph", "text": "Sign in to see your notifications."},
            {"kind": "paragraph", "text": OPENING + " The keeper logged it."},
            {"kind": "paragraph", "text": "Most Read"},
        ]
    }


def test_the_dropcap_passage_is_kept_by_its_stored_index_not_facts_index() -> None:
    payload = _payload()
    quote = payload["body"][2]["text"][: len(OPENING)]
    verify_range(payload, 2, 0, len(quote), quote)
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 0, 0, len(quote), quote)
    with pytest.raises(HighlightRangeError):
        verify_range(payload, 2, 0, len(quote), quote + " WRONG")
