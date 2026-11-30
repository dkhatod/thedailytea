"""Names for the break rules now stated by `contracts.breaks`.

The builder, editor, flow and tests keep importing from here; the scoring itself is
one pure contract so no layer has to reach the facts layer to state a legal cut
(ADR-0088 amendment 10 §3).
"""

from app.curated.contracts.breaks import (
    MIN_WORDS_BEFORE as MIN_WORDS_BEFORE,
)
from app.curated.contracts.breaks import (
    SCORE_TOPIC_SHIFT as SCORE_TOPIC_SHIFT,
)
from app.curated.contracts.breaks import (
    Break as Break,
)
from app.curated.contracts.breaks import (
    BreakReason as BreakReason,
)
from app.curated.contracts.breaks import (
    state_breaks as state_breaks,
)
