"""A claim, a check, a listing, a release: the four answers a lane needs about a path.

**Narrow.** A claim covers 1 to 5 **code** paths: a directory or a glob is refused (exit 2),
because a claim is a promise about files, not a tree — and a promise about a tree is what
makes a registry territorial. A `.md` is documentation: recorded with the rest but charged no
slot, because a doc cannot collide destructively and the change that must ship it is the same
change.

**Expiring and advisory.** Nothing here blocks a write: exit 1 is a fact to read, not a veto.
Staleness is `lanes_stale`'s verdict; the content a claim holds is `lanes_content`'s.

**Discovery is the claim's other half.** A claim prints four answers per path — who imports
it, which tests reach it, the seam check that owns it, the nearest existing thing by concept —
because two of two reinstated lanes never ran `make find` or `make who` before designing. The
answers come from `scripts/claim_kit.py`; a claim whose answers cannot be measured still
succeeds and says `NOT MEASURED`.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path

import lanes_ledger as ledger  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
import lanes_stale as stale  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
import unclaimed  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
from lanes_content import (  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
    content_record,
    content_tail,
)

MAX_PATHS = 5
#: Directories whose contents are never the thing a lane edits, so a refusal that offers the
#: expanded claim does not offer 2 000 `__pycache__` entries.
NOISE = frozenset(
    {
        ".git",
        ".venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".cache",
        ".mypy_cache",
        ".ruff_cache",
    }
)
#: A documentation page cannot collide destructively: two lanes editing one is a merge, not a
#: lost file — and the change that must ship its doc is the same change.

DOC_SUFFIX = ".md"
#: A live claim this close to its TTL is still holding, and about to hold nothing.

PATTERN_CHARS = "*?["

LANE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
#: Stripped so a claim cannot be redirected into another repository (`friction_record.py`).

#: What a claim without an owner says: the one line a lane has to read to fix it.
A_CLAIM_NEEDS_A_LANE = "--claim needs --lane <name>: a claim without an owner is a rumour"

# --- what may be claimed -----------------------------------------------------


def claimable(raw: str) -> str:
    """A claimed path as the ledger stores it — repo-relative — or a Refusal saying why not."""
    text = raw.strip()
    if not text:
        raise ledger.Refusal("an empty path is not a file")
    if any(character in text for character in PATTERN_CHARS):
        raise ledger.Refusal(f"{text}: a claim covers files, not a pattern; name each file")
    if text.endswith("/"):
        raise ledger.Refusal(f"{text} is a directory; a claim covers files, name the file")
    path = Path(text)
    full = (path if path.is_absolute() else ledger.ROOT / path).resolve()
    try:
        relative = full.relative_to(ledger.ROOT)
    except ValueError:
        raise ledger.Refusal(f"{text}: outside this checkout; a claim is about this tree") from None
    if full.is_dir():
        raise ledger.Refusal(f"{text} is a directory; a claim covers files, name the file")
    return relative.as_posix()


def code_paths(paths: list[str]) -> list[str]:
    """The paths that consume one of the five slots — everything a documentation page is not."""
    return [one for one in paths if not one.endswith(DOC_SUFFIX)]


def source_files(found: list[Path], root: Path) -> list[Path]:
    """The files under `found` a claim may hold: real files, in no build or VCS directory."""
    resolved = root.resolve()
    kept: list[Path] = []
    for one in sorted(found):
        if not one.is_file():
            continue
        try:
            parts = one.resolve().relative_to(resolved).parts
        except ValueError:  # pragma: no cover - outside the checkout, refused later
            continue
        if not NOISE.intersection(parts):
            kept.append(one)
    return kept


def expand(raw: str) -> tuple[str, list[str]]:
    """A directory or a glob as the files it names, and the text that produced them.

    Three briefs said `CLAIM=<dir>` and three were refused, so none could be followed as written.
    A tree is not a claim — a promise about a tree is a registry that is territorial — but the
    files under it are, so this is the one place a directory becomes claimable, and it says
    which files it took.
    """
    text = raw.strip()
    if not text:
        raise ledger.Refusal("an empty path is not a file")
    trail = Path(text) if Path(text).is_absolute() else ledger.ROOT / text
    tree = text.endswith("/") or any(character in text for character in PATTERN_CHARS)
    if not tree and not trail.is_dir():
        return "", [claimable(text)]
    root = ledger.ROOT.resolve()
    if any(character in text for character in PATTERN_CHARS):
        found = source_files([Path(one) for one in root.glob(text)], root)
        if not found:
            raise ledger.Refusal(f"{text} matches no file in this checkout; check the pattern")
    else:
        if not trail.is_dir():
            raise ledger.Refusal(f"{text} is a directory; it holds no file, so nothing to claim")
        found = source_files(list(trail.rglob("*")), root)
        if not found:
            raise ledger.Refusal(f"{text} holds no file a claim could cover")
    return text, [one.relative_to(root).as_posix() for one in found]


def refuse_over_limit(given: list[str], held: tuple[str, ...] = ()) -> str:
    """The over-limit message: how many, which to drop, and how to split the job.

    `7 code paths were given` made a lane recount its own command line and guess. The paths
    that do not fit are the whole answer, and a second lane is the rest of it.
    """
    code = code_paths(given)
    room = max(MAX_PATHS - len(code_paths(list(held))), 0)
    fits, drops = code[:room], code[room:]
    if held:
        head = (
            f"this lane already claims {len(code_paths(list(held)))} code path(s); adding "
            f"{len(code)} would pass the {MAX_PATHS} paths of code one claim may hold "
            f"({len(drops)} over)"
        )
    else:
        head = (
            f"a claim covers at most {MAX_PATHS} paths of code, and {len(code)} were given "
            f"({len(drops)} over)"
        )
    lines = [head]
    if fits:
        lines.append(f"        keep these {len(fits)}: {' '.join(fits)}")
    lines.append(f"        over the limit: {' '.join(drops)}")
    lines.append(
        "        drop the extras, or split the job: claim the ones above in this lane and give "
        "the rest a lane of their own — two claims, two owners, no shared file"
    )
    lines.append(
        "        (a `.md` is documentation: recorded with the rest without consuming a slot)"
    )
    return "\n".join(lines)


def discovery(paths: list[str], *, root: Path = ledger.ROOT) -> int:
    """Print the four answers a lane would otherwise grep for, then up to three verbs.

    A claim is a promise already kept once the ledger row is written, so a missing index must
    cost a `NOT MEASURED` line and nothing else — for either half.
    """

    def why(error: Exception) -> str:
        return f"{type(error).__name__}: {error}"

    try:
        import claim_kit  # pyrefly: ignore[missing-import] - same directory, added to sys.path
    except Exception as error:  # the module itself is gone: neither half can run
        print(f"discover  NOT MEASURED (claim_kit could not run: {why(error)})")
        return 0
    try:
        print("\n".join(claim_kit.block(paths, root=root)))
    except Exception as error:
        print(f"discover  NOT MEASURED (claim_kit could not run: {why(error)})")
    try:
        verbs = claim_kit.next_hints(paths, root=root)
    except Exception as error:
        verbs = []
        print(f"  {'next':<7} NOT MEASURED (claim_kit.next_hints could not run: {why(error)})")
    if verbs:  # silence is legal: a claim that fits no class prints no line, not a placeholder
        print("\n".join(verbs))
    return 0


# --- reading and ageing the ledger ------------------------------------------


# --- the commands ------------------------------------------------------------


def claim(lane: str | None, raws: list[str], ttl: float) -> int:
    if not lane or not lane.strip():
        return ledger.fail(A_CLAIM_NEEDS_A_LANE)
    lane = lane.strip()
    if not LANE_NAME.match(lane):
        return ledger.fail(f"lane name {lane!r} must be letters, digits, dot, dash or underscore")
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
    except ledger.Refusal as refusal:
        return ledger.fail(str(refusal))
    if len(code_paths(paths)) > MAX_PATHS:
        return ledger.fail(refuse_over_limit(paths))
    requested = list(paths)
    directory, branch = ledger.ledger_and_branch()
    if directory is None:
        return ledger.fail("no ledger: this is not a git checkout, or git cannot answer")

    claims, _ = ledger.read_claims(sorted(directory.glob("*.json")) if directory.is_dir() else [])
    for other in claims:
        if other["lane"] == lane or ledger.stale_reason(other, ttl):
            continue
        for path in other["paths"]:
            if path in paths:
                moved = content_tail(other, path)
                held_for = ledger.age(ledger.minutes_since(other["started"]))
                print(
                    f"note: {other['lane']} claims {path} since {stale.clock(other['started'])} "
                    f"({held_for})" + (f", {moved}" if moved else "")
                )

    started = dt.datetime.now().isoformat(timespec="seconds")
    held = next((c for c in claims if c["lane"] == lane and not ledger.stale_reason(c, ttl)), None)
    if held is not None:
        # A second claim in the same lane widens it; it does not replace it. Replacing
        # silently dropped the first file, so a manager editing three files held only the
        # last one -- the exact loss this ledger exists to prevent.
        merged = list(held["paths"]) + [path for path in paths if path not in held["paths"]]
        added = [path for path in paths if path not in held["paths"]]
        if len(code_paths(merged)) > MAX_PATHS:
            return ledger.fail(refuse_over_limit(added, tuple(held["paths"])))
        paths = merged
        started = held["started"]
    # A first claim records the commit HEAD is at and the checkout it was made in; a widen keeps
    # both, because a claim's moment is not a moving target.
    sha = str((held or {}).get("sha") or ledger.git_line("rev-parse", "HEAD") or "")
    here = str((held or {}).get("cwd") or ledger.ROOT.resolve())
    record = {
        "lane": lane,
        "paths": paths,
        "started": started,
        "host": ledger.HOST,
        "pid": ledger.owner(),
        "branch": branch,
        # The base `make verdict` diffs against, and the checkout it was claimed in. Neither is
        # derivable later: a stacked branch's merge base is every sibling lane's work, and ten
        # claims shared one pid on 14 Dec. Both are facts about the moment of the claim, so a
        # widened claim keeps them rather than moving a verdict's ground under it.
        "sha": sha,
        "cwd": here,
        # The content each path held when the claim was made, by the id git names those bytes.
        # Names alone could not notice a revert and a rewrite, which is the loss that cost two
        # lanes ~25 minutes each while the ledger said `free`. Additive: a claim file without
        # this key still reads, as `content unrecorded`.
        "blobs": content_record(paths, (held or {}).get("blobs")),
        # The verbs this claim routed the lane to (`make explain`, …), bare and in priority order.
        # Stored, not recomputed: the routing is the trial's intervention, and a reader who
        # recomputes it gets today's table rather than the one this lane was handed. A widened
        # claim recomputes it for the widened set, because the promise is about the files it
        # holds now. Additive: a record without it reads `unknown`, never `no match`.
        "routed": routed_verbs(paths),
    }
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{lane}.json"
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(record, indent=1) + "\n")
    os.replace(temporary, target)

    print(
        f"{'widened to' if held is not None else 'claimed'} {len(paths)} path(s) as {lane} "
        f"since {stale.clock(started)} at {sha[:8] or 'an unknown commit'}, "
        f"expires {stale.expiry(started, ttl)} ({ttl:g} min TTL): {' '.join(paths)}"
    )
    if widened:
        # The exact line this claim became, so a lane can re-make it from the transcript alone.
        pasted = " ".join(paths)
        print(f'claim: make lanes CLAIM="{pasted}" LANE={lane}')
    print("release with: make lanes ARGS='--release --lane <this lane>'")
    warning = stale.expiring(record, ttl)
    if warning:
        print(warning)
    code = discovery(requested, root=ledger.ROOT)
    ledger.pending(requested)
    return code


def free_said(path: str, suffix: str = "") -> int:
    """`free:`, then every unclaimed worktree change the ledger could not see.

    A green `free` used to certify only that the ledger held no claim, which is not the question
    `--check` is asked. The worktree join is printed beneath it, and a clone git cannot list says
    so rather than passing as clean.
    """
    print(f"free: {path}{suffix}")
    found = unclaimed.changes(ledger.ROOT, [path])
    if found is None:
        print("  worktrees NOT MEASURED: git could not list worktrees for this checkout")
        return 0
    here = ledger.ROOT.resolve()
    for checkout, _name, minutes in found:
        where = "this checkout" if checkout.resolve() == here else str(checkout)
        waited = ledger.age(minutes) if minutes is not None else "an unknown age"
        print(f"  modified in {where} (unclaimed, {waited})")
    return 0


def check(raw: str, lane: str | None, ttl: float) -> int:
    try:
        path = claimable(raw)
    except ledger.Refusal as refusal:
        return ledger.fail(str(refusal))
    _, files = ledger.ledger_files()
    claims, broken = ledger.read_claims(files)
    suffix = f" ({len(broken)} unreadable claim(s) skipped)" if broken else ""
    for claim_ in claims:
        if path not in claim_["paths"]:
            continue
        since = stale.clock(claim_["started"])
        held = ledger.age(ledger.minutes_since(claim_["started"]))
        reason = ledger.stale_reason(claim_, ttl)
        if reason:
            return free_said(
                path,
                f" (stale claim by {claim_['lane']} since {since}, {reason}; "
                "prune with: make lanes ARGS=--prune)",
            )
        if ledger.mine(claim_, lane, ledger.owner()):  # only a held path needs to know whose it is
            moved = content_tail(claim_, path)
            print(
                f"{path}: claimed by you ({claim_['lane']}) since {since} ({held})"
                + (f", {moved}" if moved else "")
                + " - release with: make lanes ARGS='--release --lane <this lane>'"
            )
            answer = 0
        else:
            moved = content_tail(claim_, path)
            print(
                f"{path}: claimed by {claim_['lane']} since {since} ({held}, pid {claim_['pid']} "
                f"on {claim_.get('host', 'an unknown host')}, "
                f"branch {claim_.get('branch') or 'unknown'})" + (f", {moved}" if moved else "")
            )
            answer = 1
        warning = stale.expiring(claim_, ttl)
        if warning:
            print(warning)
        return answer
    return free_said(path, suffix)


def shared_dirs() -> list[str]:
    """The evidence dir and the runs dir every lane shares, and whose checkout they came from.

    Both frictions this answers were silent: a worktree's runs landed in an empty lake and its
    `RESULT.md` in a copy of `harness-local/`, and nothing printed either path. The resolution
    itself is one owner (`scripts/evidence.py` -> `tdt_test_visibility.home.shared_checkout`);
    this is the line that makes the choice visible before it costs anybody ten minutes.
    """
    try:
        # `from scripts import evidence`, never a bare `import evidence`: the repo's tracked
        # `evidence/` directory is a namespace package, and once any consumer caches it in
        # sys.modules a bare import returns that namespace (no `shared_checkout`) — the listing
        # printed NOT MEASURED instead of the dirs (PR #129's land-suite reds).
        from scripts import evidence

        checkout = evidence.shared_checkout(ledger.ROOT)
    except Exception as error:  # a wrong line must never hide the ledger
        return [f"shared  NOT MEASURED (evidence root: {type(error).__name__}: {error})"]
    lines: list[str] = []
    if checkout != ledger.ROOT.resolve():
        lines.append(f"shared  this worktree reads and writes {checkout}")
    evidence_dir = checkout / "harness-local" / "agent-workflow" / "scratch"
    runs_dir = checkout / ".cache" / "tdt-visibility" / "runs"
    lines.append(f"shared  evidence: {evidence_dir} (make evidence REL=…)")
    lines.append(f"shared  runs:     {runs_dir}")
    return lines


def routed_verbs(paths: list[str]) -> list[str]:
    """The verbs this claim routes the lane to, as the record stores them; `[]` if unmeasurable.

    A claim is a promise already kept once its row is written, so a broken index costs an empty
    set and a `NOT MEASURED` line from `discovery` -- never a failed claim. Stored here rather
    than recomputed by a reader: the routing happened at this moment, against the Makefile this
    checkout declared then, and a later reader would score the lane against a table it never saw.
    """
    try:
        import claim_kit  # pyrefly: ignore[missing-import] - same directory, on sys.path
    except Exception:  # the module itself is gone: no route to record
        return []
    try:
        return claim_kit.routed(paths, root=ledger.ROOT)
    except Exception:  # an index that cannot answer is an absence, not a failed claim
        return []


def first_command(lane: str) -> str | None:
    """The first command a lane's own `## LOG` records, or None when it recorded none.

    `docs/harness/WORKLOG.md` says the block is where a lane records its moves, and `make
    lane-start` opens it before the first probe -- so this is the lane's own account of what it
    ran, not an inference from the branch or from a receipt. A block with only its opening row
    records no command (its `why` is `lane start`), which is why the answer is None and not "".
    """
    path = ledger.ROOT / "evidence" / "worklogs" / "lanes" / f"{lane}.md"
    try:
        from harness.devx.worklog_log import log_body, log_rows
    except Exception:  # the rule module moved: the answer is unknown, never a guess
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:  # no log in this checkout: unknown, and it is not the lane's fault
        return None
    located = log_body(text)
    if located is None:
        return None
    for row in log_rows(located[0]):
        command = row.get("cmd")
        if isinstance(command, str) and command.strip():
            return command.strip()
    return None


#: `make <target>` at the head of a command, the same shape `worklog_lint` reads as a verb.
_MAKE_TARGET = re.compile(r"^make\s+([a-z][a-z0-9_-]*)")

#: A target at column zero (`name:`, not `name :=`), for reading the Makefile's own recipes.
_TARGET = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*):(?!=)")


def guarded_verbs() -> frozenset[str]:
    """The verbs this checkout's Makefile wraps in `KIT_GUARD` -- read, never restated.

    A second hand-written list is the drift the instrument exists to end: a verb gains a guard and
    the scoreboard goes on saying it cannot be corroborated, or loses one and the scoreboard waits
    for a receipt that can never arrive. The Makefile is the one owner of "which verbs are
    recorded", so it is parsed here at the moment of reading.

    A recipe line is a tab, so a **column-zero comment** between two recipe lines is a comment, not
    the end of the recipe, and it is kept as one here: resetting on it made a genuinely guarded verb
    read as unguarded -- the silent failure this parser exists to stop. A variable line or another
    target still ends the recipe. (Latent at the subject: no recipe in today's Makefile has one.)
    """
    try:
        text = (ledger.ROOT / "Makefile").read_text(encoding="utf-8")
    except OSError:  # no Makefile in this checkout: nothing can be corroborated
        return frozenset()
    found: set[str] = set()
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("\t"):  # a recipe line: it belongs to the target above it
            if current and "$(KIT_GUARD)" in line:
                found.add(current)
            continue
        target = _TARGET.match(line)
        if target:
            current = target.group(1)
        elif line.strip() and not line.lstrip().startswith("#"):
            current = None
    return frozenset(found)


def _moment(text: object) -> dt.datetime | None:
    """One timestamp as UTC-aware; a claim's `started` is local-naive, a receipt's `ts` is `Z`."""
    if not isinstance(text, str) or not text:
        return None
    try:
        parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (parsed if parsed.tzinfo else parsed.astimezone()).astimezone(dt.UTC)


def _receipts() -> list[dict]:
    """Every row of the guard's lake, or none: this reader never creates, appends or repairs it."""
    try:
        from harness.bin.tdt_test_visibility.lake_receipts import (  # pyrefly: ignore[missing-import]
            receipts_path,
        )
    except Exception:  # the lake's own module moved: the second witness is unavailable, not wrong
        return []
    try:
        text = receipts_path().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rows = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def witnessed(claim_: ledger.Claim, verb: str) -> bool:
    """Whether a receipt corroborates `verb` after this claim started, in this claim's tree.

    The lane's `## LOG` is its own prose, and one inserted `"stamp": "derived"` row with a later
    clock flips `no` to `yes` -- measured on this branch's own log. The guard's row is the second
    row: stamped by the clock, carrying the sha and branch the run happened on, and **asked**, not
    believed. `kit` is an environment variable the lane sets, so this calls
    `harness.session.receipts_rows.kit_corroborated` -- the one module that owns the boolean -- and
    a label-only row (`MEMGUARD_KIT=quick ... true`) is refused here exactly as it is by the
    adoption cell. The earliest such row at or after `claim["started"]` that belongs to this claim
    answers.
    """
    started = _moment(claim_.get("started"))
    if started is None:
        return False
    sha = str(claim_.get("sha") or "")
    branch = str(claim_.get("branch") or "")
    for row in _receipts():
        if not _corroborates(row, verb):
            continue
        when = _moment(row.get("ts"))
        if when is None or when < started:
            continue
        if (branch and row.get("branch") == branch) or (sha and row.get("sha") == sha):
            return True
    return False


def _corroborates(row: dict, verb: str) -> bool:
    """This row's command invokes `verb`: the one module's boolean, and a failure is a refusal."""
    try:
        from harness.session.receipts_rows import (  # pyrefly: ignore[missing-import]
            kit_corroborated,
        )
    except Exception:  # the adapter moved: the second witness is unavailable, not granted
        return False
    return kit_corroborated(row, verb) is True


def scoreboard(claim_: ledger.Claim) -> str:
    """`routed: make quick · first repo-fact command: pytest · match: no` -- one line per lane.

    The trial's whole intervention was the routing, and nothing stored it, so this is the row that
    makes it measurable: what the claim offered, what the lane's own log says it ran first, and
    whether the two are the same verb.

    **Two rows, and the row says which spoke.** `log+receipt` is the lane's `## LOG` **and** the
    guard's row whose `cmd` invokes the same verb; `log only` means the log claims it and no
    corroborated receipt arrived (the flip the review demonstrated); `log only — not corroborated`
    means the verb has no guard at all, so this instrument can never promote it. A forged log row
    buys `log only`, never `log+receipt`, and a **label-only** receipt (`MEMGUARD_KIT=quick … true`)
    buys the same: the receipt is asked through `kit_corroborated`, not taken on `kit`. Both rows
    were typed by the same lane, so `log+receipt` is agreement, not independence.

    **`unknown` is a value, not a zero.** A claim written before the record carried `routed`, a
    lane that recorded no command in its `## LOG`, and a routing that fits no class all print
    `unknown`: absence is UNKNOWN (§81/§194), and a match rate computed from silence is the one
    number this instrument must never quote.
    """
    routed = claim_.get("routed")
    named = [verb for verb in routed if isinstance(verb, str)] if isinstance(routed, list) else []
    command = first_command(str(claim_.get("lane") or ""))
    match = "unknown"
    if command is not None and named:
        head = _MAKE_TARGET.match(command)
        verb = head.group(1) if head else ""
        if not verb or f"make {verb}" not in named:
            match = "no"
        elif verb not in guarded_verbs():
            # `find`, `explain`, `cost`, `verdict`: no guard, so no receipt can ever arrive.
            match = "log only — not corroborated"
        else:
            match = "log+receipt" if witnessed(claim_, verb) else "log only"
    return (
        f"  routed: {' · '.join(named) or 'unknown'} · "
        f"first repo-fact command: {command or 'unknown'} · match: {match}"
    )


def listing(ttl: float) -> int:
    _, files = ledger.ledger_files()
    claims, broken = ledger.read_claims(files)
    for name in broken:
        print(f"unreadable claim {name}: not a claim this tool can read (delete it if it is dead)")
    for line in shared_dirs():
        print(line)
    if not claims:
        print("no claims")
        return 0
    stale_count = 0
    me = ledger.owner()
    for claim_ in claims:
        reason = ledger.stale_reason(claim_, ttl)
        stale_count += 1 if reason else 0
        paths = claim_["paths"]
        since_age = ledger.age(ledger.minutes_since(claim_["started"]))
        print(
            f"{claim_['lane']}  {'stale' if reason else 'live'}  since "
            f"{stale.clock(claim_['started'])} ({since_age})  "
            f"{len(paths)} path(s): {' '.join(paths)}"
        )
        # A path whose content moved under a claim is the most useful line this ledger can
        # print, and `make lanes` is where a lane looks: it must not have to run `--check` too.
        # An old row says it once, not once per path: measured on this clone's 9 live claims, a
        # row predating the record turned the listing from 19 lines into 47 of `unrecorded`.
        if isinstance(claim_.get("blobs"), dict):
            for path in paths:
                moved = content_tail(claim_, path)
                if moved:
                    print(f"  {path}: {moved}")
        else:
            print("  content unrecorded (this claim was made before claims recorded content)")
        # The scoreboard row: what this lane was routed to, what it says it ran first, and whether
        # they agree. A claim without it is not a failure of the lane -- it is a claim made
        # before the record carried `routed`, and `unknown` says exactly that.
        print(scoreboard(claim_))
    live = len(claims) - stale_count
    footer = f"{live} live claim(s)" + (f", {stale_count} stale" if stale_count else "")
    print(footer + (" - prune with: make lanes ARGS=--prune" if stale_count else ""))
    held = [
        one for one in claims if not ledger.stale_reason(one, ttl) and ledger.mine(one, None, me)
    ]
    for claim_ in held:
        print(
            f"you hold {len(claim_['paths'])} path(s) since {stale.clock(claim_['started'])} as "
            f"{claim_['lane']}: {' '.join(claim_['paths'])} - "
            "release with: make lanes ARGS='--release --lane <this lane>'"
        )
    return 0


def release(lane: str | None) -> int:
    directory, files = ledger.ledger_files()
    claims, _ = ledger.read_claims(files)
    if lane:
        targets = [claim_ for claim_ in claims if claim_["lane"] == lane]
        if not targets:
            print(f"no claim to release as {lane}")
            return 0
    else:
        me = ledger.owner()
        targets = [
            claim_ for claim_ in claims if claim_.get("host") == ledger.HOST and claim_["pid"] == me
        ]
        if len(targets) > 1:
            # Every subagent of one session shares the session's pid, so ancestry cannot tell
            # two lanes apart -- and releasing "mine" dropped a running lane's five paths three
            # times tonight. Ambiguity is refused, not resolved by guessing.
            named = ", ".join(sorted(claim_["lane"] for claim_ in targets))
            return ledger.fail(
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
            return ledger.fail(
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
            return ledger.fail(f"cannot release {source}: {error}")
        print(
            f"released {claim_['lane']} ({len(claim_['paths'])} path(s), "
            f"started {stale.clock(claim_['started'])}): {' '.join(claim_['paths'])}"
        )
    return 0
