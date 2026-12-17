"""The tail of `explain_provenance.PROVENANCE`: the verify-* family and the wall verbs.

Split out when `explain_provenance.py` reached 699 of its 700-line ceiling with no room for the
next make target's row: a lane that adds a target owes a provenance row in the same commit, and a
table that cannot gain a row without a refactor is the wrong shape. `explain_provenance.py` splices
this tuple into `PROVENANCE`, so every reader still sees one table and every row keeps its declared
numbers where `scripts/tests/test_explain_provenance.py` re-derives the two a tree can be asked
about.
"""

from __future__ import annotations

from explain_provenance_row import Provenance  # pyrefly: ignore[missing-import]

#: Rows spliced into `explain_provenance.PROVENANCE` in place of their former home.
LANE_PROVENANCE: tuple[Provenance, ...] = (
    Provenance("verify-fast", "receipt + lake run row", 4, "ci:verify.yml"),
    Provenance("verify-full", "receipt + lake run row", 2, "ci:nightly.yml"),
    Provenance("verify-static", "receipt", 2, "gate:verify-fast"),
    Provenance("verify-static-changed", "none", 2, "manual"),
    Provenance(
        "verify-static-delta",
        "none",
        2,
        "manual",
        question="which lint and type findings did I add?",
        call="BASE=HEAD~3",
    ),
    Provenance("verify-tally", "none", 1, "manual"),
    Provenance("visibility-ingest", "the visibility lake", 1, "manual"),
    Provenance("visibility-report", "none", 0, "manual"),
    Provenance(
        "vocabulary",
        "none",
        1,
        "gate:selftest",
        declared="`make verify-static` runs the *script* (Makefile::verify-static) rather than the "
        "target; the [[instrument]] row runs `make vocabulary`, so selftest is its invoker",
    ),
    Provenance("view", "none", 1, "gate:selftest"),
    Provenance(
        "walls-refresh",
        "the certificate file `scripts/tip_stamps.json` and the measured seconds beside it",
        0,
        "manual",
        declared="the code that names this command is `scripts/tip_audit.py` (the refusal it "
        "prints) and `scripts/tip_stamps.py` (the verb itself); both are their own modules and so "
        "count zero readers by this table's rule -- the lane whose `STALE` red printed it is the "
        "reader, and the deletion queue is right to ask. It is not a candidate for retirement: "
        "deleting it leaves `certs()` pointing at a four-step recipe no lane retypes under "
        "pressure, and `--record` alone certifies walls nobody read",
    ),
    Provenance("warm-compose", "none", 2, "gate:verify-fast"),
)
