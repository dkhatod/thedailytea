"""Who is editing what, right now: an advisory, expiring claim on specific paths.

Nine lanes shared one checkout, nothing anywhere said which paths were claimed, and a
finished lane's file was copied over an unfinished lane's work. Worktrees prevent that by
isolation; the shared checkout — which a lane must use when its subject is data in
`.cache` — has no such protection. So a lane writes down the few files it is about to
change, and every later writer asks the ledger before copying.

    make lanes CLAIM="backend/app/compose.py scripts/x.py" LANE=fit
    make lanes ARGS='--check backend/app/compose.py'    # who holds it, since when
    make lanes                                          # every claim in this clone
    make lanes ARGS='--release'                         # drop the claim this lane made
    make lanes ARGS='--prune'                           # drop the stale ones

**Advisory, deliberately.** `--check` never blocks a write and nothing here intercepts one:
exit 1 is a fact to read ("someone else holds this"), not a veto. A blocking lock held by a
lane that died is the bureaucracy this brief exists to avoid, and it needs an ADR.

**Expiring, deliberately.** A claim is stale after `--ttl` minutes (90 by default) or when
the lane process that made it is gone; `make lanes` prints `stale` beside such a row and
`--prune` removes it. An advisory ledger that never forgets is bureaucracy. A claim within ten
minutes of its end is still live and says so on the next `--check` or `--claim`: two lanes lost
a claim mid-change because the row named only the start of the interval.

**Narrow, deliberately.** A claim covers 1 to 5 **code** paths: a directory or a glob is refused
(exit 2), because a claim is a promise about files, not a tree — and a promise about a tree
is what makes a registry territorial. A `.md` is documentation: recorded with the rest but
charged no slot, because a doc cannot collide destructively (two lanes editing one page is a
merge, not a lost file) and the change that must ship it is the same change. Two lanes lost
attempts to that collision on 14 Dec; one needed 13 paths and paid three claims for one change.

**Discovery is the claim's other half.** The claim prints four answers per path — who imports
it, which tests reach it, the seam check that owns it, the nearest existing thing by concept —
because two of two reinstated lanes never ran `make find` or `make who` before designing. The
answers come from `scripts/claim_kit.py`; a claim whose answers cannot be measured still
succeeds and says `NOT MEASURED`.

**Where the ledger lives.** `$TDT_LANES_DIR` if set, otherwise `<git-common-dir>/tea-lanes`
of the clone this checkout belongs to: the same shared store `harness/bin/friction.py` uses
for its inbox. Every linked worktree of a clone therefore reads and writes one ledger, and
no claim is ever a file in a worktree or in a commit (`harness-local/` is gitignored, so the
per-worktree alternative would have hidden every claim made in a worktree).

Exit contract: **0** free or done · **1** `--check` found a live claim held by someone else ·
**2** usage: no lane name, a directory, a glob, more than 5 code paths (a `.md` is free), a path
outside the checkout, an unreadable ledger, or a `--release` that would have to guess between two
lanes.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import socket
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import unclaimed  # noqa: E402  # pyrefly: ignore[missing-import] - scripts/ is on sys.path
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

HOST = socket.gethostname()
DEFAULT_TTL_MIN = 90.0
#: Code paths one claim may hold. Documentation is recorded without consuming a slot.
MAX_PATHS = 5
#: A documentation page cannot collide destructively: two lanes editing one is a merge, not a
#: lost file — and the change that must ship its doc is the same change.
DOC_SUFFIX = ".md"
#: A live claim this close to its TTL is still holding, and about to hold nothing.
EXPIRY_WARN_MIN = 10.0
#: How long a claim may be quiet before silence counts as death. It is the *safe* direction of the
#: error: a lane reading 80 branches for 45 minutes commits nothing (measured 14 Dec), so silence
#: alone never prunes, and a lane that dies at 62 minutes keeps its claim until the budget ends.
DEFAULT_WINDOW_MIN = 90.0

LEDGER_NAME = "tea-lanes"
#: Directories no claim ever covers: a claim is a promise about files a lane will edit.
NOT_SOURCE = frozenset({".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".cache"})
#: A claim is a promise about files. These make it a promise about a tree instead.
PATTERN_CHARS = "*?["
LANE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
#: Stripped so a claim cannot be redirected into another repository (`friction_record.py`).
GIT_ENV = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
#: The processes a lane's command runs inside: a per-command `bash` exits in a second, the lane
#: does not. A claim's `pid` is the nearest ancestor that is not one of these.
WRAPPERS = frozenset({"sh", "bash", "zsh", "dash", "ksh", "fish", "make", "uv", "env"})
WRAPPER_PREFIXES = ("python",)

Claim = dict[str, Any]


class Refusal(Exception):
    """A path or lane that cannot be claimed, in the words a lane needs to fix it."""


# --- where the ledger is -----------------------------------------------------


def git_lines(*args: str) -> list[str]:
    """git's answer about `ROOT`, one line per question asked — all of them, or none."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV}
    result = proc.run(["git", "-C", str(ROOT), *args], env=env)
    if result.code != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def git_line(*args: str) -> str | None:
    """One line of git's answer about `ROOT`, or None when git cannot answer."""
    lines = git_lines(*args)
    return lines[0] if len(lines) == 1 else None


