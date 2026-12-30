"""Even ledger spill pagination for a desk's remainder.

A desk whose ledger form prints its remaining stories over several pages splits the rows
evenly across those pages so the last page is never left with one stranded story.
"""

from __future__ import annotations

from functools import partial

from app.curated.contracts.desk_records import DeskRecord, RoomSpec
from app.curated.contracts.editorial import DeskPlan

from .section_types import Built


def seat_ledger_spill(
    state: Built, desk: DeskPlan, ids: list[str], record: DeskRecord | None
) -> list[str]:
    """Print the desk's remaining stories on balanced ledger pages and return what is left."""
    from .desk_pages import SECTION_PROCEDURES, form_capacity, form_section
    from .room_support import weight_of

    ledger = (
        next(
            (
                one
                for one in (record.compositions or ())
                if one.form == "room" and getattr(one.spec(), "mode", None) == "ledger"
            ),
            None,
        )
        if record is not None
        else None
    )
    while ids and ledger is not None and ledger.spec() is not None:
        spec = ledger.spec()
        if not isinstance(spec, RoomSpec):
            break
        adapter = SECTION_PROCEDURES.get(ledger.form) or partial(form_section, form=ledger.form)
        ordered = sorted(
            ids,
            key=lambda one: -weight_of(state.facts[one], spec.weight) if one in state.facts else 0,
        )
        cap = form_capacity(state, desk, ordered, spec, form=ledger.form)
        chunk = ordered
        if cap > 0 and len(ordered) > cap:
            pages = -(-len(ordered) // cap)
            size = -(-len(ordered) // pages)
            chunk = ordered[:size]
        seated_before = [one for one in desk.item_ids if one not in ordered]
        desk_for_chunk = desk.model_copy(update={"item_ids": [*seated_before, *chunk]})
        if ledger.form == "room":
            from .desk_pages import form_section

            taken = form_section(
                state, desk_for_chunk, chunk, spec, form=ledger.form, ledger_total=len(ordered)
            )
        else:
            taken = adapter(state, desk_for_chunk, chunk, spec)
        seated = {taken} if isinstance(taken, str) else set(taken)
        remaining = [one for one in ids if one not in seated]
        if len(remaining) == len(ids):
            break
        ids = remaining
    return ids
