"""A stored plan, read: the critic's own records, without composing and without drawing.

Every art lane tonight paid 90-180 s per look at a page — a compose, then a shot, then the
question — and no lane could ask a second question about the plan it already had. The composer
writes that plan to the cache (`compose_days.write_bundle`: a station bundle `<day>.json` and
one `<day>-<frame>.json` per frame), and the plan carries the answers: the fit search's
`badness`, one row per decision it took (`PagePlan.findings`), and every page's boxes. This
module is the one place `make judge` and `make cover` load a plan and measure it.

Two rules, both from the brief that asked for these two readers:

- **one owner per number.** Foot, interior air and the largest mid-column hole are
  `engine_ab_space.spaces`, which states itself as the one owner of those three; a reader that
  re-derived them would be a second owner, and the next lane would find the two disagreeing.
  The family, display step and band of a type front are the reason the composer wrote
  (`layout.cover.type_led`), never the page's pixels. The *rung* that step took is the style's
  ladder for the block the front printed (`cover_step.title_role` answers which role), because
  the rung is not stored on the plan — the plan keeps the step it chose, not the rungs it
  refused.
- **what it cannot see, it says.** A field a plan does not carry is `NOT MEASURED` with the
  reason, never a zero: a plan stored before a field existed is still a plan, and a zero reads
  as a measurement. `None` and `()` are different answers throughout, for the same reason.

Nothing here writes, reads the network, composes or consults a clock, so one plan prints the
same bytes twice.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

SCRIPTS = Path(__file__).resolve().parent
for _path in (SCRIPTS, SCRIPTS / "probes", SCRIPTS / "edition_reel", SCRIPTS.parent / "backend"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from engine_ab_space import FRAMES, Space, spaces  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.editorial import (  # noqa: E402
    DeskPlan,  # pyrefly: ignore[missing-import]
)
from app.curated.flow.furniture import cover_step  # noqa: E402  # pyrefly: ignore[missing-import]
from app.curated.styles import load_style  # noqa: E402  # pyrefly: ignore[missing-import]

#: What a reader prints for a fact the stored plan does not carry. Never `0`, never blank: a
#: reader's one job is to be trusted, and a zero at the top of a column is a measurement.
NOT_MEASURED = "NOT MEASURED"

#: The composer's own reason for a front it set in type (`flow/furniture/cover.py`): the family,
#: the display step, the band count and depth, and whether a standfirst printed under the head.
FRONT_CODE = "layout.cover.type_led"

#: Reasons that name a front this reader cannot measure: the still owns the page, so the type
#: front's step and band were never decided. Named so the reader says *what* it is looking at
#: instead of only that a field is absent.
PICTURED_CODES = ("cover.picture_choice", "cover.extent_numeral")


class Unreadable(Exception):
    """The file named is not a stored plan: missing, not JSON, or holding no plan at all."""


@dataclass(frozen=True)
class Stored:
    """One plan file, as much of it as a reader needs, plus the critic's report if it rode along.

    `report` is the station bundle's own critic tally (`critic.report.as_dict`): the per-page
    cost and the rules that failed. A bare `<day>-<frame>.json` plan carries the edition's
    `badness` alone, so a per-page critic cost is genuinely absent there rather than zero.
    """

    path: Path
    frame: str | None
    plan: dict[str, Any]
    report: dict[str, Any] | None = None
    day: str | None = None
    #: The editorial plan's desks, validated, when the file carries one: the funnel's
    #: `desk_unprinted` is `desk_items - printed`, and only the editorial plan says what a desk
    #: owns. `desks_why` is the reason there are none, for a reader that must print it.
    desks: tuple[DeskPlan, ...] | None = None
    desks_why: str = ""

    @property
    def pages(self) -> list[dict[str, Any]]:
        """The pages this plan prints, in the plan's own order."""
        return [page for page in self.plan.get("pages") or [] if isinstance(page, dict)]

    @property
    def badness(self) -> float | None:
        """The fit search's cost for the plan it kept; `None` when the plan states none."""
        value = self.plan.get("badness")
        return float(value) if isinstance(value, int | float) else None

    @property
    def front_page(self) -> dict[str, Any] | None:
        """The page the plan prints as its front, which is the page a cover row belongs to."""
        return next((page for page in self.pages if page.get("role") == "cover"), None)

    def findings(self) -> tuple[dict[str, Any], ...] | None:
        """The composer's decision rows, or `None` when the plan carries no `findings` field.

        `None` and `()` are different answers: a plan written before the field existed did not
        decide nothing — it did not record. A reader printing `0 findings` for both would be
        wrong about the older one.
        """
        rows = self.plan.get("findings")
        if rows is None:
            return None
        return tuple(row for row in rows if isinstance(row, dict))

    def reason(self, code: str) -> dict[str, Any] | None:
        """The first finding row with this code, or `None` when the composer wrote none."""
        return next((row for row in self.findings() or () if row.get("code") == code), None)


