"""Why this page ended here: the page-end funnel, read from a stored plan in about a second.

Two lanes independently wrapped `flow/page_end.fill_last_page` to answer that question, and both
had to discover the same trap by hand. The composer already records the answer on the plan it
wrote — `Page.desk`, `Page.slack_px`, `Page.air`, every box, and in `PagePlan.findings` one row per
offer the ladder took or refused (`page_end.band_form`, `page_end.band_rationed`,
`page_end.designed_air`, `page_end.coda_refused`, `page_end.own_picture`) — so the funnel is a read,
not a trace, and this command is the one reader of it.

    make page-end PLAN=harness-local/cache/compose/<key>/day-2026-12-01-a4.json
    make page-end ARGS="--plan <bundle>.json --frame phone --pages 21,22,28,29"

One line per page and frame: the desk it is, whether its run ended (and the page that carries it
on), its end mark, its interior air, the unprinted material of its desk, the share the ladder
measured, the outcome it chose and the foot it left. A station bundle carries the editorial plan
beside the frames and answers `desk_unprinted`; a bare per-frame plan does not, and says so.

**The number that moved.** A ladder row names a page by number, and that number is the page the
plan had when the row was written. It is not a key: one desk can own several holes (on 1 Dec a4,
`desk:news` owned pages 14, 21 and 28), and the function runs once per arrangement candidate, so a
number taken out of a trace and matched to a plan by hand is how the "7 pages off" trap was made.
So a row is matched to the page that holds its ink by owner **and** number, and where the two
disagree the report prints `offset=<final-row> (p<row>→p<final>)` — the distance, with its rule in
the header, never a constant. Two owners state a page's foot (`Page.slack_px` from the fill and
`geometry.measured_slack` behind `plan_reader.air`); when they disagree both numbers print.

What it cannot see: a plan carries no git sha and no compose key of its own, so the cache
directory's input key is the nearest fact and is printed as such; and `desk_unprinted` is exact
only from a station bundle. A field the file does not carry prints `NOT MEASURED` with the reason
and exits `2`, never as a zero (`plan_reader`, "what it cannot see, it says").

Exit code: 0 every asked fact was measured, 1 the file is not a readable plan, 2 a fact the plan
does not carry. It decides nothing about the tree, so no gate runs it: `make explain ARGS=page-end`.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import plan_reader  # pyrefly: ignore[missing-import]
from plan_reader import NOT_MEASURED, Stored  # pyrefly: ignore[missing-import]

from app.curated.contracts.page_plan import Page, PagePlan  # pyrefly: ignore[missing-import]
from app.curated.flow.pages.page_end_hole import (  # pyrefly: ignore[missing-import]
    continues,
    desk_items,
    printed_items,
)

LEGEND = "0 every asked fact measured; 1 the file is not a plan; 2 a fact the plan does not carry"

#: The rule a reader needs before it trusts an offset, printed once under the header.
RULE = (
    "a ladder row names a page by number, and one desk can own several holes, so a row is matched "
    "to the page that holds its ink by owner and number; `offset` is the distance between them, "
    "printed only when it is not 0"
)

#: The compose cache names its entry by this key: day, engine sha, corpus, overlay and style.
KEY = re.compile(r"[0-9a-f]{16,}")

#: The ladder's own codes, in the order the fill writes them: the last word on a page is the air.
BAND = "page_end.band_form"
RATIONED = "page_end.band_rationed"
STATED = "page_end.designed_air"
OTHER = ("page_end.coda_refused", "page_end.own_picture", "page_end.band_unplaced")


def rows_of(stored: Stored) -> tuple[dict[str, Any], ...]:
    """The composer's decision rows, or none: a plan stored before `findings` recorded nothing."""
    return stored.findings() or ()


def _page_row(row: dict[str, Any]) -> int | None:
    """The page a ladder row names, as the row states it."""
    page = (row.get("params") or {}).get("page")
    return page if isinstance(page, int) else None


