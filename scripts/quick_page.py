"""The page a lane reads: one row per stage, its seconds, its state, and what it cannot see.

Split out of `scripts/quick.py` when that module reached the 700-line budget: the four stages, the
edges and the reasons each absence gets are one responsibility, and the rendering of them is
another. `quick.render` and `quick.FOOTER` are re-exported from there, so nothing that reads the
page has to know this module exists.

The rule the page is judged by: it is the altitude a lane reads, so it may not say `green` for a
stage the run exits 2 on, and it may not hide a verdict the run already holds. Both were defects
found by counting, not by reading: `green` on exit 2 (a stage that declined), and `RED` alone on a
stage that declined *and* had a red while the process exited 2.
"""

from __future__ import annotations

import traceback
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # a runtime import here would be a cycle: `quick` imports this module's page
    from quick import Stage  # pyrefly: ignore[missing-import] - same directory, on sys.path

# ------------------------------------------------------------------------------ the page


def render(stages: list[Stage], *, base: str, seconds: float) -> str:
    lines = [f"quick: base {base} · {len(stages)} stages · {seconds:.1f} s"]
    for stage in stages:
        # The row is the altitude a lane reads, so it may not say `green` for a stage the run
        # exits 2 on -- and it may not hide a verdict the run already holds either. The ladder:
        #   RED            a red, and if the stage *also* stopped measuring, the row says so after
        #                  it (both facts, never one -- a later red left `unmeasurable` set and the
        #                  row printed RED alone while the process exited 2);
        #   NOT MEASURED   a stage that declined and has no red of its own;
        #   skipped        a stage that ran its instrument zero times (`measured`), whatever prose
        #                  it printed under the row -- `skipped and not detail` read `green` on a
        #                  dirty tree and `skipped` on a clean one with one excluded candidate;
        #   green          everything else.
        stopped = f"  (and NOT MEASURED: {stage.unmeasurable})" if stage.unmeasurable else ""
        state = (
            "RED" + stopped
            if stage.reds
            else "NOT MEASURED"
            if stage.unmeasurable
            else "green"
            if stage.measured
            else "skipped"
        )
        over = " over-promise" if stage.seconds > stage.promise else ""
        # Only the stages with a sample carry a facet, so shape/static/sizes stay byte-identical.
        rule = f"ordered: {stage.rule}" if stage.rule else ""
        facet = "  ".join(one for one in (stage.sample, rule) if one)
        lines.append(
            f"  {stage.name:<8}{stage.seconds:>6.1f} s  of {stage.promise:>4.0f} s{over:<14} "
            f"{state}{f'  {facet}' if facet else ''}"
        )
        for one in stage.skipped:
            lines.append(f"    skipped: {one}")
        for one in stage.detail:
            lines.append(f"    {one}")
        for one in stage.reds:
            lines.append(f"    RED: {one}")
    return "\n".join(lines)


FOOTER = (
    "quick: cannot see a logic bug, a cross-cutting change, anything under scripts/ or harness/ "
    "(coverage_collect._SOURCE_PREFIXES is backend/app + frontend/src only, so those files can "
    "never have an edge), the frontend type gate, or a red that was already on the base"
)


#: The code a crash exits with. `2` is the legend's "could not be measured", which stays true; the
#: word on the page is what tells a refusal from a broken instrument.
BROKEN_EXIT = 2


def crash_line(exc: BaseException) -> str:
    """The verdict a crash prints: one line, the word `broken`, and the exception's own summary.

    `make` erases the exit code (any failed recipe is 2), so the word is the only contract a loop
    can read; the traceback goes to stderr for the person, never into the classified line. A crash
    is not a refusal: an instrument that fell over measured nothing (LAW-QUEUE 41, 57).
    """
    summary = traceback.format_exception_only(type(exc), exc)[-1].strip().splitlines()[0]
    return f"quick: exit {BROKEN_EXIT} — broken: {summary[:160]}"


def last_line(output: str) -> str:
    for line in reversed(output.splitlines()):
        if line.strip():
            return line.strip()[:200]
    return ""
