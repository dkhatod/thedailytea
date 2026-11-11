"""The studio: artists design a vocabulary, designers compose an edition with it.

An **artist** is a look file: the inks, the weights, and which devices and events
that hand allows. An artist does not compose; it decides what a page may look
like. A **designer** is a stance (`designers.py`): what a page costs, whether a
department may start on a sheet another department ended short of.

Run every artist against every designer and the result is a contact sheet — one
cell per edition, each judged by the same judge, so two cells can be compared
without anyone's opinion. That is the point: the engine is the instrument, the
studio is the review, and the owner picks.

Nothing here composes by hand. A cell that fails says which claim broke.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..model import Scenario
from . import designers, judge, look
from .plan import EditionPlan
from .select import compose

LOOKS_DIR = Path(__file__).resolve().parents[1] / "looks"


@dataclass(frozen=True, slots=True)
class Cell:
    """One edition in the studio, with the numbers that judge it."""

    artist: look.Look
    designer: designers.Designer
    plan: EditionPlan | None
    verdict: judge.Verdict | None
    error: str = ""

    @property
    def name(self) -> str:
        return f"{self.artist.name}/{self.designer.name}"


def compose_cell(scenario: Scenario, artist: look.Look, designer: designers.Designer) -> Cell:
    try:
        plan = compose(
            scenario,
            name=f"{artist.name}/{designer.name}",
            label=f"{artist.label} — {designer.label}",
            chosen_look=artist,
            designer=designer,
        )
    except Exception as error:
        return Cell(artist, designer, None, None, f"{type(error).__name__}: {error}")
    return Cell(artist, designer, plan, judge.judge(scenario, plan))


def studio(
    scenario: Scenario,
    *,
    artists: tuple[look.Look, ...] | None = None,
    stances: tuple[designers.Designer, ...] | None = None,
) -> tuple[Cell, ...]:
    """Every artist composed by every designer. One edition per cell."""
    chosen_artists = artists or look.load_all(LOOKS_DIR)
    chosen_stances = stances or designers.DESIGNERS
    return tuple(
        compose_cell(scenario, artist, designer)
        for artist in chosen_artists
        for designer in chosen_stances
    )


def best(cells: tuple[Cell, ...]) -> Cell | None:
    """The cell that passes every check with the least waste, if one passes."""
    proven = [
        cell
        for cell in cells
        if cell.verdict
        and all(check.state == "pass" for check in cell.verdict.checks if check.name != "drift")
    ]
    if not proven:
        return None
    return max(
        proven,
        key=lambda cell: (cell.verdict.numbers["fill"], -cell.verdict.numbers["pages"]),
    )


def summary(cells: tuple[Cell, ...]) -> list[dict[str, object]]:
    """The contact sheet as data, so a run can be reported without a browser."""
    return [
        {
            "cell": cell.name,
            "artist": cell.artist.name,
            "designer": cell.designer.name,
            "passed": bool(cell.verdict and cell.verdict.passed),
            "pages": cell.verdict.numbers["pages"] if cell.verdict else 0,
            "fill": cell.verdict.numbers["fill"] if cell.verdict else 0.0,
            "worst_gap": cell.verdict.numbers["worst_gap"] if cell.verdict else 0,
            "failed": [
                check.name
                for check in (cell.verdict.checks if cell.verdict else ())
                if check.state == "fail"
            ],
            "error": cell.error,
        }
        for cell in cells
    ]


__all__ = ["LOOKS_DIR", "Cell", "best", "compose_cell", "studio", "summary"]