def _share(row: dict[str, Any]) -> float | None:
    """The share of the page the row measured as a hole, when it measured one."""
    value = (row.get("params") or {}).get("hole_share")
    return float(value) if isinstance(value, int | float) else None


def owner_of(page: Page) -> str:
    """The token the ladder names this page by: the read that closed on it, or `desk:<id>`.

    `fill_last_page` takes a page's owner from its end mark first and its desk second, so a reader
    that wants the rows about a page must take it the same way round.
    """
    story = next(
        (one.item_id for one in page.primitives if one.end_mark is not None and one.item_id), None
    )
    return str(story) if story else (f"desk:{page.desk}" if page.desk else "")


def ink_owners(page: Page) -> set[str]:
    """The owners whose band printed on this page: the band's own group names each one."""
    return {
        (one.group_id or "").split("band:", 1)[1]
        for one in page.primitives
        if "band:" in (one.group_id or "")
    }


def _num(value: Any) -> str:
    """A share as the composer rounded it: `0.47`, never `0.46999999999999997`."""
    return f"{value:g}" if isinstance(value, float) else str(value)


def ladder(
    page: Page, rows: tuple[dict[str, Any], ...], printed_on: dict[str, list[int]]
) -> tuple[str, int | None, int | None, bool]:
    """The outcome the ladder reached for one page, the page its row names, and the ink's page.

    The outcome is the row that names this page and whose ink is on it: the band that printed wins
    over the forms that were refused, then the air the page stated wins over the refusal that sent
    the band elsewhere — and that refusal is printed as the air's cause, because "this page keeps
    47 % of its room" is only a decision when it says what it turned down.

    A `chosen` row that names a page with no band ink is the trap this reader exists for: the row
    recorded a page the plan later renumbered or a pool that later went elsewhere, so the answer
    says the band is not here *and* names the page that carries it. The fourth value is whether a
    fact the page should have stated is absent (never a silent zero).
    """
    number = page.n
    owners = ink_owners(page)
    mine = [row for row in rows if _page_row(row) == number]
    chosen = next(
        (
            row
            for row in reversed(rows)
            if row.get("code") == BAND
            and (row.get("params") or {}).get("cause") == "chosen"
            and (
                (row.get("params") or {}).get("item") in owners
                if owners
                else _page_row(row) == number
            )
        ),
        None,
    )
    if chosen is not None:
        params = chosen["params"]
        item = params.get("item")
        carried = printed_on.get(str(item)) or []
        if number in carried:
            form = params.get("form")
            return f"band_form({form},cause=chosen)", _page_row(chosen), number, False
        if not carried:
            nowhere = "band_form({},cause=chosen) NOT PRINTED (no page carries its band)"
            return nowhere.format(params.get("form")), _page_row(chosen), None, True
        return (
            f"band_form({params.get('form')},cause=chosen) NOT PRINTED HERE (on p{carried[0]})",
            _page_row(chosen),
            carried[0],
            False,
        )
    if owners:
        return "band(printed,form=NOT MEASURED)", None, None, True
    stated = next((row for row in reversed(mine) if row.get("code") == STATED), None)
    refused = next((row for row in reversed(mine) if row.get("code") == RATIONED), None)
    if stated is not None:
        share = _num(stated["params"].get("air_share"))
        cause = f",cause={(refused or {}).get('params', {}).get('cause')}" if refused else ""
        return f"designed_air({share}{cause})", _page_row(stated), None, False
    if refused is not None:
        cause = refused["params"].get("cause")
        return f"band_rationed({cause})", _page_row(refused), None, False
    other = next((row for row in reversed(mine) if row.get("code") in OTHER), None)
    if other is not None:
        params = other.get("params") or {}
        name = str(other.get("code")).rsplit(".", 1)[-1]
        return f"{name}({params.get('cause', '')})", _page_row(other), None, False
    return f"{NOT_MEASURED} (the ladder wrote no row naming this page)", None, None, True


