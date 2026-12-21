"""Golden snapshot of the curated corpus day's placements (pure path).

The differential oracle proves expectations *relative* to each other: the
planned page plans and the stored-record derivations of the same compose
must agree. That makes it structurally blind to compose-level drift — if
the engine moves a story to another page, renumbers it, or drops a
feature, both sides of the oracle move together and it still passes.

This test pins the *absolute* compose semantics instead: one sorted line
per placement of the ``days-reading`` corpus day through the pure
``compose_plans`` path (``a4#1 role=cover section=cover items=... feats=...``),
compared against a checked-in syrupy golden. Any placement drift — page,
role, section, item order, or feats — fails here with a one-line diff,
even when every relative diff is green. It is the complement of the
oracle, not a replacement: the oracle still proves planned == stored.

Updating the golden (deliberate, reviewed, never automatic):

    uv run pytest backend/tests/test_curated_corpus_snapshot.py --snapshot-update

then review the golden diff line by line and commit the test and the
golden together. NEVER add ``--snapshot-update`` to make/CI targets —
a golden that rewrites itself in CI can never fail, which defeats the
pin. A plain run (no flag) only ever reads the golden.

Scope exclusions, by design: the Pg path (the oracle's ``slow`` tests own
planned-vs-materialized equality through Postgres), the legacy layout
engine (a different composer with its own tests), and floats/display
(measured rendering and critic badness — not placement decisions, and a
float in a golden would flake on legitimate measurement noise).
"""

from __future__ import annotations

import uuid

from syrupy.assertion import SnapshotAssertion
from syrupy.extensions.json import JSONSnapshotExtension

from app.curated.styles import load_style
from app.services.curated_compose import compose_plans, stored_plans
from tests.curated_fixture import EDITIONS, curated_placements, load_editions, load_facts


def test_corpus_day_placements_snapshot(snapshot: SnapshotAssertion) -> None:
    """One corpus day's placements, pinned absolutely (see module docstring)."""
    # Same derivation as the oracle's corpus test: fixture version ids are
    # mockup strings, remapped deterministically (uuid5) because the stored
    # derivation parses UUID version ids; item ids are untouched.
    facts = {
        item_id: item.model_copy(
            update={"version_id": str(uuid.uuid5(uuid.NAMESPACE_URL, str(item.version_id)))}
        )
        for item_id, item in load_facts().items()
    }
    editions = {edition.edition_id: edition for edition in load_editions()}
    edition = editions[EDITIONS["reading"]]
    plans = compose_plans(style=load_style(), editorial=edition, facts=facts)
    placements = curated_placements(stored_plans(plans))
    lines = sorted(
        f"{frame}#{n} role={role} section={section or '-'} "
        f"items={','.join(items) or '-'} feats={','.join(feats) or '-'}"
        for frame, n, role, section, items, feats in placements
    )
    assert lines, "corpus day must print something"
    assert lines == snapshot.use_extension(JSONSnapshotExtension)
