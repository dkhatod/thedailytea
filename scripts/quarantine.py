"""A flaky test gets a deadline, not an exemption: the quarantine ledger, read and written.

`make flake-test` names the flake and files a fix brief; nothing stopped the known flake failing
runs meanwhile, and an inbox of fix briefs is where things go to die. So a flaky test is written
down in `harness/quarantine.toml` — nodeid, one sentence of why, the date it expires, and the run
that first showed it — and the suite skips it until that date. An exemption that never expires is
territory; one that does is a reminder (`docs/decisions.md`, 14 December).

    make flake-quarantine NODEID="<path>::<test>" WHY="why" DAYS=14
    make flake-quarantine ARGS=--list      # what is held, and when it lapses
    uv run pytest backend/tests            # a held entry skips, the reason naming ledger and date

The semantics live here, once, for the suite and for `verdict`:

- `expires` is the **last day the test may be skipped**. The day after it the entry is not an
  exemption: the test runs, and if it fails the failure is real. Nothing has to run for that to
  happen, so no daemon can be stale about it and no expiry needs enforcing by hand.
- The ledger is **validated on read**. A missing reason, a date written as prose, or a key nobody
  reads is refused rather than honoured: a policy file that silently ignores a line is a policy
  nobody can check. For the same reason a suite whose ledger cannot be read refuses to run
  instead of quietly un-quarantining everything (the one failure direction that hides a flake).
- The **writer refuses** a nodeid no test matches, a duration past `MAX_DAYS`, and an empty
  reason, so the ledger cannot fill with entries that say nothing or never lapse. Renewing an
  entry keeps the `first_seen` run, so the diff shows the deadline moving and the evidence not.

Exit contract: **0** wrote or listed · **2** refused, with what and how to fix it.
`TDTOBS_QUARANTINE` names another ledger: a test probe parameter (as `TDTOBS_TEST_TIMEOUT_SECONDS`
is), not a reader setting.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
#: The ledger is in the repository, not `.cache/`: flakiness is a fact about the code, and CI
#: must see the same exemptions a laptop does.
LEDGER = REPO_ROOT / "harness" / "quarantine.toml"
EXIT_OK, EXIT_REFUSED = 0, 2
#: A month is the longest a test may be held without a new decision: past that, silence.
MAX_DAYS = 30
KEYS = ("nodeid", "why", "expires", "first_seen")
PYTEST = ["uv", "run", "pytest"]


class Refusal(Exception):
    """The ledger, or the request to change it, cannot be honoured — say what and how to fix it."""


@dataclass(frozen=True)
class Entry:
    """One quarantined test: what, why, until when, and the run that first showed it."""

    nodeid: str
    why: str
    expires: dt.date
    first_seen: str

    def held(self, today: dt.date) -> bool:
        """Held while today is on or before the expiry date: that date is the last day."""
        return today <= self.expires


@dataclass(frozen=True)
class Ledger:
    """Every entry, and the name a reader knows the file by (repo-relative where it is in one)."""

    entries: tuple[Entry, ...] = ()
    name: str = "harness/quarantine.toml"

    def for_node(self, nodeid: str) -> Entry | None:
        return next((one for one in self.entries if one.nodeid == nodeid), None)

    def held(self, today: dt.date) -> tuple[Entry, ...]:
        return tuple(one for one in self.entries if one.held(today))

    def expired(self, today: dt.date) -> tuple[Entry, ...]:
        return tuple(one for one in self.entries if not one.held(today))

    def count(self, today: dt.date) -> str:
        """`3 quarantined (1 expired)` — every ledger entry, and how many no longer excuse a run.

        The first number is the ledger's size, not the number still held: an entry does not
        leave the file when its date passes, it stops being an exemption, so `(1 expired)`
        says how much of that number is now running for real.
        """
        return f"{len(self.entries)} quarantined ({len(self.expired(today))} expired)"

    def reason(self, entry: Entry) -> str:
        """What a skipped test says: this ledger, one sentence of why, and the deadline."""
        return f"quarantined until {entry.expires.isoformat()} by {self.name}: {entry.why}"


def label(path: Path) -> str:
    """The ledger as a reader names it: repo-relative when it is in the repository."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def parse(text: str, name: str = "harness/quarantine.toml") -> Ledger:
    """The ledger, validated: anything this reader cannot honour is a refusal, never a skip."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as bad:
        raise Refusal(f"{name}: not TOML: {bad}") from None
    unknown = set(data) - {"quarantined"}
    if unknown:
        raise Refusal(f"{name}: {', '.join(sorted(unknown))} is not a table this reads")
    entries: list[Entry] = []
    for index, row in enumerate(data.get("quarantined", []), start=1):
        where = f"{name}: entry {index}"
        if not isinstance(row, dict):
            raise Refusal(f"{where} is not a table")
        extra = set(row) - set(KEYS)
        if extra:
            raise Refusal(f"{where} has {', '.join(sorted(extra))}, which nothing reads")
        missing = [key for key in KEYS if key not in row]
        if missing:
            raise Refusal(f"{where} has no {', '.join(missing)}")
        for key in ("nodeid", "why", "first_seen"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise Refusal(f"{where}: {key} is empty")
        if "::" not in row["nodeid"]:
            raise Refusal(f"{where}: nodeid has no '::', so it can never match a test")
        expires = row["expires"]
        if isinstance(expires, str):  # a hand-written `expires = "2026-12-20"` reads the same
            try:
                expires = dt.date.fromisoformat(expires)
            except ValueError:
                expires = row["expires"]
        if not isinstance(expires, dt.date) or isinstance(expires, dt.datetime):
            raise Refusal(f"{where}: expires is {expires!r}, not a date like 2026-12-20")
        entries.append(Entry(row["nodeid"].strip(), row["why"].strip(), expires, row["first_seen"]))
    return Ledger(tuple(entries), name)


def ledger_path() -> Path:
    """The ledger under test when a probe names one, the repository's otherwise."""
    return Path(os.environ.get("TDTOBS_QUARANTINE") or LEDGER)