def elsewhere(page: Page, rows: tuple[dict[str, Any], ...]) -> list[int]:
    """The other pages of this page's owner: the holes one row matched by owner would conflate."""
    owners = ink_owners(page) or {owner_of(page)} - {""}
    named = [row for row in rows if (row.get("params") or {}).get("item") in owners]
    pages = {_page_row(row) for row in named} - {None, page.n}
    return sorted(one for one in pages if one is not None)


def _slack(page: Page, space: Any) -> str:
    """The foot the fill left, and the air measure beside it when the two owners disagree."""
    stated = page.slack_px
    if space is None:
        return (
            f"{stated}" if isinstance(stated, int) else f"{NOT_MEASURED} (no geometry to measure)"
        )
    if not isinstance(stated, int) or stated == space.foot_px:
        return str(space.foot_px)
    return f"{stated}(air-measure {space.foot_px})"


def _unprinted(page: Page, paper: PagePlan, stored: Stored, printed: set[str]) -> tuple[str, bool]:
    """`desk_items - printed` for this page's desk, and why it is absent when it is."""
    if not page.desk:
        return "— (no desk owns this page)", False
    if stored.desks is None:
        return f"{NOT_MEASURED} (no editorial plan in this file: see `desks`)", True
    owned = desk_items(stored.desks, page.desk)
    if not owned:
        return f"{NOT_MEASURED} (the editorial plan names no desk {page.desk!r})", True
    return str(len(owned - printed)), False


def _run(paper: PagePlan | None, carried: dict[int, int] | None, page: Page) -> str:
    """Whether this page's run ended, and the page a reader turns to when it did not."""
    if paper is None or carried is None:
        return f"{NOT_MEASURED} (the plan fails the page-plan contract, so no run is readable)"
    if page.n in carried:
        return f"no(next p{carried[page.n]})"
    flowing = any(
        (one.group_id or "").split(":")[0] in ("body", "tail") and one.item_id
        for one in page.primitives
    )
    return "yes" if flowing else "—(no run flows here)"


def _key(path: Path) -> str:
    """The compose cache key the file was read from, when its path still names one."""
    found = KEY.search(str(path))
    return (
        f"{found.group(0)} (the cache's input key: day · engine sha · corpus · overlay · style)"
        if found
        else ""
    )


def _numbers(numbers: list[int]) -> str:
    """Pages a person can read: `p22, p28`, so the token reads as a page and not a digit."""
    return ", ".join(f"p{one}" for one in numbers)


