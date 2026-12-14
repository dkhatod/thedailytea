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
import os

import lanes_ledger as ledger

DEFAULT_TTL_MIN = 90.0
#: Code paths one claim may hold. Documentation is recorded without consuming a slot.

EXPIRY_WARN_MIN = 10.0


#: Characters of a blob id a line shows: enough to tell two apart, short enough to read twice.
def alive(pid: int) -> bool:
    """A process that exists, whether or not this user may signal it."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False
    return True


# --- what may be claimed -----------------------------------------------------


def minutes_since(started: str) -> float:
    """How long ago a claim started; a clock that cannot be read counts as infinitely old."""
    try:
        start = dt.datetime.fromisoformat(started)
    except ValueError:
        return float("inf")
    return (dt.datetime.now() - start).total_seconds() / 60


def age(minutes: float) -> str:
    """The age a lane reads: how long they have held it, not only that they hold it."""
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{int(minutes)}m ago"
    if minutes < 60 * 24:
        hours, rest = divmod(int(minutes), 60)
        return f"{hours}h {rest}m ago" if rest else f"{hours}h ago"
    days, rest = divmod(int(minutes), 60 * 24)
    return f"{days}d {rest}h ago" if rest else f"{days}d ago"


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
    left = ttl - minutes_since(claim["started"])
    if left > EXPIRY_WARN_MIN:
        return ""
    return (
        f"expiring: {claim['lane']}'s claim lapses in {max(round(left), 0)} min "
        f"(expires {expiry(claim['started'], ttl)}) - "
        "release and re-claim to restart the clock"
    )


def stale_reason(claim: ledger.Claim, ttl: float) -> str | None:
    """Why a claim no longer holds a path, or None while it does.

    The pid is only judged when the claim was made on this machine: another host's process
    table says nothing about this one, so its claim lives until the clock expires it.
    """
    minutes = minutes_since(claim["started"])
    if minutes > ttl:
        return f"age {age(minutes)}"
    if claim.get("host") == ledger.HOST and not alive(claim["pid"]):
        return f"pid {claim['pid']} gone"
    return None


# --- forgetting --------------------------------------------------------------


def prune(ttl: float) -> int:
    directory, files = ledger.ledger_files()
    claims, _ = ledger.read_claims(files)
    stale = [claim_ for claim_ in claims if stale_reason(claim_, ttl)]
    if not stale or directory is None:
        print("no stale claims")
        return 0
    removed = 0
    for claim_ in stale:
        try:
            (directory / claim_["source"]).unlink()
        except OSError as error:
            return ledger.fail(f"cannot prune {claim_['source']}: {error}")
        removed += 1
        print(
            f"pruned {claim_['lane']}: {len(claim_['paths'])} path(s) ({stale_reason(claim_, ttl)})"
        )
    print(f"pruned {removed} stale claim(s)")
    return 0


# --- the command line -------------------------------------------------------