def lanes_dir() -> Path | None:
    """The one ledger this clone shares, or None when there is no clone to share it in."""
    override = os.environ.get("TDT_LANES_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    common = git_line("rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common) / LEDGER_NAME if common else None


def branch_name() -> str:
    """The clone's branch, or its detached commit, so a claim says where it was made."""
    return (
        git_line("symbolic-ref", "--short", "-q", "HEAD")
        or git_line("rev-parse", "--short", "HEAD")
        or ""
    )


def ledger_and_branch() -> tuple[Path | None, str]:
    """The ledger and the branch from one `git` call: a claim needs both, and pays once."""
    override = os.environ.get("TDT_LANES_DIR", "").strip()
    if override:
        return Path(override).expanduser(), branch_name()
    answer = git_lines(
        "rev-parse", "--path-format=absolute", "--git-common-dir", "--abbrev-ref", "HEAD"
    )
    return (Path(answer[0]) / LEDGER_NAME, answer[1]) if len(answer) == 2 else (None, branch_name())


def process_table() -> dict[int, tuple[int, str]]:
    """One read of every process: pid -> (parent, lower-case command name).

    One call, not one per hop: the whole ancestor chain is walked in memory afterwards.
    An empty table means this host cannot be asked, and then a claim's pid proves nothing.
    """
    result = proc.run(("ps", "-axo", "pid=,ppid=,comm="))
    if result.code != 0:  # pragma: no cover - no ps on this host
        return {}
    table: dict[int, tuple[int, str]] = {}
    for line in result.stdout.splitlines():
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[0].isdigit() and fields[1].isdigit():
            parent, command = int(fields[1]), fields[2].rsplit("/", 1)[-1]
            table[int(fields[0])] = (parent, command.lstrip("-").lower())
    return table


def wrapper(command: str) -> bool:
    """Whether a process is one this lane's command runs inside, rather than the lane itself."""
    return command in WRAPPERS or command.startswith(WRAPPER_PREFIXES)


def owner() -> int:
    """The pid of the lane this command runs for: its nearest ancestor that is not a wrapper.

    `os.getpid()` is this `python`, dead before the next prompt, and `os.getsid(0)` is no better:
    the harness forks a fresh session leader for every command, so a claim recorded the session
    read `stale` a command later (measured: `os.getsid(0)` was 15884 in one command and 16010 in
    the next, while the agent above them was 41754 both times). The agent or terminal is the
    thing that outlives the command, so the claim asks the process table for it instead.
    """
    table = process_table()
    pid = os.getpid()
    for _ in range(16):
        parent, command = table.get(pid, (0, ""))
        if not table or not wrapper(command):
            return pid
        if parent <= 1:
            break
        pid = parent
    return os.getpid()
    try:
        return os.getsid(0)
    except (AttributeError, OSError):  # pragma: no cover - not POSIX
        return os.getppid()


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


