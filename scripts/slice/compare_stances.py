"""Two stances on the same frozen material, side by side, as numbers a reviewer can compare.

The question this answers (owner, 2026-11-11): *"compare the same frozen material in Broadside and
Signal, in the real reader: an opening and representative continuation at each width, with
provenance and stress measurements."* The verdict is not here — the reader is. This is the artifact:
what each stance prints, what each page holds, and what each page could not take.

**Every number is an estimate pass.** These plans are cut with `intent.pagination`'s estimates and
no rendered evidence (`rendered_pages`, `device_heights` and DOM block costs are all absent), so a
height here is arithmetic on text length, not a page that was drawn. The label travels on every row
(`"pass": "estimate"`) so a reader of the artifact cannot mistake one for the other.

**The stance is explicit, never chosen.** Every plan is built with `plan_shapes(stance=…)`, so the
difference between two plans is the stance and nothing else — no chooser, no history, no fitting.

    PYTHONPATH=backend uv run python scripts/slice/compare_stances.py --write

`--write` regenerates `docs/studies/stance-comparison.json` and `.md`. `--plans <dir>` also writes
surface-ready `plan-a4.json` / `plan-phone.json` per material and stance, which the real reader
draws with `?plans=<dir>&stance=<name>`. It writes no plan by default, because
`harness-local/slice/out/` is shared with a build another agent may be running.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.composition.intent import build_intent, surface_plan  # noqa: E402
from app.composition.intent.pages import SequenceError  # noqa: E402
from app.composition.intent.steps import MONOTONE_RUN, monotone_runs  # noqa: E402
from app.composition.intent.voice import plan_shapes  # noqa: E402
from app.composition.stance import STANCE_DIR, Stance, load_stance  # noqa: E402

FIXTURES: Final = ROOT / "scripts" / "slice" / "fixtures"
FREEZE: Final = ROOT / "harness-local" / "freeze"
REPORT: Final = ROOT / "docs" / "studies" / "stance-comparison"

#: The two stances under comparison, in the order the report reads them.
STANCES: Final[tuple[str, ...]] = ("broadside", "signal")
#: One day of many sources (`mixed-day` is the fixture's own name), and one day of one long read.
MATERIALS: Final[tuple[str, ...]] = ("mixed-day", "long-read")
SHAPES: Final[tuple[str, ...]] = ("a4", "phone")

#: The low end of the band this comparison's own `broadside` row states for a multi-column body.
#: Named for the source: it is Broadside's declared number, not the paper's law.
BROADSIDE_FLOOR: Final = 30

STEP_2: Final = "page.next-story-refused"
#: The step codes a short page can carry, and what each says (`steps.step_for`).
SHORT_CODES: Final[dict[str, str]] = {
    STEP_2: "the next story's opening would not fit",
    "page.opening-carried": "the opening it did carry",
    "page.paced-short": "the material is spent",
    "page.laid-out-short": "the paginator's own break",
    "page.deeper": "a page deeper in the paper: it continues, nothing opens here",
}


def material_for(name: str) -> tuple[dict, str]:
    """The frozen material, and where it came from: the freeze first, then the tracked fixture."""
    for path in (FREEZE / name / "material.json", FIXTURES / f"{name}.json"):
        if path.exists():
            return json.loads(path.read_text()), str(path.relative_to(ROOT))
    raise SystemExit(f"no material {name!r}: neither a freeze nor a fixture has it")


def band_for(stance: Stance, columns: int) -> list[int]:
    """The character band the stance declares for a page of `columns`: its own, not the paper's."""
    return list(stance.measure.characters if columns == 1 else stance.measure.characters_multi)


def roles(plan: dict, stance: Stance) -> dict[str, dict[str, Any]]:
    """Per role: the columns it draws, the characters it holds, and the band that puts it in.

    A phone is one column by the device, not by the stance (`stance.measure.derive_body_grid` offers
    the format one count), so its column is measured and is **not** held to the paper's band: the
    stance's list is a statement about a sheet.
    """
    paper = plan["geometry"]["format"] != "phone"
    rows: dict[str, dict[str, Any]] = {}
    for page in plan["pages"]:
        grid = page.get("grid")
        if not grid:
            continue
        band = band_for(stance, grid["columns"]) if paper else None
        row = rows.setdefault(
            page["role"],
            {
                "columns": grid["columns"],
                "characters": grid["characters"],
                "band": band,
                "in_band": (band[0] <= grid["characters"] <= band[1]) if band else None,
                "pages": 0,
                "page_numbers": [],
            },
        )
        row["pages"] += 1
        row["page_numbers"].append(page["number"])
        if (row["columns"], row["characters"]) != (grid["columns"], grid["characters"]):
            row["varies"] = True
    return dict(sorted(rows.items()))


