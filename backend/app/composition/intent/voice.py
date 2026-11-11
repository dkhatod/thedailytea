"""Which voice a day is set in, and the plan per shape (`TASK-DK0294`).

Two stances on disk carry a whole design as data; this is the pass that **selects** one. The
material decides, the reason names the evidence, and the sequence carries both, so a plan can say
"field-notes, because the day is one subject" instead of implying a single voice for every paper.

Separate from `pages.py` (which searches the roles) for the same reason the paginator is separate
from the sequence: *what to print today* and *in which voice* are two questions, and only the first
is a search. It also keeps `pages.py` inside its size budget.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from app.composition.intent.archetypes import candidate_roles
from app.composition.intent.pages import PageSequence, SequenceError, plan_sequence
from app.composition.intent.profile import MaterialProfile, profile_material
from app.composition.intent.terms import Reason
from app.composition.stance import STANCE_DIR, Stance, load_stance

#: The codes the choice of voice emits. A code not declared here is a test failure (the
#: vocabulary scan reads this tuple), and `stance.roles-refused` is a day no standing voice can
#: print — a refusal, not a fallback (`TASK-DK0294`).
VOICE_CODES: Final[tuple[str, ...]] = (
    "stance.many-sources",
    "stance.one-subject",
    "stance.roles-refused",
)

#: The voice whose plan is the reference for **what the day earns**. It is the widest on disk
#: (`[pages] allowed` front, reading, briefs, close), so the roles it finds are the roles the
#: material can fill; a narrower voice is eligible only if it may print all of them. One reference
#: by name, not a second copy of the archetype rules.
REFERENCE_VOICE: Final[str] = "broadside"


@dataclass(frozen=True)
class Choice:
    """One voice, and the reason that picked it."""

    stance: Stance
    reason: Reason


def standing_stances() -> tuple[Stance, ...]:
    """Every stance on disk, in name order: the closed set a choice may pick from."""
    return tuple(load_stance(path) for path in sorted(STANCE_DIR.glob("*.toml")))


def choose_stance(
    profiles: Mapping[str, MaterialProfile],
    *,
    catalogue: Sequence[Stance] | None = None,
) -> Choice:
    """Which voice this material is set in, decided by the material, with the evidence named.

    Two facts decide, and both are readings of the profile: how many items the day prints, and —
    through the reference voice — which roles the material earns. A day of one item is a notebook
    about one thing; a day of several is a broadside that has to hold them. A voice is eligible
    only if `[pages] allowed` covers every role the day earns and `refuses` names none of them: a
    stance that cannot print the day is the wrong stance for it, and that is recorded rather than
    worked around. Two voices on disk, so the choice is a choice (`TASK-DK0294`).
    """
    printable = [row for row in profiles.values() if row.refusal is None]
    items = len(printable)
    voices = tuple(catalogue) if catalogue is not None else standing_stances()
    by_name = {voice.name: voice for voice in voices}
    reference = by_name.get(REFERENCE_VOICE)
    if reference is None:
        raise SequenceError("no-stance", {"standing": sorted(by_name), "wanted": REFERENCE_VOICE})
    earned = sorted({page.role for page in plan_sequence(profiles, reference).pages})
    code = "stance.one-subject" if items < 2 else "stance.many-sources"
    wanted = "field-notes" if items < 2 else REFERENCE_VOICE
    order = [wanted, *[name for name in sorted(by_name) if name != wanted]]
    rejected: list[dict[str, Any]] = []
    for name in order:
        voice = by_name.get(name)
        if voice is None:
            continue
        allowed = set(candidate_roles(voice))
        missing = sorted(set(earned) - allowed)
        refused = sorted(set(earned) & set(voice.refuses))
        if missing or refused:
            rejected.append(
                {"stance": name, "code": "stance.roles-refused",
                 "missing": missing, "refuses": refused}
            )
            continue
        return Choice(
            voice,
            Reason(
                "stance",
                code,
                {
                    "items": items,
                    "words": sum(row.words for row in printable),
                    "roles": earned,
                    **({"rejected": rejected} if rejected else {}),
                },
            ),
        )
    raise SequenceError(
        "roles-refused",
        {"items": items, "roles": earned, "tried": order, "rejected": rejected},
    )


def plan_shapes(
    material: Mapping[str, Any],
    shapes: Sequence[str],
    *,
    stance: str | None = None,
) -> dict[str, PageSequence]:
    """One sequence per shape, or a failure that names the shape (Q94).

    **Per shape, never one reused.** Each format is cut in its own box, so each format gets its own
    call; a sequence planned once and handed to both is the index-handoff defect wearing a second
    coat. Two shapes whose material is the same plan the same sequence today, and the record says
    so by naming which call produced it (`geometry.reserve_from`) rather than by pretending the
    formats differ.

    `material` is read here rather than threaded in, because the profile is a reading of this
    material and a caller that passed one could pass a different one (Q85). The stance is a name
    so the plan can print whose economy its reserve came from.

    **A sequence that cannot be planned fails by name.** The `sequence=None` fallback in
    `build_intent` is for callers that have no sequence; it is not where a failure hides. So a
    day whose material cannot earn a page raises, with the shape, the stance and the roles the
    material refused in `params`.
    """
    # Not an f-string on purpose: `f"{stance}.toml"` reads to the vocabulary scan as a composed
    # code (`{scope}.toml`), and a path that looks like a spelling is a false emitter.
    profiles = profile_material(material)
    choice: Choice | None = None
    if stance is None:
        choice = choose_stance(profiles)
        voice = choice.stance
    else:
        voice = load_stance(STANCE_DIR / (stance + ".toml"))
    planned: dict[str, PageSequence] = {}
    for shape in shapes:
        try:
            sequence = plan_sequence(profiles, voice)
        except SequenceError as refused:
            raise SequenceError(
                refused.code,
                {**dict(refused.params), "shape": shape, "stance": voice.name},
            ) from refused
        if choice is not None:
            sequence = replace(sequence, stance_reason=choice.reason)
        if not sequence.pages:
            raise SequenceError(
                "no-page",
                {
                    "shape": shape,
                    "stance": voice.name,
                    "refused": [row.as_dict() for row in sequence.refusals],
                    "refused_items": [row.as_dict() for row in sequence.refused_items],
                },
            )
        planned[shape] = sequence
    return planned