def claimable(raw: str) -> str:
    """A claimed path as the ledger stores it — repo-relative — or a Refusal saying why not."""
    text = raw.strip()
    if not text:
        raise Refusal("an empty path is not a file")
    if any(character in text for character in PATTERN_CHARS):
        raise Refusal(f"{text}: a claim covers files, not a pattern; name each file")
    if text.endswith("/"):
        raise Refusal(f"{text} is a directory; a claim covers files, name the file")
    path = Path(text)
    full = (path if path.is_absolute() else ROOT / path).resolve()
    try:
        relative = full.relative_to(ROOT)
    except ValueError:
        raise Refusal(f"{text}: outside this checkout; a claim is about this tree") from None
    if full.is_dir():
        raise Refusal(f"{text} is a directory; a claim covers files, name the file")
    return relative.as_posix()


def source_files(found: list[Path]) -> list[Path]:
    """The files under `found` a claim may hold: real files, in no build or VCS directory."""
    root = ROOT.resolve()
    kept: list[Path] = []
    for one in sorted(found):
        if not one.is_file():
            continue
        try:
            parts = one.resolve().relative_to(root).parts
        except ValueError:  # pragma: no cover - outside the checkout, refused later
            continue
        if not NOT_SOURCE.intersection(parts):
            kept.append(one)
    return kept


def expand(raw: str) -> tuple[str, list[str]]:
    """A directory or a glob as the files it names, and the text that produced them.

    Three briefs said `CLAIM=evidence/recovery/` and `CLAIM="…/*.py"` and the tool refused every
    one, so the briefs were unfollowable as written. A claim is still a promise about *files* —
    the expansion happens here, once, is printed with the exact `CLAIM=` line it used, and the
    ledger stores the files, never the tree. Widening the *rule* instead would have made a claim
    territorial; expanding the *spelling* keeps the promise exactly as narrow.
    """
    text = raw.strip()
    if not text:
        raise Refusal("an empty path is not a file")
    trail = ROOT / text if not Path(text).is_absolute() else Path(text)
    tree = text.endswith("/") or any(character in text for character in PATTERN_CHARS)
    if not tree and not trail.is_dir():
        return "", [claimable(text)]
    if any(character in text for character in PATTERN_CHARS):
        matched = [Path(one) for one in ROOT.glob(text)]
        found = source_files(matched)
        if not found:
            raise Refusal(f"{text} matches no file in this checkout; check the pattern")
    else:
        base = Path(text)
        base = base if base.is_absolute() else ROOT / base
        if not base.is_dir():
            raise Refusal(f"{text} is a directory; it holds no file, so there is nothing to claim")
        found = source_files(list(base.rglob("*")))
        if not found:
            raise Refusal(f"{text} holds no file a claim could cover")
    return text, [one.resolve().relative_to(ROOT.resolve()).as_posix() for one in found]


def over_cap(kept: int, given: list[str]) -> str:
    """The one message that fixes a too-wide claim: what to keep, what is over, and the line.

    The same shape `friction-fixes` prints, because a lane that has hit one ceiling should not
    have to learn a second vocabulary for the second one.
    """
    over = given[MAX_PATHS:]
    return (
        f"a claim covers at most {MAX_PATHS} paths of code, and {len(given)} were given "
        f"({len(over)} over)\n"
        f"        keep these {MAX_PATHS}: {' '.join(given[:MAX_PATHS])}\n"
        f"        over the limit: {' '.join(over)}\n"
        "        drop the extras, or split the job: claim the ones above in this lane and give "
        "the rest a lane of their own — two claims, two owners, no shared file\n"
        f"        (a `{DOC_SUFFIX}` is documentation: recorded with the rest without consuming a slot)"
    )


def code_paths(paths: list[str]) -> list[str]:
    """The paths that consume one of the five slots — everything a documentation page is not."""
    return [one for one in paths if not one.endswith(DOC_SUFFIX)]


def discovery(paths: list[str], *, root: Path = ROOT) -> int:
    """Print the four answers a lane would otherwise grep for; never fail a written claim.

    A claim is a promise already kept once the ledger row is written, so a missing index must
    cost a `NOT MEASURED` line and nothing else.
    """
    try:
        import claim_kit  # pyrefly: ignore[missing-import] - same directory, added to sys.path

        print("\n".join(claim_kit.block(paths, root=root)))
    except Exception as error:
        print(f"discover  NOT MEASURED (claim_kit could not run: {type(error).__name__}: {error})")
    return 0


