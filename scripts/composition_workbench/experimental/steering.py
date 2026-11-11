"""Which page a look chooses, when more than one page is defensible.

A look curates weights. That claim is only worth something if the weights change
what the composer prints. This ledger answers the question a reviewer cannot
answer from a proof sheet: *were there alternatives, and did the direction pick
between them?*

Two outcomes are both honest, and the ledger names which one happened:

  * **diverges** — two directions on one corpus print different pages. The
    mechanism works, and the candidate table shows the scores that decided it.
  * **converges** — both print the same pages. That is a finding, not a bug:
    either the material allows one defensible treatment, or a weight is inert.
    The ledger prints the candidate scores so a reader can tell which.

The candidate table covers the opening page, the one page state the ledger can
rebuild without replaying the search. Everything after it is the sequence each
direction actually chose.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from ..model import Scenario
from . import devices as dv
from . import rules
from .look import Look
from .measure import Measure
from .plan import EditionPlan
from .select import compose

#: The weight profiles the ledger compares. Each is a real curation claim: "a
#: panel is worth more than a story", "variety matters more than a second item".
PROFILES: dict[str, dict[str, int]] = {
    "balanced": {},
    "panels matter": {"panel": 240},
    "variety matters": {"variety": 320},
    "events matter": {"event": 160},
}


@dataclass(frozen=True, slots=True)
class Candidate:
    """One page the composer could have printed, and what it was worth."""

    device: str
    used: int
    valid: bool
    why: str
    scores: dict[str, int] = field(default_factory=dict)

    def best(self) -> str:
        """The profile that values this page most, for the grid's ordering."""
        return max(self.scores, key=lambda name: self.scores[name]) if self.scores else ""


@dataclass(frozen=True, slots=True)
class Row:
    """One direction's whole edition."""

    profile: str
    devices: tuple[str, ...]
    pages: int
    fill: float
    cells: float
    gap: int
    fallbacks: int
    verdict: str


@dataclass(frozen=True, slots=True)
class Ledger:
    corpus: str
    look: str
    rows: tuple[Row, ...]
    candidates: tuple[Candidate, ...]
    diverges: bool
    note: str

    def as_dict(self) -> dict[str, object]:
        return {
            "corpus": self.corpus,
            "look": self.look,
            "diverges": self.diverges,
            "note": self.note,
            "rows": [row.__dict__ for row in self.rows],
            "candidates": [
                {"device": c.device, "used": c.used, "valid": c.valid, "scores": c.scores}
                for c in self.candidates
            ],
        }


def _weights(look: Look):
    """The look's curated weights, as the planner sees them.

    `Look.weights` is data from a TOML file; `rules.Weights` is the typed weight
    set the scorer reads. Composing this in two places would let the ledger score
    pages differently from the composer, so the conversion happens once, here.
    """
    return rules.Weights(
        **{
            key: value
            for key, value in look.weights.items()
            if key in rules.Weights.__dataclass_fields__
        }
    )


def _opening_candidates(
    scenario: Scenario, base: Look, profiles: dict[str, Look]
) -> tuple[Candidate, ...]:
    """Every draft the opening page could print, scored under each profile."""
    from .search import Queue
    from .select import _queues

    m = Measure(scenario, chosen_look=base)
    scenario = m.scenario
    # The opening page is the one state every plan shares, and the only one this
    # ledger can rebuild without replaying the search. It is built from the whole
    # first department, not its first block: a candidate table scored against a
    # state the composer never sees is an instrument that measures itself.
    section = scenario.sections[0]
    queue = Queue.of(scenario, [(section.title, *_queues(section, scenario, m))]).skip_empty()
    stories, briefs = queue.of_section(0)
    state = dv.PageState(
        number=1,
        section=queue.section_name(0),
        stories=stories,
        briefs=briefs,
        first=True,
    )
    # Every device in the catalogue is tried, not only the ones this look named.
    # A table that lists only the offerable pages cannot show the reviewer why the
    # others were not offered.
    out: list[Candidate] = []
    for device in dv.DEVICES:
        if device.name == "any-page":
            continue
        draft = device.compose(m, state)
        if draft is None:
            out.append(
                Candidate(
                    device=device.name,
                    used=0,
                    valid=False,
                    why="no page: the material cannot make this shape",
                    scores={},
                )
            )
            continue
        closed = dv.close_foot(m, state, draft)
        open_draft = draft if rules.valid(m, state, closed) else closed
        why = rules.valid(m, state, closed) or "valid"
        facts = rules.facts(m, state, open_draft)
        scores = {
            name: rules.score(facts, open_draft.device, None, _weights(profile))
            for name, profile in profiles.items()
        }
        out.append(
            Candidate(
                device=open_draft.device,
                used=int(facts["used"]),
                valid=why == "valid",
                why=why,
                scores=scores,
            )
        )
    out.sort(
        key=lambda c: (
            not c.valid,
            -max(c.scores.values()) if c.scores else 0,
        )
    )
    return tuple(out)