def read(path: Path | None = None) -> Ledger:
    """The ledger at `path` (default: the repository's), validated. A missing file is empty."""
    where = Path(path) if path is not None else ledger_path()
    name = label(where)
    if not where.is_file():
        return Ledger((), name)
    return parse(where.read_text(encoding="utf-8"), name)


HEADER = """\
# Quarantined tests: a flaky test gets a deadline, not an exemption.
#
# Read by `conftest.py` (a held entry skips the test, with this file and its date in the
# reason) and by `make verdict`, which prints the count. `expires` is the LAST day the test
# may be skipped; the day after it the test runs and a failure is a failure.
#
#   make flake-quarantine NODEID="<path>::<test>" WHY="one sentence" DAYS=14
#   make flake-quarantine ARGS=--list
#
# Edit by hand if you like, in this format: a line this reader cannot honour (no reason, an
# unknown key, a date in prose) refuses the whole run rather than being quietly ignored.
"""


def render(entries: Sequence[Entry]) -> str:
    """The ledger as written: one table per entry, sorted, in the format `parse` reads."""
    blocks = [
        f"[[quarantined]]\n"
        f"nodeid = {json.dumps(one.nodeid)}\n"
        f"why = {json.dumps(one.why)}\n"
        f"expires = {one.expires.isoformat()}\n"
        f"first_seen = {json.dumps(one.first_seen)}\n"
        for one in sorted(entries, key=lambda one: one.nodeid)
    ]
    return HEADER + ("\n" + "\n".join(blocks) if blocks else "")


def add(
    entries: Sequence[Entry],
    nodeid: str,
    why: str,
    days: int,
    *,
    today: dt.date,
    first_seen: str,
) -> tuple[Entry, ...]:
    """The entries with this one recorded: a renewal keeps the run that first showed it."""
    fresh = Entry(nodeid, why.strip(), today + dt.timedelta(days=days), first_seen)
    return (*[one for one in entries if one.nodeid != nodeid], fresh)


# --- the command: it refuses what it cannot record ----------------------------