# --- reading and ageing the ledger ------------------------------------------


def ledger_files() -> tuple[Path | None, list[Path]]:
    """The ledger directory and its claim files; a missing directory is an empty ledger."""
    directory = lanes_dir()
    if directory is None or not directory.is_dir():
        return directory, []
    return directory, sorted(directory.glob("*.json"))


def read_claims(files: list[Path]) -> tuple[list[Claim], list[str]]:
    """Every readable claim, and the file names of those that are not readable.

    A claim file a lane cannot read is named rather than skipped in silence: a ledger that
    hides its own damage would let `--check` say `free` while a claim sits there unparsed.
    """
    claims: list[Claim] = []
    broken: list[str] = []
    for path in files:
        try:
            record = json.loads(path.read_text())
            if not (
                isinstance(record, dict)
                and isinstance(record.get("lane"), str)
                and isinstance(record.get("paths"), list)
                and isinstance(record.get("started"), str)
                and isinstance(record.get("pid"), int)
            ):
                raise ValueError("wrong shape")
        except (OSError, ValueError):
            broken.append(path.name)
            continue
        record["source"] = path.name
        claims.append(record)
    return claims, broken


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


def expiring(claim: Claim, ttl: float) -> str:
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


def stale_reason(claim: Claim, ttl: float) -> str | None:
    """Why a claim no longer holds a path, or None while it does.

    The pid is only judged when the claim was made on this machine: another host's process
    table says nothing about this one, so its claim lives until the clock expires it.
    """
    minutes = minutes_since(claim["started"])
    if minutes > ttl:
        return f"age {age(minutes)}"
    if claim.get("host") == HOST and not alive(claim["pid"]):
        return f"pid {claim['pid']} gone"
    return None


def mine(claim: Claim, lane: str | None, me: int) -> bool:
    """Whether this claim is the caller's: by the name they gave, or by the lane they run in."""
    by_name = bool(lane) and claim["lane"] == lane
    return by_name or (claim.get("host") == HOST and claim["pid"] == me)


# --- the commands -----------------------------------------------------------


def fail(message: str) -> int:
    print(f"[error] {message}", file=sys.stderr)
    return 2


def claim(lane: str | None, raws: list[str], ttl: float) -> int:
    if not lane or not lane.strip():
        return fail("--claim needs --lane <name>: a claim without an owner is a rumour")
    lane = lane.strip()
    if not LANE_NAME.match(lane):
        return fail(f"lane name {lane!r} must be letters, digits, dot, dash or underscore")
    try:
        paths: list[str] = []
        widened: list[str] = []
        for raw in raws:
            note, found = expand(raw)
            if note:
                print(f"expanded {note} -> {len(found)} file(s)")
                widened.append(note)
            for one in found:
                if one not in paths:
                    paths.append(one)
    except Refusal as refusal:
        return fail(str(refusal))
    if len(code_paths(paths)) > MAX_PATHS:
        return fail(over_cap(len(paths), paths))
    requested = list(paths)
    directory, branch = ledger_and_branch()
    if directory is None:
        return fail("no ledger: this is not a git checkout, or git cannot answer")

    claims, _ = read_claims(sorted(directory.glob("*.json")) if directory.is_dir() else [])
    for other in claims:
        if other["lane"] == lane or stale_reason(other, ttl):
            continue
        for path in other["paths"]:
            if path in paths:
                print(
                    f"note: {other['lane']} claims {path} since {clock(other['started'])} "
                    f"({age(minutes_since(other['started']))})"
                )

    started = dt.datetime.now().isoformat(timespec="seconds")
    mine = next((c for c in claims if c["lane"] == lane and not stale_reason(c, ttl)), None)
    if mine is not None:
        # A second claim in the same lane widens it; it does not replace it. Replacing
        # silently dropped the first file, so a manager editing three files held only the
        # last one -- the exact loss this ledger exists to prevent.
        merged = list(mine["paths"]) + [path for path in paths if path not in mine["paths"]]
        added = [path for path in paths if path not in mine["paths"]]
        if len(code_paths(merged)) > MAX_PATHS:
            return fail(
                f"{lane} already claims {len(code_paths(mine['paths']))} code path(s); adding "
                f"{len(code_paths(added))} would pass the {MAX_PATHS} paths of code one claim "
                "may hold: release first, or split the job (a `.md` is recorded without a slot)"
            )
        paths = merged
        started = mine["started"]
    # A first claim records the commit HEAD is at and the checkout it was made in; a widen keeps
    # both, because a claim's moment is not a moving target.
    sha = str((mine or {}).get("sha") or git_line("rev-parse", "HEAD") or "")
    here = str((mine or {}).get("cwd") or ROOT.resolve())
    record = {
        "lane": lane,
        "paths": paths,
        "started": started,
        "host": HOST,
        "pid": owner(),
        "branch": branch,
        # The base `make verdict` diffs against, and the checkout it was claimed in. Neither is
        # derivable later: a stacked branch's merge base is every sibling lane's work, and ten
        # claims shared one pid on 14 Dec. Both are facts about the moment of the claim, so a
        # widened claim keeps them rather than moving a verdict's ground under it.
        "sha": sha,
        "cwd": here,
    }
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{lane}.json"
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(record, indent=1) + "\n")
    os.replace(temporary, target)

    print(
        f"{'widened to' if mine is not None else 'claimed'} {len(paths)} path(s) as {lane} "
        f"since {clock(started)} at {sha[:8] or 'an unknown commit'}, "
        f"expires {expiry(started, ttl)} ({ttl:g} min TTL): {' '.join(paths)}"
    )
    if widened:
        # The exact line this claim became, so a lane can re-make it from the transcript alone.
        print(f"claim: make lanes CLAIM=\"{' '.join(paths)}\" LANE={lane}")
    print("release with: make lanes ARGS='--release --lane <this lane>'")
    warning = expiring(record, ttl)
    if warning:
        print(warning)
    return discovery(requested, root=ROOT)