def read(path: Path, frame: str | None = None) -> Stored:
    """The plan at `path`, from a station bundle or a bare per-frame plan.

    `frame` selects inside a bundle, which holds every frame it composed, and is refused when
    the bundle does not hold it — naming the frames it does, so a lane fixes its argument rather
    than its paper.
    """
    try:
        document = json.loads(path.read_text())
    except FileNotFoundError as error:
        raise Unreadable(f"no such plan: {path}") from error
    except IsADirectoryError as error:
        raise Unreadable(f"{path} is a directory, not a plan") from error
    except json.JSONDecodeError as error:
        raise Unreadable(f"{path} is not JSON: {error}") from error
    if not isinstance(document, dict):
        raise Unreadable(f"{path} holds a {type(document).__name__}, not a plan object")
    if "pages" in document:
        stated = document.get("frame_id")
        desks, desks_why = _desks(document)
        return Stored(
            path=path,
            frame=stated if isinstance(stated, str) else None,
            plan=document,
            day=_day_of(document.get("edition_id")),
            desks=desks,
            desks_why=desks_why,
        )
    frames = document.get("frames")
    if not isinstance(frames, list):
        raise Unreadable(f"{path} is neither a page plan nor a station bundle (no `pages`)")
    held = [one for one in frames if isinstance(one, dict) and isinstance(one.get("plan"), dict)]
    if not held:
        raise Unreadable(f"{path}: the bundle holds no frame with a plan ({len(frames)} frame(s))")
    named = [str((one.get("frame") or {}).get("frame_id", "")) for one in held]
    if frame is None:
        if len(held) > 1:
            raise Unreadable(f"{path} holds {len(held)} frames ({', '.join(named)}): name one")
        chosen = held[0]
    else:
        found = [one for one, name in zip(held, named, strict=True) if name == frame]
        if not found:
            raise Unreadable(f"{path} holds no {frame!r} frame (it holds {', '.join(named)})")
        chosen = found[0]
    day = document.get("day") or document.get("date")
    desks, desks_why = _desks(document)
    return Stored(
        path=path,
        frame=frame or named[held.index(chosen)] or None,
        plan=chosen["plan"],
        report=chosen["report"] if isinstance(chosen.get("report"), dict) else None,
        day=str(day) if day is not None else None,
        desks=desks,
        desks_why=desks_why,
    )


def _desks(document: dict[str, Any]) -> tuple[tuple[DeskPlan, ...] | None, str]:
    """The editorial plan's desks a station bundle carries, in the contract's own shape.

    A bare `<day>-<frame>.json` has no editorial plan beside it, so what a desk owns — the one
    input `desk_unprinted` cannot do without — is absent there rather than zero. Only the desks
    are read, not the edition they belong to: the funnel asks what a desk owns, and an edition
    whose own fields drifted is no reason to answer a narrower question with nothing.
    """
    editorial = document.get("editorial")
    stated = editorial.get("desks") if isinstance(editorial, dict) else None
    if not isinstance(stated, list):
        return None, (
            "a per-frame plan carries no editorial plan, so no desk's membership is in it — "
            "the station bundle <day>.json beside it carries one"
        )
    try:
        return tuple(DeskPlan.model_validate(one) for one in stated), ""
    except ValidationError as error:
        return None, f"the bundle's desks do not validate: {_first_line(error)}"