def short_pages(plan: dict) -> list[dict[str, Any]]:
    """Every page that ends short, and the price the plan charged for the opening it lost.

    Step 2 is the one the review is about: the page had room, the next story wanted its opening, and
    the row states `needed_px` against `free_px`. The other codes are recorded beside it, because a
    page that is short for another reason must not be read as step 2.
    """
    rows: list[dict[str, Any]] = []
    for page in plan["pages"]:
        step = page.get("step") or {}
        code = step.get("code")
        if not code:
            continue
        rows.append(
            {
                "page": page["number"],
                "role": page["role"],
                "columns": page["grid"]["columns"],
                "code": code,
                "what": SHORT_CODES.get(code, code),
                "used_px": step.get("used_px"),
                "room_px": step.get("room_px"),
                "free_px": step.get("free_px"),
                "free_share": step.get("share"),
                "opening_needed_px": step.get("needed_px"),
                "opening_lines": step.get("lines"),
                "next_item": step.get("next_item"),
            }
        )
    return rows


def runs(plan: dict) -> list[dict[str, Any]]:
    """`review.monotone`, quoted as the run of pages it names and how long it is."""
    return [
        {"shape": row["shape"], "pages": row["pages"], "length": len(row["pages"])}
        for row in monotone_runs(plan["pages"])
    ]


