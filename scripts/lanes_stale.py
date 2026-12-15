"""How long a claim holds, and the one command that forgets it.

The ledger is advisory, so it must also be *expiring*: a claim older than the TTL, or made
by a lane process that is gone, protects nothing and sits there looking like protection.
This module is the clock and the verdict on it — how old a row is, when it lapses, whether
the lane behind it still exists — and `prune` is the only command that acts on that verdict.

A claim within ten minutes of its end is **still holding** and says so: two lanes lost a
claim mid-change because the row named only the start of the interval.

"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import lanes_ledger as ledger  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time

EXPIRY_WARN_MIN = 10.0


#: Characters of a blob id a line shows: enough to tell two apart, short enough to read twice.
def clock(started: str) -> str:
    """When it started, as a wall clock: the time today, the date and time otherwise."""
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return "an unreadable time"
    if start.date() == dt.date.today():
        return start.strftime("%H:%M")
    return start.strftime("%Y-%m-%d %H:%M")


def expiry(started: str, ttl: float) -> str:
    """When a claim stops holding, in the same clock it started in.

    The row printed `since 03:33` and never the other end, so a lane could not see that a 90
    minute claim would lapse before the work did; two claims expired mid-change in one night
    and protected nothing. Which end of the interval a lane needs is the one it is not at.
    """
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return "an unreadable time"
    return clock((start + dt.timedelta(minutes=ttl)).isoformat())


def expiring(claim: ledger.Claim, ttl: float) -> str:
    """The warning line for a live claim that lapses within `EXPIRY_WARN_MIN`, or nothing.

    Two lanes lost the protection of a claim mid-change in one night, one after five minutes of
    work: `--check` printed `since 03:12 (78m ago)` and never the other end of the interval, so
    nothing said the clock was about to run out. Advisory like the rest of the ledger: the path
    is still held, and the holder is the one who can restart the clock.
    """
    left = ttl - ledger.minutes_since(claim["started"])
    if left > EXPIRY_WARN_MIN:
        return ""
    return (
        f"expiring: {claim['lane']}'s claim lapses in {max(round(left), 0)} min "
        f"(expires {expiry(claim['started'], ttl)}) - "
        "release and re-claim to restart the clock"
    )


# --- forgetting --------------------------------------------------------------


def owner_note(claim: ledger.Claim, claims: list[ledger.Claim]) -> str | None:
    """Why no process is holding this claim — or None when a live, distinct process might be.

    `owner()` records the nearest non-wrapper ancestor, so every subagent of one session records
    the *same* harness pid (measured 14 Dec: six claims on pid 89513, four on 41754, both alive
    hours after their lanes died). A pid shared by more than one claim therefore proves nothing
    about any single lane, and the only process evidence this tool trusts is a pid one claim owns.
    """
    if claim.get("host") != ledger.HOST:
        return "another host, unjudgeable from this one"
    pid = claim["pid"]
    if not ledger.alive(pid):
        return "no process"
    sharing = sum(1 for other in claims if other.get("host") == ledger.HOST and other["pid"] == pid)
    return "no process of its own" if sharing > 1 else None


def recent_commit(claim: ledger.Claim, window: float) -> str | None:
    """The commit that says a lane was working, or `no commit`; None when it cannot be measured.

    A lane's own work is the commit that touches the paths it claimed, so that is the question
    asked. `--all` keeps *another* lane's commit to the same file as a reason to keep the claim:
    one false keep costs a question, one false prune costs the file a lane was writing.
    """
    since = (dt.datetime.now() - dt.timedelta(minutes=window)).isoformat(timespec="seconds")
    paths = list(claim["paths"])
    claimed_in = Path(str(claim.get("cwd") or ledger.ROOT))
    for checkout in (claimed_in, ledger.ROOT):
        if not checkout.is_dir():
            continue
        done = ledger.proc.run(
            (
                "git",
                "-C",
                str(checkout),
                "log",
                "--all",
                "--since",
                since,
                "--format=%ct",
                "-1",
                "--",
                *paths,
            )
        )
        if done.code != 0:
            continue
        newest = done.stdout.strip().splitlines()
        if not newest:
            return "no commit"
        minutes = (dt.datetime.now().timestamp() - int(newest[0])) / 60
        return f"commit {max(round(minutes), 0)} min ago"
    return None


def prune(ttl: float, window: float, dry_run: bool, lane: str | None) -> int:
    """Drop claims whose owner is gone — never on silence alone, and never without its age.

    The ledger held `claimed by recovery since 12:13` an hour after a watchdog killed that lane,
    and `--prune` could not have helped: it asked `alive(pid)`, and the pid was the harness every
    subagent shares. So a prune now wants witnesses, prints the age of every one it takes, and
    prints its reasoning for every one it keeps.
    """
    directory, files = ledger.ledger_files()
    if directory is None:
        return ledger.fail("no ledger: this is not a git checkout, or git cannot answer")
    claims, _ = ledger.read_claims(files)
    doomed: list[tuple[ledger.Claim, str]] = []
    for claim in claims:
        waited = round(ledger.minutes_since(claim["started"]))
        if lane and claim["lane"] == lane:
            print(f"kept {claim['lane']}: this lane's own claim")
            continue
        if waited > ttl:
            # The clock expired it. No witness can argue with an expiry, and the age is printed.
            doomed.append((claim, f"{waited} min, age over the {ttl:g} min TTL"))
            continue
        note = owner_note(claim, claims)
        if note is None:
            print(f"kept {claim['lane']}: a live process (pid {claim['pid']}) holds it")
            continue
        if not note.startswith("no process"):
            print(f"kept {claim['lane']}: {note}")
            continue
        commit = recent_commit(claim, window)
        if commit is None:
            print(f"kept {claim['lane']}: a commit could not be measured ({waited} min)")
            continue
        if commit != "no commit":
            print(f"kept {claim['lane']}: {commit}, so the lane was writing ({waited} min)")
            continue
        if note != "no process" and waited < window:
            # The pid is the shared harness, so it proves nothing about *this* lane: silence has to
            # last the whole budget before it counts. A lane reading 80 branches for 45 minutes
            # commits nothing and looks exactly like a dead one.
            print(f"kept {claim['lane']}: younger than the {window:g} min budget ({waited} min)")
            continue
        doomed.append((claim, f"{waited} min, {note}, {commit}"))
    if not doomed:
        print("no stale claims")
        return 0
    verb = "would prune" if dry_run else "pruned"
    for claim, why in doomed:
        if not dry_run:
            try:
                (directory / claim["source"]).unlink()
            except OSError as error:
                return ledger.fail(f"cannot prune {claim['source']}: {error}")
        print(f"{verb} {claim['lane']}: {why}")
    dry = " (dry run: nothing removed)" if dry_run else ""
    print(f"{verb} {len(doomed)} stale claim(s){dry}")
    return 0


# --- the command line -------------------------------------------------------
