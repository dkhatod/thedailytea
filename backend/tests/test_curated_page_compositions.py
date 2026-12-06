"""A desk's page is a composition row: the book chooses it, states it, and never fails a paper.

The falsifiers of PG2 (`harness-local/agent-workflow/evidence/foundation/BRIEF-PG2.md`). ADR-0114
is the law: a count band holds several forms, each states its `needs` and a `preference`, one
function chooses, and every choice states `{kind, code, params}`. ADR-0121 is the second law: the
material offers, the layout asks, and when nothing fits the layout changes — never the material.

**The corpus these tests read, named.**
`harness-local/corpus/measured/day-2026-12-01-refetched.json` and
`day-2026-11-30-refetched.json` (DT1's re-capture: it carries the `titles.native` the atelier
spine prints; the un-recaptured files state none, G19). The picture facts come with them, so the
one fetchable AniList cover on each night is the one the plate prints.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from app.curated.contracts.common import JsonScalar
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style
from app.curated.dev import review
from app.curated.dev.review import one_day_edition
from app.curated.flow.desk_compositions import (
    CHOSEN,
)
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "harness-local" / "corpus" / "measured"

#: The two real nights the lane names: refetched, so the native titles exist for the spine.
NIGHTS = ("day-2026-12-01-refetched", "day-2026-11-30-refetched")


def _compose(frames: tuple[str, ...] = ("a4",)) -> dict[str, PagePlan]:
    """Compose today's paper on both named nights, through the production composer."""
    review.MEASURED = CORPUS
    out: dict[str, PagePlan] = {}
    for name in NIGHTS:
        one = one_day_edition(name, directory=CORPUS, desks=True)
        facts = {item.item_id: item for item in one.pool}
        plans = compose_plans(style=load_style(), editorial=one.plan, facts=facts, frames=frames)
        out[name] = plans.page_plans[frames[0]]
    return out


def _codes(plan: PagePlan) -> list[str]:
    return [one.code for one in plan.findings]


def _composition_of(plan: PagePlan, desk: str) -> dict[str, JsonScalar]:
    """The composition the paper states for one desk, from the plan's own record."""
    found = [
        dict(one.params)
        for one in plan.findings
        if one.code == CHOSEN and one.params.get("desk") == desk
    ]
    assert found, f"the paper states no composition for {desk!r}: {_codes(plan)}"
    return found[0]


def _desk_pages(plan: PagePlan, desk: str) -> list:
    return [page for page in plan.pages if page.desk == desk]


# ------------------------------------------------------------------------- the knob (one row)


def test_knob_a_desk_row_chooses_its_page_composition() -> None:
    """Change one row's preference and the desk's page takes the other composition. No code.

    The knob is `compositions[i].preference`, the row ADR-0114 §2 ranks by. The two candidates
    draw different pages from the same material (a plate and a wall), so a page's own shape says
    which one printed: the swap is visible in the plan, not inferred from a reason.
    """
    document = copy.deepcopy(style_document())
    watching = next(row for row in document["desks"] if row["id"] == "watching")
    plate = watching["compositions"][0]
    wall = {
        "name": "page.wall",
        "form": "wall",
        "pages": 1,
        "preference": 5,
        "min_items": 1,
        "wall": {
            "weight": "facts.length",
            "floor_px": {"a4": 160, "phone": 120},
            "mullion_px": 3,
            "caption": "lower_third",
        },
    }
    plate["preference"] = 5
    watching["compositions"] = [plate, wall]

    def shape(preference: int) -> tuple[str, int]:
        document["desks"] = [
            {**row, "compositions": _with(watching["compositions"], plate, preference)}
            if row["id"] == "watching"
            else row
            for row in document["desks"]
        ]
        style = Style.model_validate(document)
        review.MEASURED = CORPUS
        one = one_day_edition(NIGHTS[0], directory=CORPUS, desks=True)
        facts = {item.item_id: item for item in one.pool}
        plan = compose_plans(
            style=style, editorial=one.plan, facts=facts, frames=("a4",)
        ).page_plans["a4"]
        chosen = _composition_of(plan, "watching")
        pages = _desk_pages(plan, "watching")
        return str(chosen["name"]), len(pages[0].primitives) if pages else 0

    plate_first = shape(10)
    wall_first = shape(1)
    assert plate_first[0] == "page.atelier", plate_first
    assert wall_first[0] == "page.wall", (
        f"the desk's page did not follow the row's preference: {wall_first}"
    )
    assert plate_first[1] != wall_first[1], "both compositions drew the same page"


def _with(rows: list[dict], plate: dict, preference: int) -> list[dict]:
    """The row's candidates with the plate's own preference set: one data value, nothing else."""
    out = []
    for one in rows:
        if one.get("name") == plate["name"]:
            out.append({**one, "preference": preference})
        else:
            out.append(one)
    return out


# --------------------------------------------------------------- the second consumer (two desks)