def ledger(scenario: Scenario, base: Look, *, corpus: str, profiles: dict[str, Look]) -> Ledger:
    """Compose one corpus under each direction and name the outcome."""
    from .judge import judge

    rows: list[Row] = []
    first_pages: dict[str, str] = {}
    plans: dict[str, EditionPlan] = {}
    for name, profile in profiles.items():
        plan = compose(scenario, name=name, chosen_look=profile, designer=_designer(name))
        plans[name] = plan
        verdict = judge(scenario, plan)
        rows.append(
            Row(
                profile=name,
                devices=tuple(page.device for page in plan.pages),
                pages=len(plan.pages),
                fill=float(verdict.numbers["fill"]),
                cells=float(verdict.numbers["cells"]),
                gap=int(verdict.numbers["worst_gap"]),
                fallbacks=int(verdict.numbers["fallbacks"]),
                verdict="pass"
                if verdict.passed
                else ", ".join(c.name for c in verdict.checks if c.state == "fail"),
            )
        )
        first_pages[name] = plan.pages[0].device if plan.pages else "—"

    diverges = len(set(first_pages.values())) > 1 or any(
        row.devices != rows[0].devices for row in rows[1:]
    )
    if diverges:
        note = (
            "The directions print different pages on this material, so the weights "
            "are steering. The candidate table shows the scores that decided the "
            "opening page."
        )
    else:
        note = (
            "Every direction printed the same pages. That is one of three things, "
            "and the wall should not let a reader guess which: the material allows "
            "one defensible treatment; the weights compared here do not reach the "
            "decision; or this catalogue knows one way to print this material and "
            "the material has others. A candidate table showing one valid device "
            "proves only that the catalogue is narrow, which is not the same claim "
            "as 'there is one good design'."
        )
    return Ledger(
        corpus=corpus,
        look=base.name,
        rows=tuple(rows),
        candidates=_opening_candidates(scenario, base, profiles),
        diverges=diverges,
        note=note,
    )


def _designer(name: str):
    from . import designers

    for designer in ("daily",):
        return designers.of(designer)
    return designers.of("daily")


_CSS = """
body{margin:0;background:#fbf8f1;color:#191512;font:15px/1.55 "Source Serif 4",Georgia,serif}
header{padding:1.4rem 1.6rem;border-bottom:1px solid #d9d1bf}
header h1{margin:0 0 .3rem;font-size:1.1rem;letter-spacing:.12em;text-transform:uppercase}
header p{margin:.2rem 0;max-width:75ch;color:#6b6154;font-size:.88rem}
main{padding:1.4rem 1.6rem;max-width:1200px}
h2{font-size:.78rem;letter-spacing:.14em;text-transform:uppercase;color:#6b6154;
 margin:2rem 0 .6rem}
table{border-collapse:collapse;width:100%;font-size:.85rem}
th,td{text-align:left;padding:.4rem .6rem;border-bottom:1px solid #e7e1d3;
 vertical-align:top}
th{font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;color:#6b6154}
td.dev{font-family:ui-monospace,monospace;font-size:.8rem}
td.win{background:#f1ebdc;font-weight:600}
.badge{display:inline-block;padding:.05rem .45rem;border:1px solid #191512;
 font-size:.68rem;letter-spacing:.1em;text-transform:uppercase}
.badge.diverges{background:#e6f0e6}
.badge.converges{background:#f6ecd9}
"""


def render(ledgers: list[Ledger], out: Path) -> Path:
    """Write `steering.html`: every corpus under every profile, with candidates."""
    out.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    for book in ledgers:
        head = (
            f"<h2>{escape(book.corpus)} · look {escape(book.look)} "
            f'<span class="badge {"diverges" if book.diverges else "converges"}">'
            f"{'diverges' if book.diverges else 'converges'}</span></h2>"
            f"<p>{escape(book.note)}</p>"
        )
        rows = "".join(
            f"<tr><td>{escape(row.profile)}</td>"
            f"<td class='dev'>{escape(' → '.join(row.devices))}</td>"
            f"<td>{row.pages}</td><td>{row.fill:.0%}</td><td>{row.cells:.0%}</td>"
            f"<td>{row.gap}</td><td>{row.fallbacks}</td><td>{escape(row.verdict)}</td></tr>"
            for row in book.rows
        )
        profiles = list(book.rows[0].devices and [row.profile for row in book.rows])
        head_cells = "".join(f"<th>{escape(name)}</th>" for name in profiles)
        # A cell is bold when it is the highest score *in its own column*: each
        # direction has its own weights, so one global maximum would point at the
        # direction that weights hardest, not at the page each direction prefers.
        col_top = {
            name: max(
                (c.scores[name] for c in book.candidates if c.scores),
                default=0,
            )
            for name in profiles
        }
        cand_rows = "".join(
            "<tr><td class='dev'>"
            + escape(candidate.device)
            + "</td>"
            + "".join(
                "<td class='{}'>{}</td>".format(
                    "win" if candidate.scores and candidate.scores[name] == col_top[name] else "",
                    candidate.scores.get(name, "&mdash;"),
                )
                for name in profiles
            )
            + f"<td>{candidate.used}</td>"
            + f"<td>{'yes' if candidate.valid else escape(candidate.why)}</td></tr>"
            for candidate in book.candidates
        )
        blocks.append(
            head + "<table><thead><tr><th>direction</th><th>pages chosen</th><th>pages</th>"
            "<th>rows</th><th>cells</th><th>gap</th><th>fallbacks</th><th>verdict</th>"
            f"</tr></thead><tbody>{rows}</tbody></table>"
            "<h2>the opening page, and what it was worth</h2>"
            "<table><thead><tr><th>device</th>"
            + head_cells
            + "<th>rows used</th><th>valid</th></tr></thead><tbody>"
            + cand_rows
            + "</tbody></table>"
        )
    path = out / "steering.html"
    path.write_text(
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,">
<title>steering ledger</title><style>{_CSS}</style></head><body>
<header><h1>steering ledger</h1>
<p>Does a curated direction change what the composer prints? Four weight profiles
on the same material. A cell in bold is the highest score for that direction.</p>
<p>The candidate table rebuilds the opening page only: later pages depend on the
search's path, so what follows the opening is the sequence each direction chose,
not a re-scored alternative.</p></header>
<main>{"".join(blocks)}</main></body></html>"""
    )
    return path


__all__ = ["PROFILES", "Candidate", "Ledger", "Row", "ledger", "render"]