def days_of(raw: str | None) -> int:
    """`DAYS`, validated: a deadline is a number of days, and renewing is a new decision."""
    try:
        days = int(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        raise Refusal(f"DAYS is {raw!r}, not a number of days: e.g. DAYS=14") from None
    if not 1 <= days <= MAX_DAYS:
        raise Refusal(f"DAYS must be 1..{MAX_DAYS}: {days} is past the maximum")
    return days


def collects_node(nodeid: str) -> bool:
    """Whether pytest collects this nodeid: the check that keeps a typo out of the ledger."""
    sys.path.insert(0, str(REPO_ROOT))
    from harness.core import ids, proc  # pyrefly: ignore[missing-import]

    file = nodeid.split("::")[0]
    if not (REPO_ROOT / file).is_file():
        raise Refusal(f"no test file at {file}")
    done = proc.run([*PYTEST, file, "--collect-only", "-q", "-p", "no:randomly"], cwd=REPO_ROOT)
    found = {
        f"{file}::{ids.parse(line).address}" for line in done.stdout.splitlines() if "::" in line
    }
    return nodeid in found


def print_listing(ledger: Ledger, today: dt.date) -> None:
    """What is held, why, and when it lapses — the command that makes an exemption visible."""
    if not ledger.entries:
        print(f"{ledger.name}: no quarantined tests")
        return
    for one in sorted(ledger.entries, key=lambda one: (one.expires, one.nodeid)):
        if one.held(today):
            state = f"held until {one.expires} ({(one.expires - today).days} day(s) left)"
        else:
            state = f"EXPIRED {one.expires}: the test runs for real"
        print(f"  {state}\n    {one.nodeid}\n    why: {one.why} (first seen {one.first_seen})")
    print(f"\n{ledger.count(today)} in {ledger.name}")


def parser() -> argparse.ArgumentParser:
    said = argparse.ArgumentParser(
        prog="scripts/quarantine.py",
        description="Hold a flaky test with a deadline: skip it until then, never after.",
    )
    said.add_argument("--nodeid", help="the test, as pytest prints it: path::name")
    said.add_argument("--why", help="one sentence: what makes it flaky")
    said.add_argument("--days", help=f"how long it may be held, 1..{MAX_DAYS}")
    said.add_argument("--run", help="the run that first showed it (default: today and HEAD)")
    said.add_argument("--list", action="store_true", help="what is held, and when it lapses")
    said.add_argument("--ledger", help="another ledger (a probe); default harness/quarantine.toml")
    return said


def first_seen_of(run: str | None, today: dt.date) -> str:
    """The run that first showed the flake: named when the caller knows, else this one."""
    if run and run.strip():
        return run.strip()
    sys.path.insert(0, str(REPO_ROOT))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    head = proc.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=REPO_ROOT)
    return f"{today.isoformat()} {head.stdout.strip() or 'unknown'}"[:80]


def main(
    argv: Sequence[str],
    *,
    collects: Callable[[str], bool] = collects_node,
    today: dt.date | None = None,
) -> int:
    """Write, renew or list one entry; print what happened, or why it refused."""
    args = parser().parse_args(list(argv))
    when = today or dt.date.today()
    path = Path(args.ledger) if args.ledger else ledger_path()
    try:
        ledger = read(path)  # a ledger that cannot be read refuses before anything is written
        if args.list:
            print_listing(ledger, when)
            return EXIT_OK
        nodeid = (args.nodeid or "").strip()
        if not nodeid:
            raise Refusal(
                'no NODEID: name the test as pytest prints it, e.g. NODEID="<path>::<test>"'
            )
        why = (args.why or "").strip()
        if not why:
            raise Refusal(
                "no WHY: a quarantine with no reason is territory, and nobody can act on it; "
                'one sentence, e.g. WHY="fails about one run in ten under xdist"'
            )
        days = days_of(args.days)
        known = ledger.for_node(nodeid)
        seen = known.first_seen if known else first_seen_of(args.run, when)
        if not collects(nodeid):
            raise Refusal(f"no test matches {nodeid}: copy the nodeid pytest prints for it")
        entries = add(ledger.entries, nodeid, why, days, today=when, first_seen=seen)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(entries), encoding="utf-8")
    except Refusal as refusal:
        print(f"refused: {refusal}")
        return EXIT_REFUSED
    fresh = next(one for one in entries if one.nodeid == nodeid)
    was = f" (renewed: was until {known.expires})" if known else ""
    print(f"quarantined {nodeid} until {fresh.expires} ({days} day(s)){was}")
    print(f"  in {label(path)}; see all of them with: make flake-quarantine ARGS=--list")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
