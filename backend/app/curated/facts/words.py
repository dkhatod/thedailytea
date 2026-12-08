"""Word and minute names used by the facts builder.

The arithmetic itself is a contract: `contracts.minutes` owns the counters and the
house speed, and `contracts.breaks` owns the word count of one body block. Existing
callers keep their imports here.
"""

from __future__ import annotations

#: Re-exported contract names: one counter, one speed, one reading cap.
from app.curated.contracts.breaks import block_words as block_words
from app.curated.contracts.minutes import (
    MAX_READING_MINUTES as MAX_READING_MINUTES,
)
from app.curated.contracts.minutes import (
    READING_WORDS_PER_MINUTE as READING_WORDS_PER_MINUTE,
)
from app.curated.contracts.minutes import (
    count_words as count_words,
)
from app.curated.contracts.minutes import (
    reading_minutes as reading_minutes,
)

#: A stated duration longer than this is an extraction artefact, not a length.
MAX_STATED_MINUTES = 360


def stated_minutes(seconds: int | None) -> int | None:
    """A length the source states in seconds, in whole minutes, rounded up."""
    if seconds is None or seconds <= 0 or seconds > MAX_STATED_MINUTES * 60:
        return None
    return -(-seconds // 60)
