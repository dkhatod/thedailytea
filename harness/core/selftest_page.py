"""The page `selftest` prints, and the exit code that goes with it. One responsibility, one file.

`harness/core/selftest.py` runs and grades instruments; this module says what a run **found**, in
the words a lane pastes. It moved here when the merge of the widened scan (`scripts/` counted as
commands) with the `home.HOME_ENV` rename took the runner past its 700-line budget: a merge keeps
both paragraphs, so the file gave up the half that can be read without running anything.

Two rules survive the move because they are the reason this half exists at all:

* `exit_code` is 2 before it is anything else — a gate cannot vouch for a tree it did not measure.
* the page names every absence (`NOT ON THIS TREE`, `EXCLUDED` with its matched paths,
  `UNREGISTERED (new)`) rather than counting it: a reader who remembers `make who` finds out why it
  cannot run, not nothing.

Runtime imports point the other way, like `registry.py`: `selftest.py` imports this module, this
module imports nothing back except types, under `TYPE_CHECKING`.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from harness.core.selftest import Manifest, Outcome


class Report:
    """The page and the exit code. `dirty` short-circuits to 2: no run vouches for a dirty tree."""

    def __init__(
        self,
        manifest: Manifest,
        rows: list[Outcome],
        unregistered: tuple[str, ...],
        dirty: tuple[str, ...] = (),
        seconds: float = 0.0,
        note: str = "",
        phantom: tuple[str, ...] = (),
        excluded_matched: tuple[str, ...] = (),
    ) -> None:
        self.manifest = manifest
        self.rows = rows
        self.unregistered = unregistered
        self.dirty = dirty
        self.seconds = seconds
        self.note = note
        self.phantom = phantom
        self.excluded_matched = excluded_matched

    def exit_code(self) -> int:
        if self.dirty:
            return 2
        if self.unregistered or self.phantom or any(r.reds or r.unmeasured for r in self.rows):
            return 1
        return 0


def render(report: Report, *, brief: bool = False) -> str:
    """The page, and with `brief` the grep a reader actually runs.

    A brief page carries the header, then only rows that are red or could not look, then the names
    of the manual rows - never the green rows and never a manual reason, because six reasons are
    over a kilobyte and the reader who wants one asks for the page that prints it. Red text is
    clipped shorter here, and the full page keeps it at the length it always had.
    """
    if report.dirty:
        named = "\n".join(f"  {path}" for path in report.dirty[:10])
        more = "" if len(report.dirty) <= 10 else f"\n  (+{len(report.dirty) - 10} more)"
        return (
            f"selftest: DIRTY TREE, {len(report.dirty)} path(s) modified — nothing measured\n"
            f"{named}{more}\nselftest: exit 2 — a gate cannot vouch for a tree it did not measure"
        )
    rows = report.rows
    answered = sum(1 for r in rows if r.answer)
    refused = sum(1 for r in rows if r.refuse)
    invoked = sum(1 for r in rows if r.invoked)
    manual = sum(1 for r in rows if r.accepted)
    plural = "" if len(rows) == 1 else "s"
    head = (
        f"selftest: {len(rows)} instrument{plural} · {answered} answer · {refused} refuse"
        + (
            f" ({manual} manual)"
            if manual and brief
            else (f" ({manual} manual, reasons printed)" if manual else "")
        )
        + f" · {invoked} invoked · {report.seconds:.1f} s"
        + (
            f" · {len(report.manifest.registered)} registered, not judged"
            if report.manifest.registered
            else ""
        )
    )
    lines = [head]
    shown = [r for r in rows if r.reds or r.unmeasured] if brief else rows
    cap = 30 if brief else 150
    for outcome in shown:
        flag = ""
        # The row's own column already says `answer ✗`; repeating it in the flag spends bytes that
        # the cause needs, and the cause is the part a reader cannot deduce from the columns.
        cause = outcome.reds[0] if outcome.reds else ""
        if brief and cause.startswith("answer ✗ "):
            cause = cause.removeprefix("answer ✗ ")
        if outcome.reds:
            flag = "  <-- " + cause[:cap]
        elif outcome.unmeasured:
            # Its own class, in its own words: this row did not find a broken tree, it could not
            # look. Painted as a red it read exactly like `answer ✗` (the review's finding).
            flag = "  <-- NOT MEASURED (not a red): " + outcome.unmeasured[0][:cap]
        slow = " slow:" if outcome.seconds > 20 else ""
        invoker = f"manual: {outcome.accepted}" if outcome.accepted else (outcome.invoked or "—")
        refused = "accepted" if outcome.row.invalid.triggered else ("✓" if outcome.refuse else "✗")
        lines.append(
            f"  {outcome.row.name:<18}{outcome.seconds:>5.1f} s{slow}  "
            f"answer {'✓' if outcome.answer else '✗'}  "
            f"refuse {refused}  invoked: {invoker}{flag}"
        )
        for red in outcome.reds[1:]:
            if brief:
                break
            lines.append(f"  {'':<18}{'':>7}  {red}")
        for gap in outcome.unmeasured[1:]:
            if brief:
                break
            lines.append(f"  {'':<18}{'':>7}  NOT MEASURED: {gap}")
        if outcome.refuse_note and not brief:
            lines.append(
                f"  {'':<18}{'':>7}  refuse accepted (no cheap falsifier): {outcome.refuse_note}"
            )
    if brief:
        manuals = [r.row.name for r in rows if r.accepted]
        if manuals:
            lines.append(f"  manual, reasons on --full: {', '.join(manuals)}")
    if report.manifest.unlanded and not brief:
        lines.append(f"  NOT ON THIS TREE ({len(report.manifest.unlanded)}):")
        for absent in report.manifest.unlanded:
            first, *rest = absent.where.splitlines() or [""]
            lines.append(f"    {absent.name} — {first.strip()}")
            lines.extend(f"      {line.strip()}" for line in rest if line.strip())
    for problem in report.phantom:
        lines.append(f"  PHANTOM: {problem}")
    for exclusion in report.manifest.excluded:
        if brief:
            continue
        hits = [p for p in report.excluded_matched if Path(p).match(exclusion.glob)]
        named = ", ".join(hits) if hits else "no path (stale row)"
        lines.append(f"  EXCLUDED ({len(hits)}): {exclusion.glob} — {named}")
    for path in report.unregistered:
        lines.append(f"  UNREGISTERED (new): {path} (entry point found, no manifest row)")
    if report.note:
        lines.append(f"  {report.note}")
    gaps = sum(len(r.unmeasured) for r in rows)
    verdict = (
        "all green"
        if report.exit_code() == 0
        else f"{len(report.unregistered) + len(report.phantom) + sum(len(r.reds) for r in rows)}"
        " red(s)" + (f" · {gaps} NOT MEASURED (not a red)" if gaps else "")
    )
    lines.append(f"selftest: exit {report.exit_code()} — {verdict}")
    if brief:
        kinds = []
        if report.manifest.unlanded:
            kinds.append(f"{len(report.manifest.unlanded)} not on this tree")
        if report.manifest.excluded:
            kinds.append(f"{len(report.manifest.excluded)} excluded")
        if kinds:
            lines.append(f"selftest: {' · '.join(kinds)}: ARGS=--full")
    return "\n".join(lines)