def readings(stored: Stored, *, pages: str = "") -> tuple[list[str], int]:
    """The funnel for one stored plan, one line per page, and the exit its absences earn."""
    absent = False
    rows = rows_of(stored)
    lines = [f"page-end  {stored.path}"]
    step = stored.plan.get("scale_step")
    edition = " · ".join(
        part
        for part in (
            stored.day or "",
            f"frame {stored.frame}" if stored.frame else "",
            f"{len(stored.pages)} page(s)",
            f"scale step {step:g}" if isinstance(step, int | float) else "",
        )
        if part
    )
    lines.append(f"edition   {edition or NOT_MEASURED}")
    lines.append(f"provenance {_provenance(stored)}")
    key = _key(stored.path)
    lines.append(f"key       {key or NOT_MEASURED + ' (the path names no compose key)'}")
    desks = (
        f"{len(stored.desks)} desk(s) from the station bundle's editorial plan"
        if stored.desks is not None
        else f"{NOT_MEASURED} ({stored.desks_why})"
    )
    lines.append(f"desks     {desks}")
    lines.append(f"rule      {RULE}")

    spaces, why = plan_reader.air(stored.plan)
    try:
        paper = PagePlan.model_validate(stored.plan)
    except ValueError:
        paper = None
    carried = continues(paper) if paper is not None else None
    printed = printed_items(paper) if paper is not None else set()
    chosen, unprinted = plan_reader.asked(stored.pages, pages)
    if unprinted:
        absent = True
        lines.append(unprinted)
    body: list[str] = []
    listed = PagePlan.model_validate(stored.plan).pages if paper is not None else ()
    by_number = {one.n: one for one in listed}
    printed_on: dict[str, list[int]] = {}
    for one in listed:
        for owner in sorted(ink_owners(one)):
            printed_on.setdefault(owner, []).append(one.n)
    for page in chosen:
        number = int(page.get("n") or 0)
        contract = by_number.get(number)
        if contract is None:
            stated_why = why or "no boxes"
            miss = (
                f"p{number} {stored.frame or '?'}  {NOT_MEASURED} "
                f"(the plan fails the page-plan contract: {stated_why})"
            )
            body.extend([miss, "        " + NOT_MEASURED])
            absent = True
            continue
        outcome, row_page, ink_page, missing = ladder(contract, rows, printed_on)
        absent = absent or missing
        measured = {_share(row) for row in rows if _page_row(row) == number}
        share = sorted(one for one in measured if one is not None)
        stated = (
            "|".join(_num(value) for value in share)
            if share
            else (f"{NOT_MEASURED} (no row naming this page measured a hole)")
        )
        absent = absent or not share
        unprinted_cell, unprinted_absent = _unprinted(contract, paper, stored, printed)  # type: ignore[arg-type]
        absent = absent or unprinted_absent
        space = spaces.get(number)
        air = f"{space.air_px}px" if space is not None else f"{NOT_MEASURED} ({why or 'no boxes'})"
        absent = absent or space is None
        mark = "end" if any(one.end_mark is not None for one in contract.primitives) else "none"
        body.append(
            f"p{number} {stored.frame or '?'}  desk={contract.desk or '—'}"
            f"  run-ended={_run(paper, carried, contract)}  mark={mark}"
            f"  air={air}  desk_unprinted={unprinted_cell}"
        )
        second = [f"hole_share={stated}", f"ladder={outcome}"]
        if row_page is not None and ink_page is not None and row_page != ink_page:
            second.append(f"offset={ink_page - row_page:+d} (p{row_page}→p{ink_page})")
        second.append(f"final_slack={_slack(contract, space)}")
        others = elsewhere(contract, rows)
        if others:
            second.append("same-owner " + _numbers(others))
        body.append("        " + "  ".join(second))
    return [*lines, "", *body], (0 if not absent else 2)


def _provenance(stored: Stored) -> str:
    """The build the bytes came from: the plan's own versions, and the sha it does not carry."""
    stated = stored.plan.get("provenance")
    if not isinstance(stated, dict):
        return f"{NOT_MEASURED} (the plan states no provenance)"
    parts = [
        f"engine {stated.get('engine')} {stated.get('engine_version')}",
        f"style {stated.get('style_name')} {stated.get('style_version')}",
    ]
    versions = stated.get("contract_versions")
    if isinstance(versions, dict) and versions:
        parts.append(" · ".join(f"{name} {version}" for name, version in sorted(versions.items())))
    parts.append(
        f"no git sha {NOT_MEASURED} "
        "(a stored plan carries none; the compose key is the nearest fact)"
    )
    return " · ".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read a stored page plan's page-end funnel.")
    parser.add_argument("--plan", required=True, help="a station bundle or a per-frame plan file")
    parser.add_argument("--frame", default="", help="the frame to read inside a bundle")
    parser.add_argument("--pages", default="", help="pages to report, comma separated (all)")
    args = parser.parse_args(argv)
    try:
        stored = plan_reader.read(Path(args.plan), args.frame or None)
    except plan_reader.Unreadable as error:
        print(f"page-end: {error}", file=sys.stderr)
        print(f"page-end: exit 1 — {LEGEND}", file=sys.stderr)
        return 1
    lines, code = readings(stored, pages=args.pages)
    print("\n".join(lines))
    print(f"page-end: exit {code} — {LEGEND}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