def free_said(path: str, suffix: str = "") -> int:
    """`free:`, then every unclaimed worktree change the ledger could not see.

    A green `free` used to certify only that the ledger held no claim, which is not the question
    `--check` is asked. The worktree join is printed beneath it, and a clone git cannot list says
    so rather than passing as clean.
    """
    print(f"free: {path}{suffix}")
    found = unclaimed.changes(ROOT, [path])
    if found is None:
        print("  worktrees NOT MEASURED: git could not list worktrees for this checkout")
        return 0
    here = ROOT.resolve()
    for checkout, _name, minutes in found:
        where = "this checkout" if checkout.resolve() == here else str(checkout)
        waited = age(minutes) if minutes is not None else "an unknown age"
        print(f"  modified in {where} (unclaimed, {waited})")
    return 0


def check(raw: str, lane: str | None, ttl: float) -> int:
    try:
        path = claimable(raw)
    except Refusal as refusal:
        return fail(str(refusal))
    _, files = ledger_files()
    claims, broken = read_claims(files)
    suffix = f" ({len(broken)} unreadable claim(s) skipped)" if broken else ""
    for claim_ in claims:
        if path not in claim_["paths"]:
            continue
        since = clock(claim_["started"])
        held = age(minutes_since(claim_["started"]))
        reason = stale_reason(claim_, ttl)
        if reason:
            return free_said(
                path,
                f" (stale claim by {claim_['lane']} since {since}, {reason}; "
                "prune with: make lanes ARGS=--prune)",
            )
        if mine(claim_, lane, owner()):  # only a held path needs to know whose it is
            print(
                f"{path}: claimed by you ({claim_['lane']}) since {since} ({held}) - "
                "release with: make lanes ARGS='--release --lane <this lane>'"
            )
            answer = 0
        else:
            print(
                f"{path}: claimed by {claim_['lane']} since {since} ({held}, pid {claim_['pid']} "
                f"on {claim_.get('host', 'an unknown host')}, "
                f"branch {claim_.get('branch') or 'unknown'})"
            )
            answer = 1
        warning = expiring(claim_, ttl)
        if warning:
            print(warning)
        return answer
    return free_said(path, suffix)


