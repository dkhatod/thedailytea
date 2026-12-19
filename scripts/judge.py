"""Judge a stored plan: the critic's numbers, in about a second, with no compose and no shot.

The question this answers is the one every art lane paid a compose for: *what does the critic say
about the paper I already have?* The plan on disk holds it — the fit search's `badness`, one row
per decision the composer took, and every page's boxes — and until this command nothing read it
back, so a second question about one plan cost another 90-180 s.

    make judge PLAN=harness-local/cache/compose/<key>/day-2026-12-01-a4.json
    make judge ARGS="--plan shots/plan-a4.json --pages 22,28 --rule cover"

A station bundle works in place of a per-frame plan; a bundle holding several frames needs
`--frame`. What the file does not carry is printed `NOT MEASURED` with the reason and never as a
zero (`plan_reader`, "what it cannot see, it says").

What it cannot see: it does not re-run the critic. A rule needs the editorial plan, the facts and
the style beside the page plan, and a stored plan carries none of them — that is why the composer
writes its decisions onto the plan (`PagePlan.findings`) in the first place. A station bundle
carries the critic's tally too, and only there does the `critic` line state it.

Exit code: 0 every asked fact was measured, 1 the file is not a readable plan, 2 a fact the plan
does not carry. It decides nothing about the tree, so no gate runs it: `make explain ARGS=judge`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import plan_reader  # pyrefly: ignore[missing-import]
from plan_reader import NOT_MEASURED, Stored  # pyrefly: ignore[missing-import]

LEGEND = "0 every asked fact measured; 1 the file is not a plan; 2 a fact the plan does not carry"


def readings(stored: Stored, *, pages: str = "", rule: str = "") -> tuple[list[str], int]:
    """The report for one stored plan, and the exit its absences earn."""
    absent = False
    lines = [f"plan      {stored.path}"]
    edition = " · ".join(
        part
        for part in (
            stored.day or "",
            f"frame {stored.frame}" if stored.frame else "",
            f"{len(stored.pages)} page(s)",
            f"edition {stored.plan.get('edition_id')}" if stored.plan.get("edition_id") else "",
            _step(stored),
        )
        if part
    )
    lines.append(f"edition   {edition or NOT_MEASURED}")
    if stored.badness is None:
        absent = True
        lines.append(
            f"badness   {NOT_MEASURED} (the plan states no `badness`: it was stored before the "
            "fit search recorded its cost, or it is a synthetic plan)"
        )
    else:
        lines.append(f"badness   {stored.badness:.1f}")
    rows = stored.findings()
    if rows is None:
        absent = True
        lines.append(
            f"findings  {NOT_MEASURED} (the plan carries no `findings` field, so it recorded no "
            "decisions — which is not the same as recording none)"
        )
        rows = ()
    else:
        lines.append(f"findings  {len(rows)} row(s) the composer wrote")
    lines.extend(_critic(stored))
    table, spaced = _air(stored, pages)
    absent = absent or not spaced
    lines.extend(table)
    lines.extend(_rows(rows, rule))
    return lines, (0 if not absent else 2)


def _step(stored: Stored) -> str:
    """The edition-wide scale the fit search kept, when the plan states it."""
    value = stored.plan.get("scale_step")
    return f"scale step {value:g}" if isinstance(value, int | float) else ""


def _critic(stored: Stored) -> list[str]:
    """The critic's own tally when the file carries one, and the truth when it does not."""
    report = stored.report
    if not report:
        return [
            f"critic    {NOT_MEASURED} (a per-frame plan stores the edition's `badness` alone; a "
            "station bundle carries the critic's report beside it)"
        ]
    failed = " · ".join(f"{rule} {count}" for rule, count in (report.get("by_rule") or {}).items())
    worst = report.get("worst_page")
    return [
        f"critic    {report.get('findings', NOT_MEASURED)} row(s) of the critic's own · "
        f"{failed or 'no rule failed'}" + (f" · worst page {worst}" if worst is not None else "")
    ]


def _air(stored: Stored, pages: str) -> tuple[list[str], bool]:
    """The three air numbers per page, from the engine's one owner of them."""
    spaces, why = plan_reader.air(stored.plan)
    chosen, unprinted = plan_reader.asked(stored.pages, pages)
    found = [plan_reader.air_row(page, spaces.get(int(page.get("n") or 0)), why) for page in chosen]
    measured = bool(spaces) and len(found) == len(chosen) and not unprinted
    headers = ["page", "foot", "air", "hole", "the hole stands between"]
    table = plan_reader.table(headers, found, right=(0, 1, 2, 3))
    return ["", *([unprinted] if unprinted else []), *table], measured


def _rows(rows: tuple[dict[str, object], ...], rule: str) -> list[str]:
    """Every decision the composer recorded, or the ones a `--rule` needle names."""
    needle = rule.strip().casefold()
    kept = [
        row
        for row in rows
        if not needle or needle in f"{row.get('kind')} {row.get('code')}".casefold()
    ]
    head = f"findings  {len(kept)} of {len(rows)}" if needle else f"findings  {len(rows)}"
    return ["", f"{head}:", *(f"  {plan_reader.json_row(row)}" for row in kept)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Judge a stored page plan, offline.")
    parser.add_argument("--plan", required=True, help="a station bundle or a per-frame plan file")
    parser.add_argument("--frame", default="", help="the frame to read inside a bundle")
    parser.add_argument("--pages", default="", help="pages to report, comma separated (all)")
    parser.add_argument("--rule", default="", help="keep only findings whose kind or code matches")
    args = parser.parse_args(argv)
    try:
        stored = plan_reader.read(Path(args.plan), args.frame or None)
    except plan_reader.Unreadable as error:
        print(f"judge: {error}", file=sys.stderr)
        print(f"judge: exit 1 — {LEGEND}", file=sys.stderr)
        return 1
    lines, code = readings(stored, pages=args.pages, rule=args.rule)
    print("\n".join(lines))
    print(f"judge: exit {code} — {LEGEND}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