def _day_of(edition_id: object) -> str | None:
    """A bare plan's day, when its edition id is named after one (`day-2026-12-01`)."""
    text = str(edition_id or "")
    return text if text.startswith("day-") else None


def air(plan: dict[str, Any]) -> tuple[dict[int, Space], str]:
    """Every page's foot, air and hole from the engine's one owner of those three numbers.

    The second value is the reason there are none, for a reader that must say so: a plan whose
    frame the style does not know, or one that fails the page-plan contract, is a plan nobody can
    measure here — a fact about the file, not a page with no air.
    """
    frame_id = plan.get("frame_id")
    if not isinstance(frame_id, str):
        return {}, "the plan names no `frame_id`, so it names no geometry to measure"
    try:
        found = spaces(plan)
    except KeyError:
        return {}, f"the style states no frame {frame_id!r}, so the plan has no geometry here"
    except ValueError as error:
        return {}, _first_line(error)
    if not found:
        return {}, f"the plan's {len(plan.get('pages') or [])} page(s) carry no boxes to measure"
    return found, ""


def _first_line(error: Exception) -> str:
    """A validation error's first line: the field that is wrong, not the twenty-nine after it."""
    lines = str(error).strip().splitlines()
    return lines[0] if lines else "the plan fails the page-plan contract"


@dataclass(frozen=True)
class Front:
    """A type front as the composer stated it: the family, the step, the band, the deck."""

    page: int
    family: str
    step: int | None
    bands: int | None
    band_px: int | None
    deck: str
    #: The step's place in the block's own ladder, in words, or `NOT MEASURED (why)`.
    rung: str
    #: The row itself, as the colophon prints it.
    row: str
    #: Which of this row's own fields the composer did not state. Empty is a fully measured front.
    absent: tuple[str, ...] = ()

    def band(self) -> str:
        """The band in the reason's own words: how many, how deep."""
        if self.bands is None:
            return NOT_MEASURED
        return f"{self.bands} ({self.band_px} px)" if self.band_px is not None else str(self.bands)


def front(stored: Stored) -> tuple[Front | None, str]:
    """The front's hierarchy from the plan, or `None` and the reason the plan states none.

    A cover set in type states one `layout.cover.type_led` row; a pictured front decides its
    still instead and states no step, so the reason is a picture code rather than a silence.
    """
    page = stored.front_page
    if page is None:
        return None, "the plan prints no page with the role `cover`"
    row = stored.reason(FRONT_CODE)
    if row is None:
        pictured = [code for code in PICTURED_CODES if stored.reason(code) is not None]
        if pictured:
            return None, (
                f"the front is pictured, not type-led: the plan states {pictured[0]} and no "
                f"{FRONT_CODE}, so it has no display step and no air band to report"
            )
        return None, f"the plan states no {FRONT_CODE} row for its cover"
    params = row.get("params") or {}
    step = params.get("step")
    family = str(params.get("family") or "")
    placed, why = rung_of(family, stored.frame or "", step)
    absent = tuple(
        name
        for name, measured in (
            ("step", isinstance(step, int)),
            ("bands", isinstance(params.get("bands"), int)),
            ("rung", bool(placed)),
        )
        if not measured
    )
    return (
        Front(
            page=int(page.get("n") or 1),
            family=family or NOT_MEASURED,
            step=step if isinstance(step, int) else None,
            bands=params.get("bands") if isinstance(params.get("bands"), int) else None,
            band_px=params.get("band_px") if isinstance(params.get("band_px"), int) else None,
            deck=str(params.get("deck") or ""),
            rung=placed or f"{NOT_MEASURED} ({why})",
            row=json_row(row),
            absent=absent,
        ),
        "",
    )