def listing(ttl: float) -> int:
    _, files = ledger_files()
    claims, broken = read_claims(files)
    for name in broken:
        print(f"unreadable claim {name}: not a claim this tool can read (delete it if it is dead)")
    if not claims:
        print("no claims")
        return 0
    stale_count = 0
    me = owner()
    for claim_ in claims:
        reason = stale_reason(claim_, ttl)
        stale_count += 1 if reason else 0
        paths = claim_["paths"]
        print(
            f"{claim_['lane']}  {'stale' if reason else 'live'}  since "
            f"{clock(claim_['started'])} ({age(minutes_since(claim_['started']))})  "
            f"{len(paths)} path(s): {' '.join(paths)}"
        )
    live = len(claims) - stale_count
    footer = f"{live} live claim(s)" + (f", {stale_count} stale" if stale_count else "")
    print(footer + (" - prune with: make lanes ARGS=--prune" if stale_count else ""))
    held = [claim_ for claim_ in claims if not stale_reason(claim_, ttl) and mine(claim_, None, me)]
    for claim_ in held:
        print(
            f"you hold {len(claim_['paths'])} path(s) since {clock(claim_['started'])} as "
            f"{claim_['lane']}: {' '.join(claim_['paths'])} - "
            "release with: make lanes ARGS='--release --lane <this lane>'"
        )
    return 0


def release(lane: str | None) -> int:
    directory, files = ledger_files()
    claims, _ = read_claims(files)
    if lane:
        targets = [claim_ for claim_ in claims if claim_["lane"] == lane]
        if not targets:
            print(f"no claim to release as {lane}")
            return 0
    else:
        me = owner()
        targets = [
            claim_ for claim_ in claims if claim_.get("host") == HOST and claim_["pid"] == me
        ]
        if len(targets) > 1:
            # Every subagent of one session shares the session's pid, so ancestry cannot tell
            # two lanes apart -- and releasing "mine" dropped a running lane's five paths three
            # times tonight. Ambiguity is refused, not resolved by guessing.
            named = ", ".join(sorted(claim_["lane"] for claim_ in targets))
            return fail(
                f"{len(targets)} claims belong to this process tree ({named}): releasing all of "
                f"them is how a lane loses a file it is editing. Name one: "
                f"make lanes ARGS='--release --lane <name>'"
            )
        if not targets:
            foreign = sorted(claim_["lane"] for claim_ in claims)
            if not foreign:
                print("no claim by this lane")
                return 0
            named = ", ".join(foreign)
            return fail(
                f"no claim by this lane, and {named} is not mine to delete: "
                f"name one with --release <lane>"
            )
    if directory is None:
        print("no claim by this lane")
        return 0
    for claim_ in targets:
        source = directory / claim_["source"]
        try:
            source.unlink()
        except OSError as error:
            return fail(f"cannot release {source}: {error}")
        print(
            f"released {claim_['lane']} ({len(claim_['paths'])} path(s), "
            f"started {clock(claim_['started'])}): {' '.join(claim_['paths'])}"
        )
    return 0


def owner_note(claim_: Claim, claims: list[Claim]) -> str | None:
    """Why no process is holding this claim — or None when a live, distinct process might be.

    `owner()` records the nearest non-wrapper ancestor, so every subagent of one session records
    the *same* harness pid (measured 14 Dec: six claims on pid 89513, four on 41754, both alive
    hours after their lanes died). A pid shared by more than one claim therefore proves nothing
    about any single lane, and the only process evidence this tool trusts is a pid one claim owns.
    """
    if claim_.get("host") != HOST:
        return "another host, unjudgeable from this one"
    pid = claim_["pid"]
    if not alive(pid):
        return "no process"
    sharing = sum(1 for other in claims if other.get("host") == HOST and other["pid"] == pid)
    return "no process of its own" if sharing > 1 else None


