"""The edition's voice: what this material asks the paper to be.

`docs/editorial-direction.md` asks for one voice per edition, a bold gesture with
quiet neighbours, and emphasis that follows the material. This module is that
sentence made runnable, and nothing more:

  * `survey` counts what the issue is made of — pictures and how large they are,
    media, figures, how many kinds of material, the longest read. It reads the
    issue, never a reader's topic and never a guess.
  * `choose` picks one of the curated looks as the edition's voice, decides
    whether the issue has earned a loud page, and bends exactly one axis. Each
    step carries a structured reason, so the wall and the packet can say why the
    paper looks the way it does.
  * `compose` prints the edition at that voice, so two issues of the same app can
    look like two different papers without a setting being touched.

The look files stay the vocabulary: a curator writes them, evidence selects one.
That ordering is deliberate. A rule that invented a palette from a picture would
be an automated art director with no taste to answer to; a rule that reads a
curated palette and says which one this issue deserves can be reviewed, argued
with, and reverted.

What is *not* here: the gesture page. `Gesture` names the page the edition can
afford to make loud, and marks it with a structured reason. Drawing that page
beyond the grid is the next rung, and it must not arrive before this one, or the
page would be loud for no recorded reason.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final

from ..cleaning import CleanPolicy, clean_scenario
from ..model import Item, Scenario
from . import kinds, terms
from . import look as looks_mod
from .measure import Measure

#: Which class of material a look answers. A look absent from this map is neutral:
#: it may print any issue without contradicting what the material said.
CLASS_OF: Final[dict[str, str]] = {
    "picture-led": "picture-rich",
    "expressive": "many-kinds",
    "paper-7": "type-led",
}

LOOKS_DIR = Path(__file__).resolve().parents[1] / "looks"

#: A picture worth the space. Below this the page should not break its measure for
#: it: an upscaled thumbnail is the thing rule 5 of `docs/paper-page-design.md`
#: forbids, and a small picture is not a gesture.
LARGE_PICTURE_PX = 900

#: Rows a read must cost at the full measure before the issue is called long-form.
#: A page carries about thirty-three rows, so forty is a story a reader cannot
#: finish on one sheet: that is the read worth asking a reader to sit with, and it
#: is what earns a loud page.
LONG_READ_ROWS = 40

#: Share of the issue given to large pictures before it is called a picture paper.
#: Two pictures in ten is not a picture paper; three in ten is.
PICTURE_SHARE = 0.3

#: The loud tier needs two large pictures: one is a page, two is a paper that has
#: something to say on more than one spread.
LOUD_PICTURES = 2

#: Rows a page may end short before the voice has to say why. The judge's own
#: number, so the voice and the verdict agree about what "short" is.
VOICE_GAP = 6


def _reason(kind: str, code: str, **params: object) -> dict[str, object]:
    """One structured reason, from the shared vocabulary in `terms`."""
    return terms.reason(kind, code, **params)


@dataclass(frozen=True, slots=True)
class Evidence:
    """What the issue is made of, counted from the material."""

    items: int
    pictures: int
    large_pictures: int
    media: int
    figures: int
    kinds: int
    longest_rows: int
    sections: int

    @property
    def picture_share(self) -> float:
        return round(self.large_pictures / self.items, 2) if self.items else 0.0

    def as_params(self) -> dict[str, object]:
        return {
            "items": self.items,
            "large_pictures": self.large_pictures,
            "media": self.media,
            "figures": self.figures,
            "kinds": self.kinds,
            "longest_rows": self.longest_rows,
        }


def _rows_of(m: Measure, item: Item) -> int:
    """Rows the item costs at the full measure, without its plate."""
    if not item.body:
        return 0
    return sum(m.rows(item, 12, "story", 0, plate=False, step="story"))


def survey(scenario: Scenario, m: Measure | None = None) -> Evidence:
    """Count the material. Nothing here reads a topic, a title or a tag."""
    m = m or Measure(scenario)
    scenario = m.scenario
    items = list(scenario.items.values())
    pictures = sum(1 for item in items if item.image)
    large = sum(
        1
        for item in items
        if item.image and (item.image_width or 0) >= LARGE_PICTURE_PX
    )
    media = sum(1 for item in items if kinds.of(item).name in {"video", "audio"})
    figures = sum(1 for item in items if any(b.get("kind") == "figure" for b in item.body))
    return Evidence(
        items=len(items),
        pictures=pictures,
        large_pictures=large,
        media=media,
        figures=figures,
        kinds=len({kinds.of(item).name for item in items}),
        longest_rows=max((_rows_of(m, item) for item in items), default=0),
        sections=len(scenario.sections),
    )


@dataclass(frozen=True, slots=True)
class Gesture:
    """The one page an edition can afford to make loud, and why."""

    earned: bool
    page: int | None = None
    kind: str = "none"
    reason: dict[str, object] | None = None

    def as_params(self) -> dict[str, object]:
        return {"earned": self.earned, "page": self.page, "kind": self.kind}


@dataclass(frozen=True, slots=True)
class Voice:
    """The look this issue prints in, and the evidence that chose it."""

    look: looks_mod.Look
    evidence: Evidence
    reasons: tuple[dict[str, object], ...] = ()
    gesture: Gesture = field(default_factory=lambda: Gesture(earned=False))

    @property
    def loud(self) -> bool:
        return self.gesture.earned

    def describe(self) -> str:
        """One line for the wall: which voice, and what earned it."""
        why = ", ".join(str(reason["code"]).replace("-", " ") for reason in self.reasons)
        return (
            f"{self.look.label} — {'loud' if self.loud else 'quiet'} issue ({why})"
        )

    def as_params(self) -> dict[str, object]:
        return {
            "look": self.look.name,
            "loud": self.loud,
            "evidence": self.evidence.as_params(),
            "gesture": self.gesture.as_params(),
            "reasons": list(self.reasons),
        }


def _by_name(catalogue: tuple[looks_mod.Look, ...], name: str) -> looks_mod.Look | None:
    return next((entry for entry in catalogue if entry.name == name), None)


def choose(
    scenario: Scenario,
    *,
    catalogue: tuple[looks_mod.Look, ...] | None = None,
    m: Measure | None = None,
) -> Voice:
    """Pick the edition's voice from the material, with a reason for each move.

    The rules are ordered: the most specific thing the material says wins. An issue
    made of large pictures is a picture paper even when it also has a long read,
    because the pictures are what a reader would remember, and a voice that ignores
    them wastes the issue's best material.
    """
    catalogue = catalogue or looks_mod.load_all(LOOKS_DIR)
    m = m or Measure(scenario)
    evidence = survey(scenario, m)
    reasons: list[dict[str, object]] = []

    chosen: looks_mod.Look | None = None
    if evidence.media + evidence.figures >= 3 and evidence.kinds >= 3:
        # Three kinds of material is the issue the paper must give different
        # textures to: a video, a chart and a long read cannot share one tempo.
        chosen = _by_name(catalogue, "expressive")
        reasons.append(
            _reason(
                "voice",
                "many-kinds",
                media=evidence.media,
                figures=evidence.figures,
                kinds=evidence.kinds,
            )
        )
    elif evidence.large_pictures >= 2 and evidence.picture_share >= PICTURE_SHARE:
        chosen = _by_name(catalogue, "picture-led")
        reasons.append(
            _reason(
                "voice",
                "picture-rich",
                large_pictures=evidence.large_pictures,
                share=evidence.picture_share,
            )
        )
    elif evidence.longest_rows >= LONG_READ_ROWS:
        chosen = _by_name(catalogue, "book-quiet")
        reasons.append(
            _reason("voice", "long-read", longest_rows=evidence.longest_rows)
        )
    if chosen is None:
        chosen = looks_mod.DEFAULT
        reasons.append(_reason("voice", "type-led", items=evidence.items))

    earned = (
        evidence.large_pictures >= LOUD_PICTURES
        and evidence.longest_rows >= LONG_READ_ROWS
    )
    reasons.append(
        _reason(
            "gesture",
            "gesture-earned" if earned else "no-gesture-earned",
            large_pictures=evidence.large_pictures,
            longest_rows=evidence.longest_rows,
        )
    )
    if earned:
        # Exactly one axis bends, and only for an issue that can carry a loud page:
        # the look's own picture weight goes up, so its devices for pictures come
        # forward. The palette, the events and the tempo stay the curator's.
        weight = chosen.weights.get("picture", 96)
        chosen = chosen.with_weights(picture=round(weight * 1.25))
        reasons.append(
            _reason("voice", "one-axis-bent", axis="picture", value=chosen.weights["picture"])
        )

    return Voice(
        look=chosen,
        evidence=evidence,
        reasons=tuple(reasons),
        gesture=Gesture(
            earned=earned,
            page=None,
            kind="picture-page" if earned else "none",
            reason=reasons[0] if earned else None,
        ),
    )


def _score(m: Measure, plan) -> tuple[int, int, int, float]:
    """How sound the paper is, best first: fallbacks, unexplained gaps, gap, fill.

    Read from the plan and the measurer, not from the judge: the judge is a verdict
    for the owner, and a voice must be able to compare papers before one is judged.
    """
    from .devices import FALLBACK_DEVICE

    fallbacks = sum(1 for page in plan.pages if page.device == FALLBACK_DEVICE)
    gaps = [
        (m.capacity_for(page.number) - page.used_rows, page)
        for page in plan.pages[:-1]
    ] or [(0, None)]
    unexplained = sum(
        1
        for gap, page in gaps
        if gap > VOICE_GAP and page is not None and page.role_reason is None
    )
    used = sum(page.used_rows for page in plan.pages[:-1])
    offered = sum(m.capacity_for(page.number) for page in plan.pages[:-1]) or 1
    return (
        fallbacks,
        unexplained,
        max(gap for gap, _ in gaps),
        -(used / offered),
    )


def compose(
    scenario: Scenario,
    *,
    catalogue: tuple[looks_mod.Look, ...] | None = None,
    designer=None,
    calibration: dict[str, int] | None = None,
    cleaning: CleanPolicy | None = None,
):
    """Print the edition in the voice its material chose, or the best voice heard.

    Evidence proposes a look; the paper disposes. Each candidate is composed and
    judged, and the soundest paper wins, so a voice whose own edition comes out with
    last-resort pages cannot be shipped just because the material suggested it. When
    the material's voice loses, the page records why in a structured reason.

    Import inside the function: `select` imports this module's siblings, and a
    module-level import here would close a cycle between planning and its voice.
    """
    from . import select

    # The policy travels on the scenario, so the survey, every candidate, the
    # scorer and the judge below read the same body.
    scenario, _ = clean_scenario(scenario, cleaning)
    voice = choose(scenario, catalogue=catalogue)
    others = [
        entry
        for entry in catalogue_or_default(catalogue)
        if entry.name != voice.look.name
    ]
    # A fallback may not install the class the material rejected. Without this a
    # requested voice that did not fit was replaced by its opposite — a picture-rich
    # issue printed the house paper, a type-led issue printed the picture paper —
    # because the loop picked the soundest paper with no regard for what the
    # material asked for. Class fidelity is a preference before it is a fact: the
    # material's own class is tried first, then neutral looks, and another class
    # only when nothing else prints (and then the page says `class-relaxed`).
    wanted = CLASS_OF.get(voice.look.name)

    def eligible(entry: looks_mod.Look) -> bool:
        own = CLASS_OF.get(entry.name)
        return own is None or own == wanted

    rounds_of_candidates = (
        [voice.look, *(entry for entry in others if eligible(entry))],
        [voice.look, *others],
    )
    best_plan = None
    best_look = None
    best_score = None
    for candidates in rounds_of_candidates:
        for candidate in candidates:
            plan = select.compose(
                scenario,
                name=f"voice-{candidate.name}",
                label=voice.describe(),
                chosen_look=candidate,
                designer=designer,
                calibration=calibration,
                cleaning=cleaning,
            )
            score = _score(
                Measure(scenario, chosen_look=candidate, calibration=calibration), plan
            )
            if best_score is None or score < best_score:
                best_plan, best_look, best_score = plan, candidate, score
        if best_score is not None and best_score[0] == 0 and best_score[1] == 0:
            break
    if best_plan is None or best_look is None:  # pragma: no cover - compose raises first
        raise RuntimeError("no voice could print this material")
    reasons = list(voice.reasons)
    if best_look.name != voice.look.name:
        reasons.append(
            _reason(
                "voice",
                "voice-did-not-print",
                chosen=voice.look.name,
                used=best_look.name,
                fallbacks=best_score[0] if best_score else 0,
            )
        )
    if best_look.name != voice.look.name and CLASS_OF.get(best_look.name) not in (
        None,
        CLASS_OF.get(voice.look.name),
    ):
        reasons.append(
            _reason(
                "voice",
                "class-relaxed",
                wanted=CLASS_OF.get(voice.look.name),
                used=CLASS_OF.get(best_look.name),
            )
        )
    printed = replace(
        voice,
        look=best_look,
        reasons=tuple(reasons),
    )
    return replace(
        best_plan,
        name=f"voice-{best_look.name}",
        label=printed.describe(),
        meta={**best_plan.meta, "voice": printed.as_params()},
        decisions=(*best_plan.decisions, f"Voice: {printed.describe()}"),
    )


def catalogue_or_default(
    catalogue: tuple[looks_mod.Look, ...] | None,
) -> tuple[looks_mod.Look, ...]:
    """The looks a voice may be printed in, house voice first."""
    entries = catalogue or looks_mod.load_all(LOOKS_DIR)
    house = [entry for entry in entries if entry.name == looks_mod.DEFAULT.name]
    return tuple(house) + tuple(entry for entry in entries if entry.name != looks_mod.DEFAULT.name)


__all__ = [
    "LARGE_PICTURE_PX",
    "LONG_READ_ROWS",
    "Evidence",
    "Gesture",
    "Voice",
    "choose",
    "compose",
    "survey",
]
