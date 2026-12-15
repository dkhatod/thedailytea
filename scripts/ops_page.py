"""What each step's text means, and the page a person reads with coffee.

`scripts/ops.py` measures; this module decides what a person needs from what was measured. Split
from it at the 700-line budget: the loop and its subprocess plumbing are one responsibility, and
the five sections of the morning page are another. Every function here takes `Measure` objects and
returns text, so the page can be tested without running a single instrument.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from ops_types import (  # pyrefly: ignore[missing-import]
    BROKEN,
    BUDGET_S,
    OK,
    RED,
    UNMEASURED,
    Measure,
    Ran,
)

# --- what each step's text means for the page -------------------------------------------------
SELFTEST_REDS = re.compile(r"(\d+)\s+red", re.I)
SELFTEST_INSTRUMENTS = re.compile(r"(\d+)\s+instruments", re.I)
REDS_OPEN = re.compile(r"open[^\n]*?(\d+)", re.I)
BRIER = re.compile(r"Brier[^\n]*?([0-9]*\.[0-9]+)", re.I)


def selftest_facts(ran: Ran) -> dict[str, object]:
    """The two counts the page needs: how many instruments were judged, and how many are red.

    A green run prints no "N red(s)" line, which read as `NOT MEASURED (no count on the selftest
    summary)` for a run that had just proved every instrument answers. Zero is the right number
    when the target says `exit 0`; the absence of a red line is the count.
    """
    text = ran.text
    reds = SELFTEST_REDS.search(text)
    if reds:
        count: int | None = int(reds.group(1))
    elif ran.code == 0:
        count = 0
    else:
        count = None
    instruments = SELFTEST_INSTRUMENTS.search(text)
    return {
        "reds": count,
        "instruments": int(instruments.group(1)) if instruments else None,
        "summary": ran.tail(1),
    }


def reds_facts(ran: Ran) -> dict[str, object]:
    text = ran.text
    found = REDS_OPEN.search(text)
    return {"open": int(found.group(1)) if found else None, "summary": ran.tail(1)}


def claims_facts(ran: Ran) -> dict[str, object]:
    text = ran.text
    brier = BRIER.search(text)
    open_count = len([ln for ln in text.splitlines() if re.match(r"^\s*[A-Za-z0-9_.-]+/\S+\s", ln)])
    return {
        "brier": float(brier.group(1)) if brier else None,
        "open": open_count or None,
        "summary": ran.tail(1),
    }


# --- the page ---------------------------------------------------------------------------------
def three_numbers(measures: dict[str, Measure]) -> list[str]:
    """The three numbers that moved, and an honest absence for each one it could not read."""
    rows = []
    selftest = measures.get("selftest")
    if selftest and selftest.facts.get("reds") is not None:
        judged = selftest.facts.get("instruments")
        rows.append(
            f"instrument reds: {selftest.facts['reds']}"
            + (f" of {judged} judged" if judged is not None else "")
        )
    else:
        rows.append("instrument reds: NOT MEASURED (no count on the selftest summary)")
    reds = measures.get("reds")
    rows.append(
        "open reds: "
        + (
            str(reds.facts["open"])
            if reds and reds.facts.get("open") is not None
            else "NOT MEASURED (ledger printed no open count)"
        )
    )
    claims = measures.get("claims")
    rows.append(
        "claims Brier: "
        + (
            f"{claims.facts['brier']}"
            if claims and claims.facts.get("brier") is not None
            else "NOT MEASURED (no scored claim yet)"
        )
    )
    return rows


def escalations(measures: dict[str, Measure], queue: Measure, today: str) -> list[str]:
    """What needs the owner: one line each, with the reversible default and the date it takes.

    A default is only reversible if it moves nothing outside this tree: printing, keeping and
    measuring are all reversible; merging, reverting and deleting are not. Silence must never be
    approval, so every row names the day the default happens.
    """
    later = (datetime.fromisoformat(today) + timedelta(days=2)).date().isoformat()
    rows: list[str] = []
    ruler = measures.get("selftest")
    if ruler is not None and ruler.status == RED:
        # First, because every number below this page came from a ruler that failed. A stopped run
        # used to open with "0 landable of 0 ahead", which is a confident claim about a queue it
        # never measured -- the exact slop the standard bans.
        reds = ruler.facts.get("reds")
        rows.append(
            f"**The ruler is broken: {reds if isinstance(reds, int) else 'an instrument'}"
            f" red{'' if reds == 1 else 's'} at step 1, so the loop stopped and nothing below it "
            "was measured.** A red instrument is its owner's to fix; the loop will not touch it. "
            f"*If unanswered by {later}, I take option A:* fix the cheapest named instrument "
            "first (a stale manifest row costs one line; a crash costs a lane) and re-run "
            "`make ops`."
        )
    if queue.detail == "not reached":
        rows.append(
            "**The landing queue was not measured.** The loop stopped before step 2, so this "
            "page can say nothing about what is landable. *If unanswered by "
            f"{later}, I take option A:* run `make ops` again once the ruler is green; landing "
            "nothing in the meantime is reversible and landing on a guess is not."
        )
    else:
        landable = queue.facts.get("landable", 0)
        rows.append(
            f"**The landing queue: {landable} landable of "
            f"{queue.facts.get('candidates', 0)} ahead.** A merge is a person's decision and the "
            f"loop will not take it. *If unanswered by {later}, I take option A:* take "
            f"`land-batch`'s next six and paste their gates — the batch is the same six a person "
            f"would pick, and printing their gates is reversible; the merge stays the person's."
        )
    blocked = [
        r
        for r in queue.facts.get("rows", [])
        if isinstance(r, dict) and r.get("verdict") != "LANDABLE"
    ]
    if blocked:
        names = ", ".join(f"`{r['branch']}`" for r in blocked[:3])
        rows.append(
            f"**{len(blocked)} branch(es) ahead are not landable** ({names}). Why is on the queue "
            f"table. *If unanswered by {later}, I take option A:* leave them unlanded and rebase "
            f"none — a stale branch costs a review, a bad rebase costs the branch."
        )
    broken = [m for m in measures.values() if m.status == BROKEN]
    if broken:
        # First after the ruler row: a crashed instrument measured nothing, so the loop halted and
        # every number below this line is missing rather than wrong. "NOT MEASURED" reads as a
        # refusal to look; this one did look and fell over.
        rows.append(
            f"**The instrument is broken: "
            f"{', '.join('`' + m.key + '`' for m in broken)} crashed, so the loop halted.** Its "
            f"page carries the exception, not a measurement. *If unanswered by {later}, I take "
            f"option A:* fix the crash and re-run `make ops` — measuring with a broken instrument "
            f"spends a night on numbers nobody can use."
        )
    unmeasured = [m for m in measures.values() if m.status == UNMEASURED]
    if unmeasured:
        rows.append(
            f"**{len(unmeasured)} step(s) could not be measured** "
            f"({', '.join('`' + m.key + '`' for m in unmeasured)}). Each carries its reason above. "
            f"*If unanswered by {later}, I take option A:* keep the reason on the page and fix the "
            f"cheapest instrument first, not the loudest."
        )
    reds = measures.get("reds")
    if reds and reds.status == RED:
        rows.append(
            "**The reds ledger has an open or expired row.** Fixing it means touching a test or a "
            "ledger entry, and the loop will not edit either. *If unanswered by "
            f"{later}, I take option A:* leave the entry open and unchanged — an accepted red "
            "with an owner is not made greener by being deleted."
        )
    return rows


def what_ran(rows: list[Measure]) -> list[str]:
    """One line for what is green, then one line per step that is not.

    The page is read at 06:00 by someone deciding whether to open the laptop. Nine green rows all
    saying `ok` spend nine lines to say one thing; the reader needs the names of what answered and
    the reason for anything that did not. `--json` still carries every row in order.
    """
    green = [m for m in rows if m.status == OK]
    rest = [m for m in rows if m.status != OK]
    lines = []
    if green:
        lines.append(
            f"- green ({len(green)} of {len(rows)}): " + ", ".join(f"`{m.key}`" for m in green)
        )
    lines += [f"- `{m.key}` {m.status} {m.seconds:.1f} s — {m.detail}" for m in rest]
    return lines


def render(
    today: str,
    measures: list[Measure],
    queue: Measure,
    seconds: float,
    head: str,
    budget_note: str = "",
) -> str:
    """A page a person reads with coffee: 5 sections, one line per step, hard caps on the rows.

    The caps are the point. Every row exists (`--json` carries all of them), but the page keeps
    the three queue rows a lander can act on and the three owner rows a person must answer: a
    page that lists ten branches is a page nobody finishes, and this is read at 06:00 by someone
    deciding whether to open the laptop at all.
    """
    by_key = {m.key: m for m in measures}
    rows = [m for m in measures if m.key != "page"]
    worst = (
        BROKEN
        if any(m.status == BROKEN for m in rows)
        else RED
        if any(m.status == RED for m in rows)
        else UNMEASURED
        if any(m.status == UNMEASURED for m in rows)
        else OK
    )
    slowest = max(rows, key=lambda m: m.seconds) if rows else None
    page = by_key.get("page")
    written = f" · page {page.detail}" if page and page.facts.get("path") else ""
    lines = [
        f"# ops — {today} · verdict **{worst}** · {seconds:.0f} s of {BUDGET_S} s"
        + (f" · slowest `{slowest.key}` {slowest.seconds:.0f} s" if slowest else ""),
        f"`make ops` on `{head}` · queue {queue.detail} · merges nothing{written}",
        *([budget_note] if budget_note else []),
        "",
        "## What ran",
        *what_ran(rows),
        "",
        "## The three numbers that moved — " + " · ".join(three_numbers(by_key)),
        "",
    ]
    queue_rows = [r for r in queue.facts.get("rows", []) if isinstance(r, dict)]
    # Landable first: the morning question is "what can I land", and this page used to open with
    # three branches that cannot. Ordering is a decision about the reader, not about the branch.
    queue_rows.sort(key=lambda r: (r.get("verdict") != "LANDABLE", -int(r.get("ahead", 0))))
    shown, rest = queue_rows[:2], max(0, len(queue_rows) - 2)
    lines.append(
        "## The landing queue (measured, never merged) — "
        + (
            "not measured: the loop stopped before step 2"
            if queue.detail == "not reached"
            else f"{queue.facts.get('landable', 0)} landable of "
            f"{queue.facts.get('candidates', len(queue_rows))} ahead"
            + (f", +{rest} more in `--json`" if rest else "")
        )
    )
    for row in shown:
        # Cap the row: the third branch's git conflict dump ran to 800 characters and pushed the
        # owner's list off the page. The full text stays in `--json`, which is where a lander who
        # wants the conflict paths goes; the page keeps the decision.
        why = f"{row['merge']}, gates {row['gates']} ({row['gates_detail']})"
        if len(why) > 160:
            why = why[:157].rstrip(", ;") + "…"
        lines.append(f"- `{row['branch']}` — **{row['verdict']}**: {row['ahead']} ahead, {why}")
    lines += ["", "## What needs the owner"]
    escalations_ = escalations(by_key, queue, today)
    lines += [f"{i}. {row}" for i, row in enumerate(escalations_[:3], 1)]
    if len(escalations_) > 3:
        lines.append(f"4. +{len(escalations_) - 3} more in `--json`")
    return "\n".join(lines) + "\n"