def recent_commit(claim_: Claim, window: float) -> str | None:
    """The commit that says a lane was working, or `no commit`; None when it cannot be measured.

    A lane's own work is the commit that touches the paths it claimed, so that is the question
    asked. `--all` keeps *another* lane's commit to the same file as a reason to keep the claim:
    one false keep costs a question, one false prune costs the file a lane was writing.
    """
    since = (dt.datetime.now() - dt.timedelta(minutes=window)).isoformat(timespec="seconds")
    paths = list(claim_["paths"])
    claimed_in = Path(str(claim_.get("cwd") or ROOT))
    for checkout in (claimed_in, ROOT):
        if not checkout.is_dir():
            continue
        done = proc.run(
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
    directory, files = ledger_files()
    if directory is None:
        return fail("no ledger: this is not a git checkout, or git cannot answer")
    claims, _ = read_claims(files)
    doomed: list[tuple[Claim, str]] = []
    for claim_ in claims:
        waited = round(minutes_since(claim_["started"]))
        if lane and claim_["lane"] == lane:
            print(f"kept {claim_['lane']}: this lane's own claim")
            continue
        if waited > ttl:
            # The clock expired it. No witness can argue with an expiry, and the age is printed.
            doomed.append((claim_, f"{waited} min, age over the {ttl:g} min TTL"))
            continue
        note = owner_note(claim_, claims)
        if note is None:
            print(f"kept {claim_['lane']}: a live process (pid {claim_['pid']}) holds it")
            continue
        if not note.startswith("no process"):
            print(f"kept {claim_['lane']}: {note}")
            continue
        commit = recent_commit(claim_, window)
        if commit is None:
            print(f"kept {claim_['lane']}: a commit could not be measured ({waited} min)")
            continue
        if commit != "no commit":
            print(f"kept {claim_['lane']}: {commit}, so the lane was writing ({waited} min)")
            continue
        if note != "no process" and waited < window:
            # The pid is the shared harness, so it proves nothing about *this* lane: silence has to
            # last the whole budget before it counts. A lane reading 80 branches for 45 minutes
            # commits nothing and looks exactly like a dead one.
            print(f"kept {claim_['lane']}: younger than the {window:g} min budget ({waited} min)")
            continue
        doomed.append((claim_, f"{waited} min, {note}, {commit}"))
    if not doomed:
        print("no stale claims")
        return 0
    verb = "would prune" if dry_run else "pruned"
    for claim_, why in doomed:
        if not dry_run:
            source = directory / claim_["source"]
            try:
                source.unlink()
            except OSError as error:
                return fail(f"cannot prune {claim_['source']}: {error}")
        print(f"{verb} {claim_['lane']}: {why}")
    print(f"{verb} {len(doomed)} stale claim(s)" + (" (dry run: nothing removed)" if dry_run else ""))
    return 0


# --- the command line -------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lanes",
        description="Who is editing what, right now: advisory, expiring claims on files.",
    )
    action = p.add_mutually_exclusive_group()
    action.add_argument(
        "--claim",
        nargs="+",
        metavar="PATH",
        help="claim up to 5 code paths (a .md takes no slot) as your lane",
    )
    action.add_argument("--check", metavar="PATH", help="who holds this file, and since when")
    action.add_argument(
        "--release",
        nargs="?",
        const="",
        metavar="LANE",
        help="remove your claim (or a named lane's)",
    )
    action.add_argument("--prune", action="store_true", help="remove every stale claim")
    p.add_argument("--lane", help="your lane's name, as in LANE=<name>")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="with --prune: print what would go, and remove nothing",
    )
    p.add_argument(
        "--ttl", type=float, default=DEFAULT_TTL_MIN, metavar="MINUTES", help="staleness in minutes"
    )
    p.add_argument(
        "--window",
        type=float,
        default=DEFAULT_WINDOW_MIN,
        metavar="MINUTES",
        help="how long a claim may be quiet before --prune may call its owner gone",
    )
    return p


def main(argv: list[str]) -> int:
    try:
        args = parser().parse_args(argv)
    except SystemExit as exit_:  # argparse: --help is 0, a usage error is 2
        return int(exit_.code or 0)
    ttl = args.ttl if args.ttl >= 0 else DEFAULT_TTL_MIN
    if args.claim is not None:
        raws = [chunk for entry in args.claim for chunk in entry.split()]
        return claim(args.lane, raws, ttl)
    if args.check is not None:
        return check(args.check, args.lane, ttl)
    if args.release is not None:
        return release(args.release or args.lane)
    if args.prune:
        window = args.window if args.window >= 0 else DEFAULT_WINDOW_MIN
        return prune(ttl, window, args.dry_run, args.lane)
    return listing(ttl)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