def representative(plan: dict) -> dict[str, Any]:
    """The pages to show a reader: the opening, and a continuation in the middle of a run."""
    longest = max(runs(plan), key=lambda row: row["length"], default=None)
    middle = None if longest is None else longest["pages"][len(longest["pages"]) // 2]
    return {"opening": 1, "continuation": middle}


def side(name: str, shape: str, material: str, data: dict, source: str) -> dict[str, Any]:
    """One stance on one material at one width, built explicitly and reported as estimates."""
    stance = load_stance(STANCE_DIR / f"{name}.toml")
    base = {
        "stance": name,
        "label": stance.label,
        "thesis": stance.thesis,
        "shape": shape,
        "material": material,
        "pass": "estimate",
        "provenance": {
            "material": source,
            "material_sha256": hashlib.sha256(
                json.dumps(data, sort_keys=True).encode()
            ).hexdigest()[:16],
            "stance_file": f"backend/app/composition/stance/data/{name}.toml",
        },
    }
    try:
        sequence = plan_shapes(data, (shape,), stance=name)[shape]
    except SequenceError as refused:
        return {
            **base,
            "refused": {
                # `SequenceError.reason` is the one author of its `{kind, code, params}` shape.
                **refused.reason,
            },
        }

    plan = surface_plan(build_intent(data, shape=shape, sequence=sequence), shape=shape)
    drawn = roles(plan, stance)
    narrowest = min(drawn.values(), key=lambda row: row["characters"], default=None)
    printed = [page for page in plan["pages"] if page.get("regions")]
    return {
        **base,
        "provenance": {
            **base["provenance"],
            "format": plan["geometry"]["format"],
            "plan_material_sha256": plan.get("material_sha256"),
            "note": "no rendered page, no DOM measurement, no device height: heights are estimates",
        },
        "sheets": len(plan["pages"]),
        "content_pages": len([page for page in printed if page["role"] != "close"]),
        "printed_pages": [page["number"] for page in printed],
        "grid": {
            "columns": plan["body_grid"]["columns"],
            "column_w": plan["body_grid"]["column_w"],
            "characters": plan["body_grid"]["characters"],
            "band": plan["body_grid"]["rule"],
            "gutter": plan["body_grid"]["gutter"],
            "tried": plan["body_grid"]["tried"],
        },
        "roles": drawn,
        "monotone": {"threshold": MONOTONE_RUN, "runs": runs(plan)},
        "short_pages": short_pages(plan),
        "narrowest_column": narrowest,
        "representative": representative(plan),
        "overflow_px": max([page["overflow_px"] for page in plan["pages"]] or [0]),
        "gestures": plan["stance"]["gestures"],
        "plan": plan,
    }


def _grid_of(row: dict[str, Any]) -> str:
    return f"{row['grid']['columns']} x {row['grid']['characters']}"


def differences(pair: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """What differs between the two stances, and which differences are not the stance's own.

    The distinction the review caught us getting wrong: a number that moves because the *plan*
    reached different roles, or because the edition is a sheet shorter, is not a fact about the
    measure. Each row says which it is, from the two plans' own rows.
    """
    left, right = pair["broadside"], pair["signal"]
    refused = [row["refused"] for row in (left, right) if "refused" in row]
    if refused:
        return {"refused": refused}

    stance: dict[str, Any] = {}
    not_the_stance: dict[str, Any] = {}

    for role in sorted(set(left["roles"]) | set(right["roles"])):
        one, two = left["roles"].get(role), right["roles"].get(role)
        if one is None or two is None:
            not_the_stance.setdefault("role coverage", {})[role] = {
                "broadside": one is not None,
                "signal": two is not None,
            }
        elif (one["columns"], one["characters"]) != (two["columns"], two["characters"]):
            stance[f"{role} page"] = (
                f"{one['columns']} x {one['characters']} -> "
                f"{two['columns']} x {two['characters']}"
            )

    if left["sheets"] != right["sheets"]:
        not_the_stance["sheet count"] = (
            f"{left['sheets']} -> {right['sheets']}: the paginator breaks where this column count "
            "lets it, so the count follows the grid; it is not a second decision"
        )

    left_lengths = [row["length"] for row in left["monotone"]["runs"]]
    right_lengths = [row["length"] for row in right["monotone"]["runs"]]
    if left_lengths != right_lengths:
        stance["monotone"] = (
            f"runs {left_lengths or 'none'} -> {right_lengths or 'none'}: the shape moved with the "
            "grid, and the length with the number of pages the run covers"
        )
        not_the_stance["monotone length"] = (
            "the same content pages, so an unequal run is the grid's doing"
            if left["content_pages"] == right["content_pages"]
            else f"{left['content_pages']} vs {right['content_pages']} content pages: the run "
            "length follows the page count, not the measure"
        )

    same: list[str] = []
    if left["sheets"] == right["sheets"]:
        same.append(
            f"the estimated sheet count and content pages: {left['sheets']} sheets, "
            f"{left['content_pages']} content pages in both"
        )
    if sorted(left["roles"]) == sorted(right["roles"]):
        same.append(
            "the role sequence: the same roles in both, so nothing here is role coverage"
        )
    left_step2 = [row["page"] for row in left["short_pages"] if row["code"] == STEP_2]
    right_step2 = [row["page"] for row in right["short_pages"] if row["code"] == STEP_2]
    if left_step2 != right_step2:
        stance["openings refused (step 2)"] = {"broadside": left_step2, "signal": right_step2}
        prices = {
            row["stance"]: sorted(
                {row_["opening_needed_px"] for row_ in row["short_pages"]
                 if row_["code"] == STEP_2 and row_["opening_needed_px"] is not None}
            )
            for row in (left, right)
        }
        def _price(values: list[float]) -> str:
            return ", ".join(f"{value:g}px" for value in values) or "no opening priced"

        not_the_stance["which sheet refuses it"] = (
            f"an opening costs {_price(prices['broadside'])} in broadside and "
            f"{_price(prices['signal'])} in signal — its price is the body's line, not the column "
            "count. What moves is the sheet, because the room on each page moved"
        )
    else:
        same.append(
            "the priced refusals: the same pages refuse an opening "
            + (f"({left_step2})" if left_step2 else "(none on either)")
        )
    if left["overflow_px"] == right["overflow_px"]:
        same.append(
            f"as estimated, neither edition overflows its box (max {left['overflow_px']}px)"
        )
    if left["grid"]["columns"] == right["grid"]["columns"]:
        same.append(
            f"the column count: {_grid_of(left)} in both plans, because this width offers one "
            "column. That is all it states — whether colour, typography or devices differ is a "
            "question about the rendered page, and a phone comparison would have to show it"
        )
    return {"differs_by_stance": stance, "not_the_stance": not_the_stance, "same": same}


def stress(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The narrowest column each stance draws, against the band it declares. A risk, not a comfort.

    No number here says a column reads well. It says the column is inside the band the stance wrote,
    and how much room that band leaves — a **design risk until a human reads it**.
    """
    found: list[dict[str, Any]] = []
    for row in rows:
        if "refused" in row or not row["narrowest_column"]:
            continue
        narrow = row["narrowest_column"]
        band = narrow["band"]
        low = band[0] if band else narrow["characters"]
        found.append(
            {
                "stance": row["stance"],
                "shape": row["shape"],
                "material": row["material"],
                "columns": narrow["columns"],
                "narrowest_characters": narrow["characters"],
                "band": band,
                "margin_to_floor": round(narrow["characters"] - low, 1) if band else None,
                "in_band": narrow["in_band"],
                # The 30 is the low end of the band the comparison's own `broadside` row states —
                # `docs/paper-north-star.md` treats a measured range as guidance to test, not as a
                # universal floor, so it is not cited as one here.
                "broadside_band_floor": BROADSIDE_FLOOR if narrow["columns"] > 1 else None,
                "below_broadside_band": round(narrow["characters"] - BROADSIDE_FLOOR, 1)
                if narrow["columns"] > 1
                else None,
                "verdict": (
                    "one column at this width in both plans: the column count is the device's, and "
                    "a phone comparison of colour, typography and devices needs the rendered page"
                    if row["shape"] == "phone"
                    else "design risk until a human reads it"
                ),
            }
        )
    return found


def build() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    pairs: dict[str, Any] = {}
    for material in MATERIALS:
        data, source = material_for(material)
        for shape in SHAPES:
            pair = {name: side(name, shape, material, data, source) for name in STANCES}
            key = f"{material}/{shape}"
            pairs[key] = {
                "same_material": pair["broadside"]["provenance"]["material_sha256"]
                == pair["signal"]["provenance"]["material_sha256"],
                **differences(pair),
            }
            rows.extend(pair[name] for name in STANCES)
    return {
        "schema": "stance-comparison/1",
        "pass": "estimate",
        "note": (
            "Two stances, explicit and never chosen, on the same frozen material, both shapes. "
            "Every height is an estimate: no page here was drawn or measured."
        ),
        "monotone_threshold": MONOTONE_RUN,
        "pairs": pairs,
        "rows": [{key: value for key, value in row.items() if key != "plan"} for row in rows],
        "stress": stress(rows),
        "plans": {
            f"{row['material']}/{row['shape']}/{row['stance']}": row["plan"]
            for row in rows
            if "plan" in row
        },
    }


def _dash(value: Any) -> str:
    """A number, or `n/a` where the width makes the question the device's, not the stance's."""
    return "n/a" if value is None else str(value)


def lead_risk(stress: list[dict[str, Any]]) -> list[str]:
    """The one sentence the stress table exists to say, with each number's source named."""
    for row in stress:
        if row["stance"] == "signal" and row["shape"] == "a4":
            return [
                (
                    f"The narrowest column is {row['narrowest_characters']} characters: "
                    f"{row['margin_to_floor']:+} above the floor this stance declares "
                    f"({row['band'][0]}), and {abs(row['below_broadside_band'])} below the "
                    f"{row['broadside_band_floor']} the comparison's Broadside band uses."
                )
            ]
    return []


def _in_band(narrow: dict[str, Any]) -> str:
    """The band verdict as words: a phone has no band to be inside or outside of."""
    verdict = narrow.get("in_band")
    return "n/a (phone)" if verdict is None else ("yes" if verdict else "no")


def _run_label(row: dict[str, Any]) -> str:
    found = row["monotone"]["runs"]
    if not found:
        return "none"
    return ", ".join(
        f"[{item['shape'][0]}x{item['shape'][1]}] {item['length']}p p{item['pages'][0]}"
        for item in found
    )


def table(rows: list[dict[str, Any]]) -> list[str]:
    """The rendered table: one row per stance per width, as the numbers a reviewer can diff."""
    out = [
        "| material | width | stance | sheets | content | grid | band | narrowest | in band | "
        "monotone | step-2 refusals | max overflow |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        if "refused" in row:
            out.append(
                f"| {row['material']} | {row['shape']} | {row['stance']} | "
                f"refused by name: `{row['refused']['code']}` | | | | | | | | |"
            )
            continue
        narrow = row["narrowest_column"] or {}
        step2 = [
            item["page"] for item in row["short_pages"] if item["code"] == STEP_2
        ]
        out.append(
            "| {material} | {shape} | {stance} | {sheets} | {content} | {grid} | {band} | "
            "{narrow} | {in_band} | {run} | {step2} | {over} |".format(
                material=row["material"],
                shape=row["shape"],
                stance=row["stance"],
                sheets=row["sheets"],
                content=row["content_pages"],
                grid=_grid_of(row),
                band=row["grid"]["band"],
                narrow=narrow.get("characters"),
                in_band=_in_band(narrow),
                run=_run_label(row),
                step2=step2 or "none",
                over=row["overflow_px"],
            )
        )
    return out


def _rows_for(report: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
    material, shape = key.split("/")
    return {
        row["stance"]: row
        for row in report["rows"]
        if row["material"] == material and row["shape"] == shape
    }


def render(report: dict[str, Any]) -> str:
    """The study as a page: what was compared, the table, the roles, the refusals, the risk."""
    rows = report["rows"]
    lines = [
        "# Two stances on the same material: Broadside and Signal",
        "",
        "> **Estimate pass.** No page here was drawn or measured. Every height is",
        "> `intent.pagination.estimate_height`'s arithmetic on the block's own text, and every "
        "number",
        "> about reading comfort is a **design risk until a human reads the page**. The plans the",
        "> manager's rendered round draws are the ones this script writes with `--plans`.",
        "",
        "Two voices — `broadside` (two columns) and `signal` (three) — on the **same frozen",
        "material**, built explicitly and never chosen, so the stance is the one difference",
        "between two rows **in the numbers this table states, and in nothing else**. Those are the",
        "**reported** sheet count, the role sequence, the measure each role draws, the monotone",
        "run and the priced refusals. They are not the same page contents, and they are not the",
        "drawing: a stance also declares ink, paper, accent and devices, and none is measured.",
        "So on `mixed-day` A4 the honest sentence is *the estimated sheet count, the roles and",
        "the priced refusals match, and the measure differs* — not \"the measure, not the",
        "edition\". `mixed-day` is the tracked fixture (nine items, many sources); `long-read` is",
        "the frozen corpus (four items, one read of 4,450 words). A hole in the table is a day a",
        "stance refused, named by its own code.",
        "",
        "## The numbers",
        "",
        "`grid` is the edition's reading page as columns x characters per column. `band` is the "
        "range",
        "the stance declares for that count. `narrowest` is the tightest column any page draws, "
        "and",
        "the run is `review.monotone` — the content pages the edition itself reports as one shape.",
        "",
        *table(rows),
        "",
        "## What each stance prints, role by role",
        "",
    ]
    for key, pair in report["pairs"].items():
        lines += [
            f"### {key}",
            "",
            "| role | stance | columns | characters | band | pages |",
            "|---|---|---|---|---|---|",
        ]
        for name, row in _rows_for(report, key).items():
            if "refused" in row:
                continue
            for role, found in row["roles"].items():
                lines.append(
                    f"| {role} | {name} | {found['columns']} | {found['characters']} | "
                    f"{found['band'] or 'n/a (phone)'} | {found['pages']} |"
                )
        lines += ["", f"**Same material in both rows: {pair.get('same_material')}.**", ""]
        differs = pair.get("differs_by_stance") or {}
        lines.append(
            "**Differs, and it is the stance's:** "
            + ("; ".join(f"{what} — {how}" for what, how in differs.items()) or "nothing") + "."
        )
        lines.append("")
        elsewhere = pair.get("not_the_stance") or {}
        lines.append(
            "**Does not differ:** " + ("; ".join(pair.get("same") or []) or "nothing") + "."
        )
        lines.append("")
        lines.append(
            "**Differs, and it is not the stance's:** "
            + (
                "; ".join(
                    f"{what} — {how if isinstance(how, str) else json.dumps(how, sort_keys=True)}"
                    for what, how in elsewhere.items()
                )
                or "nothing"
            )
            + "."
        )
        lines.append("")

    lines += [
        "## Pages that end short, and the price of the opening they could not take",
        "",
        "Step 2 of `ADR-0071` amendment 01 §3: the page had room, the next story wanted its "
        "opening,",
        "and the row states `opening_needed_px` against `free_px`. The other codes are beside it,",
        "because a page short for another reason must not be read as step 2.",
        "",
        "| material | width | stance | page | role | code | free px | opening needs px | lines |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        if "refused" in row:
            continue
        for short in row["short_pages"]:
            lines.append(
                f"| {row['material']} | {row['shape']} | {row['stance']} | {short['page']} | "
                f"{short['role']} | `{short['code']}` | {short['free_px']} | "
                f"{short['opening_needed_px'] if short['opening_needed_px'] is not None else '-'}"
                f" | {short['opening_lines'] if short['opening_lines'] is not None else '-'} |"
            )

    lines += [
        "",
        "## Stress: the narrowest column, against the band the stance declares",
        "",
        "A measurement, not a comfort claim, and each number names its source. *margin to that "
        "floor*",
        "is the distance from the low end of **the band that stance declares for itself** (26 for",
        "`signal`). *vs Broadside's 30* is the low end of **the band this comparison's own",
        "`broadside` row states**, [30, 45] — a number Broadside declares, not a floor the paper",
        "requires: `docs/paper-north-star.md` makes reading comfort non-negotiable and leaves a",
        "measured range to be tested at the viewport and the reader's own settings, not treated as",
        "universal. Whether a column tires the eye is the human's answer, not this table's.",
        "",
        *lead_risk(report["stress"]),
        "",
        "| stance | width | material | columns | characters | band it declares | "
        "margin to that floor | vs Broadside's 30 | verdict |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in report["stress"]:
        lines.append(
            f"| {row['stance']} | {row['shape']} | {row['material']} | {row['columns']} | "
            f"{row['narrowest_characters']} | {_dash(row['band'])} | "
            f"{_dash(row['margin_to_floor'])} | {_dash(row['below_broadside_band'])} | "
            f"{row['verdict']} |"
        )

    lines += [
        "",
        "## The pages a reader should be shown",
        "",
        "An opening and a representative continuation, read from the plan's own numbering: the "
        "first",
        "sheet, and the middle page of the longest run of one grid.",
        "",
        "| material | width | stance | opening | continuation |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        if "refused" in row:
            continue
        lines.append(
            f"| {row['material']} | {row['shape']} | {row['stance']} | "
            f"{row['representative']['opening']} | {row['representative']['continuation']} |"
        )
    lines += [
        "",
        "Open them in the real reader at",
        "`scripts/slice/surface/index.html?plans=<dir>&stance=<name>`: above 760px the surface "
        "draws",
        "`plan-a4.json`, below it `plan-phone.json`, and the plan picks the measure (no sheet is",
        "scaled). `--plans <dir>` writes those directories; nothing is written by default, because",
        "`harness-local/slice/out/` is shared.",
        "",
        "## Provenance",
        "",
        "| material | width | stance | material sha256 | stance file | pass |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        if "refused" in row:
            continue
        prov = row["provenance"]
        lines.append(
            f"| {row['material']} | {row['shape']} | {row['stance']} | "
            f"`{prov['material_sha256']}` | `{prov['stance_file']}` | {row['pass']} |"
        )
    sources = sorted({row["provenance"]["material"] for row in rows if "provenance" in row})
    lines += [
        "",
        f"Materials read, by path: {', '.join(f'`{path}`' for path in sources)}.",
        "",
        "`mixed-day` is tracked under `scripts/slice/fixtures/`. `long-read` is read from",
        "`harness-local/freeze/long-read/material.json`, which is **not tracked**: a checkout "
        "without",
        "it prints the fixture rows only, and the missing rows are a checkout fact, not a result.",
        "",
        "The `material_sha256` above is this script's own digest of the material it read; the "
        "plan's",
        "own `material_sha256` is in the JSON beside it.",
        "",
        "## The question this study leaves open",
        "",
        "*does Signal's narrower A4 measure and visual treatment make the same material more",
        "compelling without making it harder to read?*",
        "",
        "> **Unanswerable from estimates.** This study measures columns, characters, sheets, roles",
        "> and prices; it does not measure a page. *Compelling* needs a reader in front of the",
        "> rendered edition, and *harder to read* needs that reader on the same material at both",
        "> measures. The rendered round is the manager's, and it is gated on two fixes in flight.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="write the report under docs/studies/")
    parser.add_argument(
        "--plans", type=Path, default=None, help="also write surface-ready plans here"
    )
    args = parser.parse_args(argv)

    report = build()
    text = render(report)
    if args.write:
        # The plans are the reader's payload, not the comparison: `--plans` writes them, and a
        # report that carried eight full plans would be unreadable as a diff.
        stated = {key: value for key, value in report.items() if key != "plans"}
        REPORT.with_suffix(".json").write_text(
            json.dumps(stated, indent=2, sort_keys=True, default=str) + "\n"
        )
        REPORT.with_suffix(".md").write_text(text + "\n")
        print(f"wrote {REPORT.with_suffix('.json').relative_to(ROOT)} and .md")
    if args.plans:
        args.plans.mkdir(parents=True, exist_ok=True)
        for key, plan in report["plans"].items():
            material, shape, name = key.split("/")
            target = args.plans / f"{material}-{name}"
            target.mkdir(parents=True, exist_ok=True)
            (target / f"plan-{shape}.json").write_text(json.dumps(plan, indent=2) + "\n")
        print(f"wrote {len(report['plans'])} plans under {args.plans}")
    if not args.write and not args.plans:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