def rung_of(family: str, frame_id: str, step: object) -> tuple[str, str]:
    """Which rung of its own ladder the printed step took, in words — or why that is not knowable.

    `cover_step.largest_rung` walks a block's display ladder largest first and falls back to the
    block's own step, so "2 of 5" and "the block's own step" are different outcomes of one
    procedure and a reader must not print them alike. The ladder is style data (`tokens.json`),
    which is why this is a lookup and not a measurement.
    """
    if not isinstance(step, int):
        return "", "the composer stated no whole `step`, so there is no rung to place"
    frame = FRAMES.get(frame_id or "")
    if frame is None:
        return "", f"the style has no frame {frame_id!r}, so it states no type table for one"
    style = load_style()
    layout = next((one for one in style.cover_families if one.name == family), None)
    if layout is None:
        return "", f"the style states no cover family {family!r}"
    if layout.lead_block not in style.blocks:
        return "", (
            f"family {family!r} states no lead block in the style, so its display role comes "
            "from the lead's kind — which the plan does not carry"
        )
    role = cover_step.title_role(style, layout.lead_block)
    spec = (frame.type_scale.roles or style.types).get(role)
    if spec is None:
        return "", f"frame {frame_id!r} states no type role {role!r}"
    ladder = tuple(sorted((float(one) for one in spec.sizes or ()), reverse=True))
    if not ladder:
        return f"the block's own step ({spec.size_px:g} px): {role!r} states no ladder", ""
    stated = "/".join(f"{one:g}" for one in ladder)
    if float(step) in ladder:
        return f"{ladder.index(float(step)) + 1} of {len(ladder)} ({stated})", ""
    if float(step) == float(spec.size_px):
        return f"the block's own step ({step} px), not a rung of {role!r}'s ladder ({stated})", ""
    return "", f"step {step} px is not on {role!r}'s {frame_id} ladder ({stated})"


def table(headers: list[str], rows: list[list[str]], right: tuple[int, ...] = ()) -> list[str]:
    """`headers` over `rows`, padded to the widest cell, with the named columns right-aligned.

    One formatter for both readers, because two tables padded two ways in one screen is how a
    reader starts trusting the wrong column.
    """
    widths = [len(str(header)) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(str(cell)))

    def line(cells: list[str]) -> str:
        return "  ".join(
            str(cell).rjust(widths[index]) if index in right else str(cell).ljust(widths[index])
            for index, cell in enumerate(cells)
        ).rstrip()

    return [line(headers), line(["-" * width for width in widths]), *[line(row) for row in rows]]


def air_row(page: dict[str, Any], space: Space | None, why: str) -> list[str]:
    """One page of the air table: its number, foot, air, hole and what the hole stands between."""
    if space is None:
        return [str(page.get("n") or "?"), *(NOT_MEASURED,) * 3, why or NOT_MEASURED]
    between = " / ".join(part for part in space.between if part) or "—"
    return [
        str(page.get("n") or "?"),
        str(space.foot_px),
        str(space.air_px),
        str(space.hole_px),
        between,
    ]


def asked(pages: list[dict[str, Any]], wanted: str) -> tuple[list[dict[str, Any]], str]:
    """The pages a `--pages` selection names, and the line that says which it could not find.

    An empty table is the most expensive answer a reader can give: a lane that typed `--pages 99`
    and read `page 99 is fine` would have trusted a silence. So a selection that names a page the
    plan does not print says so, in the same words from both readers, and costs an exit 2.
    """
    keep = {int(one) for one in wanted.replace(",", " ").split() if one.isdigit()}
    chosen = pages if not keep else [page for page in pages if int(page.get("n") or 0) in keep]
    printed = {int(page.get("n") or 0) for page in pages}
    missing = sorted(keep - printed)
    if not missing:
        return chosen, ""
    ends = f"1..{max(printed)}" if printed else "no page"
    return chosen, f"unprinted  asked for {_list(missing)}, which this plan does not print ({ends})"


def _list(numbers: list[int]) -> str:
    """Numbers a person can read: `22, 28` and `1, 2, 3`."""
    return ", ".join(str(one) for one in numbers)


def json_row(row: dict[str, Any]) -> str:
    """One finding row as `kind code {params}`, with the keys in a fixed order.

    Sorted keys, because a row that printed its params in whatever order the JSON happened to
    hold them would make two runs over one plan diff.
    """
    params = row.get("params") or {}
    stated = json.dumps(params, sort_keys=True, ensure_ascii=False, separators=(", ", ": "))
    return f"{row.get('kind', '?')} {row.get('code', '?')} {stated}"