def test_second_consumer_two_desks_compose_their_own_pages_in_one_paper() -> None:
    """Anime takes the atelier plate and YouTube takes its feature and wall, in ONE paper.

    Two procedures, two desks, one night, and each desk's form marks stand only on its own
    pages: the anime plates carry the anime route's letterhead, the YouTube pages the YouTube
    route's, and no page carries another department's. The atelier is FD1's definition as data
    (`evidence/foundation/showcases/atelier.json`), so the Anime page costs no engine line.
    """
    plans = _compose()
    for name, plan in plans.items():
        anime = _composition_of(plan, "watching")
        assert anime["name"] == "page.atelier", f"{name}: the Anime desk printed {anime}"
        assert anime["form"] == "plate"
        youtube = [
            dict(one.params)
            for one in plan.findings
            if one.code == CHOSEN and one.params.get("desk") == "youtube"
        ]
        assert {str(one["name"]) for one in youtube} == {"feature", "wall"}, (
            f"{name}: the YouTube desk printed {youtube}"
        )
        # Two desks, two compositions, one paper: the plate's own page and the wall's, and the
        # desk each page states.
        assert _desk_pages(plan, "watching"), f"{name}: the Anime desk drew no page"
        assert len(_desk_pages(plan, "youtube")) == 2, f"{name}: the YouTube desk lost a page"
        # A page a composition drew carries its own desk's letterhead, and never another's.
        style = load_style()
        desk_of_route = {row.route_id: row.desk_id for row in style.form_routes}
        for page in plan.pages:
            marks = {
                desk_of_route.get(one.form.route_id)
                for one in page.primitives
                if one.form is not None
            }
            marks.discard(None)
            if not page.desk or not marks:
                continue
            assert marks <= {page.desk}, (
                f"{name}: page {page.n} ({page.desk}) carries another desk's letterhead: {marks}"
            )
        anime_marks = {
            desk_of_route.get(one.form.route_id)
            for page in _desk_pages(plan, "watching")
            for one in page.primitives
            if one.form is not None
        }
        assert anime_marks == {"watching"}, (
            f"{name}: the Anime composition page carries no letterhead of its own: {anime_marks}"
        )
    # The spine is the refetched night's: the native title prints vertically on the plate.
    spine = [
        one
        for page in plans[NIGHTS[0]].pages
        if page.desk == "watching"
        for one in page.primitives
        if one.writing_mode == "vertical"
    ]
    assert spine, "the atelier's spine did not print: no vertical native title on the plate"
    assert any("薬" in line.text for one in spine for line in one.lines)


# ------------------------------------------------------------- the whole paper keeps its pages


def test_only_the_composed_desk_s_pages_move() -> None:
    """Every page a different desk owns prints exactly what it printed before this lane.

    The bar's third item, and the oracle it names: the plan's own pages, by desk, on both named
    nights, against a digest of the paper as it printed when the listing's reach landed (5 December
    2026; the first digest, frozen at `2ce86fb2`, had gone red on every page and guarded
    nothing). The two composed desks are
    excluded because they must move; every other department's page is compared primitive for
    primitive, so a change no test names cannot ride along.
    """
    frozen = json.loads((Path(__file__).parent / "page_compositions_baseline.json").read_text())
    plans = _compose()
    moved: list[str] = []
    compared = 0
    for name, plan in plans.items():
        # A page's key is the page itself, never its desk: a desk prints several pages, and a
        # key of "news" would compare every news page against the first one (the first oracle
        # reported 32 moved pages for that reason, not for a real move).
        want_pages = frozen.get(name, {})
        for page in plan.pages:
            if page.desk in ("watching", "youtube"):
                continue
            if page.role == "colophon":
                # The colophon is the paper's own record of how it was made, so it MUST change
                # when the paper states a new reason: it prints the findings, and this lane adds
                # `page.composition` for every desk. Every other page is compared byte for byte.
                continue
            want = want_pages.get(str(page.n))
            if want is None:
                continue
            got = [one.model_dump(mode="json") for one in page.primitives]
            compared += 1
            if got != want:
                moved.append(f"{name} p{page.n} ({page.desk or page.role})")
    assert compared > 20, f"the oracle compared only {compared} pages: it measured nothing"
    assert not moved, f"pages of other desks moved: {moved}"


# ------------------------------------------------------------------------------- the guard


def test_no_engine_line_names_a_desk() -> None:
    """No engine module compares against a desk id literal: a desk is style data (G2-G5, G15).

    The whole family the gap table lists — `desk_id == "watching"`, `desk == "news"`, the
    `lead_desks` default, the page names, the colophon, the membership and geometry census — is
    one rule: a desk name may live in a style row and nowhere in the engine. The check reads the
    source, so a new branch is refused by name and line, not by review.
    """
    engine = ROOT / "backend" / "app" / "curated"
    names = ("news", "local", "watching", "youtube", "listening", "anime", "long_reads", "more")
    pattern = re.compile(
        r"(desk_id|desk|desk\.id|section)\s*(==|!=|\.startswith|\.endswith|\bin\b)\s*"
        r"[\(\[]?\s*[\"'](" + "|".join(names) + r")[\"']"
    )
    offenders: list[str] = []
    for folder in ("flow", "editor", "critic", "contracts"):
        for path in sorted((engine / folder).rglob("*.py")):
            for number, line in enumerate(path.read_text().splitlines(), start=1):
                if pattern.search(line):
                    offenders.append(f"{path.relative_to(engine)}:{number}: {line.strip()}")
    assert not offenders, "an engine line names a desk: " + "; ".join(offenders)
