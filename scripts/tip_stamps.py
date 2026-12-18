"""The certificate ceremony: where a wall's reading is recorded, and the one verb that takes it.

`tip_audit.py` answers one question -- *is each wall's certificate true at this tree* -- and its
`STALE` red used to end with a four-step recipe a lane had to remember (`make sabotage`,
`make parameter-proofs`, `make scenarios`, `make verify-fast`) and then `--record`. One of those
four no
lane may run, and under pressure the `--record` arrives alone, which is worse than no check at all:
it signs a certificate for a wall nobody re-read here. This module is the other half of that pair.

**What it owns, one fact each.**

- `STAMPS` -- `scripts/tip_stamps.json`, `{wall: {sha, inputs, seconds}}`: where a certificate
  lives. This module writes it, and `stamps()` below is how anything reads it, so an unreadable
  file has one answer instead of two.
- `record` -- write the input set of every wall whose inputs moved, with the sha it was read at and
  the seconds the read cost. It may not *upgrade* a certificate nobody re-read: a wall whose inputs
  did not move keeps its older sha -- unless that reading was red at another tree, which a run
  re-reading the wall here replaces -- and `only` narrows the write further, to the walls a caller
  actually ran.
- `refresh` -- the remedy as one verb. It says which walls are stale and what each cost the last
  time it was read, runs exactly their own commands, and signs the ones that *reported*: a wall
  whose run printed its own verdict is signed `state: red` or `green`, and a run that printed none
  -- a crash, a timeout, a usage error -- signs nothing and keeps its old certificate byte for
  byte. Signing happens after the loop and never inside it, so a partial refresh cannot sign for a
  wall it did not read. It is safe to cancel and single-flight: the owner file in the git dir
  refuses a second live refresh, each wall command runs in its own process group which is stopped
  (SIGTERM, short grace, SIGKILL) on signal, timeout, KeyboardInterrupt or exception, and nothing
  is signed when HEAD or the tracked worktree moved while the walls ran. `--refresh --detach`
  starts the same run in a new session and prints the log path under the git dir.
- `current` / `clause` -- whether one certificate is true at this tree and the sentence that
  says why not: its inputs match `HEAD` *and* its `sha` names a commit whose tree has the recorded
  digest. `tip_audit.walls` and `tip_audit.certs` read these, so a hand-edited `sha` is a red.
- `signal` -- the cheap pre-push signal (`--signal`): it reads the certificate **at `HEAD`** and
  reds when `HEAD`'s stamp is stale (a wall input moved in the branch's commits, or a refresh was
  left uncommitted) -- naming the wall, the moved input and `scripts/tip_stamps.json` to commit.
  It only reads; a hand signature may not clear what it names.
- `main` -- `--record`, `--refresh` (with `--detach`) and `--signal`. The audit's own page stays in
  `tip_audit.py`, which delegates the writing modes here so that a documented
  `make tip-audit ARGS=--record` keeps working.

**The import runs one way, and `tip_audit` is upstream.** A wall's command, its declared inputs,
its digest and its staleness are the audit's vocabulary (`WALLS`, `wall_paths`, `inputs_digest`,
`walls`), so this module never re-derives what a wall is. It imports `tip_audit` inside the two
functions that need the table and not at module load: the audit imports *this* module to read the
certificate it grades, so a module-level import here would be a cycle, and the direction keeps the
verb a lane types from pulling the audit's page into its own startup.

Why a file at all, and why a reading is signed by a human's `--record` rather than by a run: see
`tip_audit.py`'s docstring. In short, on 15 Dec four walls were quoted as current for three hours
while each was green at its own sha, and a printed warning is what a manager scrolls past.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import sabotage  # noqa: E402  # pyrefly: ignore[missing-import]
import wall_process  # noqa: E402  # pyrefly: ignore[missing-import]

if TYPE_CHECKING:  # the audit is imported at call time, so its name is needed only here
    import tip_audit

#: Where each wall's certificate lives: `{wall: {sha, inputs, seconds}}`. Data, beside the
#: catalogues it names, because a certificate a reviewer cannot read in a diff is not a claim
#: anyone can audit.
STAMPS = ROOT / "scripts" / "tip_stamps.json"

#: What one wall's command may spend before it is a hang rather than a read. The harness's own caps
#: are 500/900 s (`docs/harness/CAPACITY.md`), and a wall that outlives this is a finding, never a
#: refresh: the cap exists so a wedged command cannot freeze the lane that typed the remedy.
RUN_CAP = 900.0

#: How long a cancelled or timed-out wall gets to put its mutation back before its process group
#: is killed. `make sabotage` restores from its in-memory copy on SIGTERM, so this grace is the
#: difference between a stranded mutant and a tree restored byte for byte.
TERM_GRACE = wall_process.TERM_GRACE

#: The one-refresh owner file, inside the worktree's git dir so it is never tracked and never
#: makes the tree dirty: `{pid, start, lane}`. A second refresh refuses while `pid` is alive; a
#: dead pid is a stale lock and is cleared.
LOCK_NAME = "walls-refresh.lock"


def _parse(text: str) -> dict[str, dict[str, str]]:
    """The certificate table in `text`, or `{}` when it is not one."""
    try:
        raw = json.loads(text)
    except ValueError:
        return {}
    walls = raw.get("wall") if isinstance(raw, dict) else None
    return (
        {k: v for k, v in walls.items() if isinstance(v, dict)} if isinstance(walls, dict) else {}
    )


def stamps() -> dict[str, dict[str, str]]:
    """The recorded certificates, `{wall: {sha, inputs, seconds}}`; empty when unreadable."""
    try:
        return _parse(STAMPS.read_text(encoding="utf-8"))
    except OSError:
        return {}


def at_ref(root: Path = ROOT, ref: str = "HEAD") -> dict[str, dict[str, str]]:
    """The certificate as committed at `ref`: the stamp the pushed tip carries."""
    import tip_audit  # late: `tip_audit` imports this module for the certificate it grades

    try:
        rel = STAMPS.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return {}
    return _parse(tip_audit.git("show", f"{ref}:{rel}", root=root))


def current(stamp: Mapping[str, str], paths: tuple[str, ...], root: Path = ROOT) -> bool:
    """Whether one certificate is true at this tree: inputs match `HEAD` and its sha names them.

    Two questions, because the digest alone was blind to a hand-edited `sha`: `tip_audit` compared
    the recorded `inputs` with `HEAD`'s tree, so swapping `sha` for any other value still printed
    `ok` (the review's probe, 17 Dec). The second read asks `git ls-tree` at the stamp's own `sha`,
    so a sha that names another tree, or no commit in this checkout, cannot keep the certificate.
    """
    import tip_audit

    recorded = str(stamp.get("inputs") or "")
    if not recorded or tip_audit.inputs_digest(paths, root) != recorded:
        return False
    return tip_audit.inputs_digest(paths, root, str(stamp.get("sha") or "")) == recorded


def _moved(paths: tuple[str, ...], sha: str, root: Path = ROOT) -> list[str] | None:
    """Which of a wall's inputs differ between the stamped tree and `HEAD`, or `None` if unknown.

    `git diff` and not a second digest: the refusal has to say *how many* and *which*, because
    "the files that make its number have moved" cannot tell a reader whether to re-read one wall or
    all four. A stamp whose sha this checkout does not have returns `None` -- the sentence then
    reports the input count it does know rather than a count of zero it does not.
    """
    import tip_audit

    if not paths or not tip_audit.git(
        "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root
    ):
        return None
    listing = tip_audit.git("diff", "--name-only", sha, "HEAD", "--", *paths, root=root)
    return [one for one in listing.split("\n") if one]


def clause(stamp: Mapping[str, str], sha: str, paths: tuple[str, ...], root: Path = ROOT) -> str:
    """The accusation against a certificate that did not hold: moved inputs, or a lying sha.

    `tip_audit.certs` prints this after the wall's stamp sha and `HEAD`. Order is the point: a
    recorded input set that still matches `HEAD` can only mean the `sha` names no commit whose tree
    carries it, which is the hand-edited provenance the audit could not see; otherwise the inputs
    themselves moved and the sentence quantifies how many of how many, naming the first few.
    """
    import tip_audit

    recorded = str(stamp.get("inputs") or "")
    if tip_audit.inputs_digest(paths, root) == recorded:
        named = tip_audit.git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root)
        if not named:
            return (
                f"its sha {sha or '(none)'} names no commit in this checkout, so the recorded "
                f"inputs {recorded or '(none)'} were not read at it"
            )
        got = tip_audit.inputs_digest(paths, root, sha) or "(none)"
        return (
            f"its sha {sha} names a tree whose input digest is {got}, not the recorded {recorded}"
        )
    moved = _moved(paths, sha, root)
    if not moved:
        return f"its input set is not the one recorded ({len(paths)} input(s) at this tree)"
    shown = ", ".join(moved[:3]) + (f", +{len(moved) - 3} more" if len(moved) > 3 else "")
    return f"{len(moved)} of {len(paths)} input(s) have changed since ({shown})"


def _now() -> str:
    """One clock reading for the owner file, ISO with local offset so a reader can compare."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _git_dir(root: Path) -> Path:
    """This worktree's git dir; the lock and detached log live here, never in the tracked tree."""
    import tip_audit  # late: the audit imports this module for the certificate it grades

    out = tip_audit.git("rev-parse", "--absolute-git-dir", root=root)
    return Path(out) if out else root / ".git"


def _lane(root: Path) -> str:
    """Which lane owns this refresh: the `LANE` env a lane exports, else the branch name."""
    import tip_audit

    return (
        os.environ.get("LANE")
        or tip_audit.git("rev-parse", "--abbrev-ref", "HEAD", root=root)
        or "unknown"
    )


def _pid_alive(pid: object) -> bool:
    """Whether `pid` is a live process: `EPERM` means alive but owned by someone else."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _owner(path: Path) -> dict[str, object]:
    """The owner JSON, or an empty mapping when the lock is missing, corrupt or half-written."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


class _Busy(RuntimeError):
    """Another live refresh owns the lock; its message is the refusal a second refresh prints."""


def _hold_lock(root: Path) -> Path:
    """Acquire the one-refresh owner file atomically, clearing a dead owner's stale lock."""
    path = _git_dir(root) / LOCK_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            break
        except FileExistsError:
            held = _owner(path)
            pid = held.get("pid")
            if _pid_alive(pid):
                raise _Busy(
                    f"a wall refresh is already running (pid {pid}, lane "
                    f"{held.get('lane', 'unknown')}, started {held.get('start', 'unknown')}) — "
                    f"wait for it or kill it first (lock {path})"
                ) from None
            with suppress(FileNotFoundError):
                path.unlink()
            if held:
                print(
                    f"walls-refresh: cleared stale lock from dead pid {pid or 'unknown'} ({path})",
                    file=sys.stderr,
                )
    owner = {"pid": os.getpid(), "start": _now(), "lane": _lane(root)}
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(owner, handle, sort_keys=True)
            handle.write("\n")
    except BaseException:
        with suppress(FileNotFoundError):
            path.unlink()
        raise
    return path


def _release_lock(path: Path) -> None:
    """Release the lock only when this process still owns it."""
    with suppress(OSError, ValueError):
        if _owner(path).get("pid") == os.getpid():
            path.unlink()


def _refuse_dirty() -> int:
    """The one sentence for a stamp on a checkout that is not a commit: `record` and `refresh`."""
    print(
        "tip-audit: refusing to record on a dirty tree - a stamp names a commit, and this "
        "checkout is not one",
        file=sys.stderr,
    )
    return 2


def record(
    root: Path = ROOT,
    only: frozenset[str] | None = None,
    seconds: Mapping[str, float] | None = None,
    states: Mapping[str, str] | None = None,
) -> int:
    """Write the input set of every wall whose inputs moved, with the sha it was read at.

    A dirty tree is a refusal (2): the stamp names a commit, and a checkout mid-edit is not one.
    What the file asserts is that somebody read the wall here -- true or red, `make sabotage`'s
    own verdict stays the wall's -- so the next tree that moves an input has to read it again.
    A wall whose inputs did *not* move keeps its older reading: `--record` may never upgrade a
    certificate nobody re-read, which would let one lane's re-read sign for the other three. The
    exception is a red reading taken at another tree: it is evidence about that tree, so a run
    that re-read the wall here replaces it even when the digest matches.

    `only` narrows that further, to the walls a caller actually ran (`refresh` below), so a
    refresh that read three walls cannot sign the fourth; `seconds` is what each of those reads
    cost, kept beside the certificate because the next lane has to be told the price before it
    pays it, and `states` is what the reading *said*.

    **A stamp written without a `state` is hand-signed, and a hand signature may not clear a red.**
    `--record` alone is a person saying "I read it", never a run saying "it is current", and until
    17 Dec that difference was invisible: `--record` on a two-red tree left `make tip-audit`
    printing `0 of 4 wall(s) STALE`, exit 0, with no wall run and every `state` dropped -- the
    escape hatch that skips the reading, used to erase the reading's verdict. So a hand-signed
    stamp grades `UNSIGNED` in the audit (red, whatever its inputs say) and this function returns
    2 with the walls named: `refresh` is the verb that runs a wall's own command and signs what it
    printed. A tree where nothing moved still records and exits 0.
    """
    import tip_audit  # late: `tip_audit` imports this module for the certificate it grades

    if tip_audit.tree_condition(root) != "clean":
        return _refuse_dirty()
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root) or "?"
    kept = stamps()
    rows: dict[str, dict[str, str]] = {}
    moved: list[str] = []
    for wall in tip_audit.WALLS:
        name = wall.name
        paths = tip_audit.wall_paths(wall, root)
        digest = tip_audit.inputs_digest(paths, root)
        if not digest:
            print(
                f"tip-audit: {name} has no input set at {head} - nothing recorded", file=sys.stderr
            )
            return 2
        if only is not None and name not in only:
            if kept.get(name):
                rows[name] = kept[name]
            continue
        said = (states or {}).get(name)
        old = kept.get(name, {})
        # Keep a certificate on the same tree -- unless a caller brought the verdict it never had.
        # A hand signature is only ever replaced by a run's, and `refresh` is the caller that has
        # one; without this, `--record`'s refusal names a verb that cannot clear what it wrote.
        # A *red* reading is the other exception: it is evidence about the tree it was read at,
        # never a clearance for this one, so a run that re-read the wall here replaces it even
        # when the digest matches -- a fix outside the declared table cannot move the digest.
        signed = bool(old.get("state"))
        red_elsewhere = old.get("state") == "red" and old.get("sha") != head
        if old.get("inputs") == digest and (signed or not said) and not (said and red_elsewhere):
            rows[name] = old
            continue
        stamp = {"sha": head, "inputs": digest}
        cost = (seconds or {}).get(name, kept.get(name, {}).get("seconds"))
        if isinstance(cost, (int, float)):
            stamp["seconds"] = round(float(cost), 1)
        if said in ("red", "green"):
            stamp["state"] = said
        rows[name] = stamp
        moved.append(name)
    STAMPS.write_text(json.dumps({"wall": rows}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    hand = [name for name in moved if not rows[name].get("state")]
    if hand:
        # Two refusals share this exit code, so say which one a reader hit. `cleared` is a run's
        # reading about to be dropped; `unread` is a wall that moved with nobody having read it.
        cleared = [name for name in hand if kept.get(name, {}).get("state")]
        unread = [name for name in hand if name not in cleared]
        if cleared:
            at = ", ".join(f"{name} at {kept[name].get('sha')}" for name in cleared)
            print(
                f"tip-audit: {at}: a run signed a reading here, and a hand signature would clear "
                "it without reading it again",
                file=sys.stderr,
            )
        if unread:
            print(
                f"tip-audit: {', '.join(unread)}: the wall moved and no run has read it here, so "
                "a hand signature cannot make its inputs current",
                file=sys.stderr,
            )
        print(
            "tip-audit: `make tip-audit` grades hand-signed walls UNSIGNED (red) until a wall's "
            "own command signs one: `make walls-refresh` runs exactly those commands and signs "
            "what they printed",
            file=sys.stderr,
        )
        return 2
    verdicts = [f"{name} {rows[name]['state']}" for name in moved if rows[name].get("state")]
    print(
        f"tip-audit: recorded {', '.join(moved) or 'nothing new'} at {head} in {STAMPS.name} - "
        "that says each was read at this tree, so the next tree that moves an input must read "
        "it again; "
        f"kept {sorted(set(rows) - set(moved)) or 'none'} at their own shas"
        + (f"; the reads said {', '.join(verdicts)}" if verdicts else "")
    )
    return 0


def _secs(seconds: float) -> str:
    """One duration, one decimal, a unit: a number a lane compares against its own clock."""
    return f"{float(seconds):.1f} s"


def _cost(seconds: object) -> str:
    """What this wall's last read cost, or the cap when nobody has measured it on this tree."""
    if isinstance(seconds, (int, float)):
        return f"{_secs(seconds)}, last read"
    return f"unmeasured, {RUN_CAP:g} s cap"


def _reported(wall: tip_audit.Wall, kind: str, out: str) -> bool:
    """Did the command finish and print the wall's own verdict line -- or merely fail?

    The distinction the whole verb rests on. `make sabotage` exits 1 on its coverage pin *after*
    printing `26/26 guards bit`, and `make parameter-proofs` exits 2 after printing `15 proved`:
    those
    ran and reported, so they are red readings. A crash, a missing module or a usage error prints
    output too and reports nothing, and that is `rg` exit 127 beside `rg` exit 1 -- never ran,
    beside ran and found none. A timeout never finished, so its output is not a reading whatever it
    says. A wall that declares no line is only read on exit 0: the conservative direction.
    """
    if kind == "timeout":
        return False
    if not wall.verdict:
        return kind == "green"
    return re.search(wall.verdict, out) is not None


def _verdict_line(out: str, pattern: str) -> str:
    """The wall's own sentence, echoed: the ledger of *why* it is red stays where it belongs."""
    said = [one for one in out.splitlines() if one.strip() and re.search(pattern, one)]
    return " ".join(said[-1].split())[:160] if said else " ".join(out.split())[-160:]


def _tree_state(root: Path) -> tuple[str, str]:
    """The pre/post reading that must match: HEAD and the tracked worktree's porcelain status."""
    import tip_audit

    head = tip_audit.git("rev-parse", "HEAD", root=root)
    status = tip_audit.git("status", "--porcelain", root=root)
    return head, status


def _refuse_concurrent(before: tuple[str, str], after: tuple[str, str]) -> int:
    """Refuse to sign anything when the tracked tree moved while the walls were running."""
    detail: list[str] = []
    if before[0] != after[0]:
        detail.append(f"HEAD moved {before[0][:9] or '?'} -> {after[0][:9] or '?'}")
    if before[1] != after[1]:
        status = " | ".join(after[1].splitlines())[:160] or "clean"
        detail.append(f"worktree changed (was clean, now {status})")
    print(
        "tip-audit: NOT RECORDED: tracked files changed while the walls ran ("
        + "; ".join(detail)
        + ") — a reading taken on one tree cannot be signed for another; nothing recorded",
        file=sys.stderr,
    )
    return 2


def _detached_argv(root: Path) -> list[str]:
    """The command a detached refresh runs: this script at the repo root, else the library call."""
    if root.resolve() == ROOT.resolve():
        return [sys.executable, "-u", str(Path(__file__).resolve()), "--refresh"]
    return [
        sys.executable,
        "-u",
        "-c",
        "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
        "import tip_stamps; raise SystemExit(tip_stamps.refresh(Path(sys.argv[2])))",
        str(ROOT / "scripts"),
        str(root),
    ]


def _popen(argv: list[str], **kwargs: Any) -> subprocess.Popen[str]:
    """The detach spawn seam: tests replace this without stubbing git's own subprocess calls."""
    return subprocess.Popen(argv, **kwargs)  # noqa: S603 - our own interpreter and module path


def _detached_refresh(root: Path = ROOT) -> int:
    """Start `--refresh` in a new session with its output in the git dir's log; print the log."""
    try:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        log = _git_dir(root) / f"walls-refresh-{stamp}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        # A make command-line variable is exported to this process; `ARGS=--detach` reaching the
        # walls' own recipes expands `$(ARGS)` into a usage error. The child runs the walls, not
        # the make invocation, so make's variable environment stops here.
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("ARGS", "MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES")
        }
        with log.open("ab") as handle:
            child = _popen(
                _detached_argv(root),
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                close_fds=True,
            )
    except OSError as error:
        print(f"walls-refresh: could not detach: {error}", file=sys.stderr)
        return 2
    print(f"walls-refresh: detached refresh pid {child.pid}; log: {log}")
    print(f"walls-refresh: follow with `tail -f {log}`; the certificate is `make tip-audit`")
    return 0


def _read_stale(
    root: Path,
    stale: list[str],
    table: dict[str, str],
    by_name: Mapping[str, tip_audit.Wall],
) -> tuple[dict[str, float], dict[str, str], list[tuple[str, str]]]:
    """Run the stale walls one at a time under the cancellation-safe runner."""
    read: dict[str, float] = {}
    states: dict[str, str] = {}
    red: list[tuple[str, str]] = []
    with wall_process.WallRunner(root, RUN_CAP, TERM_GRACE) as runner:
        for name in stale:
            command = table.get(name)
            if not command:
                red.append((name, "no command says how to re-read it"))
                continue
            print(f"  reading {name}: {command}", flush=True)
            kind, out, seconds = runner.run(command)
            wall = by_name[name]
            if not _reported(wall, kind, out):
                said = sabotage._last_line(out) or "it printed nothing"
                red.append((name, f"{kind} in {_secs(seconds)} with no verdict: {said}"))
                continue
            states[name] = "green" if kind == "green" else "red"
            read[name] = seconds
            print(
                f"  {name:<12} {states[name]} in {_secs(seconds)} — "
                f"{_verdict_line(out, wall.verdict)}",
                flush=True,
            )
    return read, states, red


def refresh(root: Path = ROOT) -> int:
    """Re-read every wall whose certificate is not current, then record -- nothing that did not run.

    The refusal in `tip_audit.certs` names this verb rather than one of four recipes, and this is
    that verb: it computes each wall's digest, says which, states what each of those cost the last
    time it was read and the total *before* spending it, runs exactly their commands, and records
    after the loop rather than inside it. It is also the only thing that signs a verdict, so it
    picks up the walls `--record` left `UNSIGNED`: those are current, not stale, and still want a
    run.

    Three prices, all paid here rather than discovered later: a wall that finished and printed its
    own verdict is signed whatever its exit code, with `state` saying what it said -- `make
    sabotage` exits 1 on its coverage pin and that is a red *reading*, not an absentee -- while a
    wall that printed no verdict keeps its old certificate and is named on stderr, a wall whose
    digest did not move is not run at all unless its last reading was red at another tree (a red
    stamp is not a clearance, and a fix outside the declared table leaves the digest still while
    the wall moves), and one command's failure does not throw away the reads beside it.

    Each line it runs is the wall's own `remedy`, and the digest it compares is derived from the
    wall's `command`: two facts, one row each, adjacent where a reader argues with them.

    It is safe to cancel: one refresh at a time is enforced by an owner file in the worktree's git
    dir, each wall runs in its own process group and the group is stopped on signal, timeout,
    KeyboardInterrupt or exception, and nothing is signed when HEAD or the tracked worktree moved
    while the walls ran.
    """
    try:
        lock = _hold_lock(root)
    except _Busy as busy:
        print(f"walls-refresh: {busy}", file=sys.stderr)
        return 2
    try:
        return _refresh_locked(root)
    except wall_process.Stopped as stop:
        print(
            f"walls-refresh: interrupted by signal {stop.signum} - stopped the wall's process "
            "group and signed nothing",
            file=sys.stderr,
        )
        return 128 + stop.signum
    finally:
        _release_lock(lock)


def _refresh_locked(root: Path) -> int:
    """The refresh body under the lock: read what is stale, and sign only a tree that held still."""
    import tip_audit  # late: `tip_audit` imports this module for the certificate it grades

    if tip_audit.tree_condition(root) != "clean":
        return _refuse_dirty()
    before = _tree_state(root)
    if before[1]:
        return _refuse_dirty()
    head = tip_audit.git("rev-parse", "--short", "HEAD", root=root) or "?"
    table = {wall.name: wall.remedy for wall in tip_audit.WALLS}
    current = tip_audit.walls(root)
    stale = [
        one[0] for one in current if one[3] != tip_audit.OK or (one[4] == "red" and one[2] != head)
    ]
    if not stale:
        print(
            f"walls-refresh: 0 of {len(current)} wall(s) to re-read at {head} - nothing to "
            "re-read, nothing spent"
        )
        return 0
    kept = stamps()
    cost = {name: kept.get(name, {}).get("seconds") for name in stale}
    print(f"walls-refresh: {len(stale)} of {len(current)} wall(s) to re-read at {head}:")
    for name in stale:
        print(f"  {name:<12} {_cost(cost[name]):<26} {table.get(name, 'no command declared')}")
    measured = [one for one in cost.values() if isinstance(one, (int, float))]
    unmeasured = len(stale) - len(measured)
    print(
        f"  {'total':<12} {_secs(sum(measured))} measured"
        + (f" + {unmeasured} unmeasured" if unmeasured else "")
        + ", then recorded"
    )
    by_name = {wall.name: wall for wall in tip_audit.WALLS}
    read, states, red = _read_stale(root, stale, table, by_name)
    after = _tree_state(root)
    if after != before:
        return _refuse_concurrent(before, after)
    if red:
        for name, why in red:
            print(f"tip-audit: NOT RECORDED {name}: {why}", file=sys.stderr)
        print(
            "tip-audit: a stamp says the wall was read *here*, and a run that printed no verdict "
            "did not read it -- a crash, a timeout or a usage error is not a red reading. Those "
            "certificates keep their own shas. The walls that did report are recorded, so a second "
            "attempt pays only for these",
            file=sys.stderr,
        )
        if read:
            record(root, only=frozenset(read), seconds=read, states=states)
        return 2
    return record(root, only=frozenset(read), seconds=read, states=states)


def signal(root: Path = ROOT) -> int:
    """The cheap pre-push signal: name a stale wall stamp, the moved input and the file to commit.

    Wired first in `make verify-changed`, so a lane meets it before a push instead of in
    `land-check`/CI after one -- and *not* in `verify-static-changed`, whose own gates the sabotage
    wall runs (`make verify-static-changed BASE=HEAD`): a HEAD-stale red there fails their baseline
    before the mutation, and `walls-refresh` could never re-read the wall that breaks.

    It reads the certificate **at `HEAD`**, not the working-tree copy: `rederive.py` refreshes
    `scripts/tip_stamps.json` in the checkout, and a lane that pushes without adding it leaves
    `HEAD`'s certificate stale -- passing `make tip-audit` here and failing `test_tip_audit` and
    the land-check pins on the pushed tip. When the worktree copy is already current, the red says
    to commit it instead of re-reading the wall again. A working-tree edit is not the pushed tip and
    does not red: HEAD is what a push carries, and the sabotage wall mutates a wall input in the
    worktree before running its gate. It never writes: signing is `refresh`'s job, and only a
    wall's own read signs one.

    A shallow checkout (`git rev-parse --is-shallow-repository`) keeps `HEAD`'s tree but not
    every stamped ancestor commit: when the recorded inputs match `HEAD`'s tree and only the
    stamp's `sha` is unresolvable, it is *unverifiable*, not stale. The signal refuses
    `NOT MEASURED` (exit 2) naming those walls and the deepen remedy (`git fetch --unshallow`,
    CI `fetch-depth: 0`) rather than call a true stamp stale or silently pass it; inputs that
    differ from the recorded digest remain a red at any depth.
    """
    import tip_audit

    head = tip_audit.git("rev-parse", "--short=9", "HEAD", root=root) or "?"
    shallow = tip_audit.git("rev-parse", "--is-shallow-repository", root=root) == "true"
    committed = at_ref(root)
    working = stamps()
    redo = "run `uv run python scripts/rederive.py` (`make walls-refresh`), then commit"
    red: list[str] = []
    unverified: list[str] = []
    for wall in tip_audit.WALLS:
        name = wall.name
        paths = tip_audit.wall_paths(wall, root)
        stamp = committed.get(name, {})
        if current(stamp, paths, root):
            continue
        sha = str(stamp.get("sha") or "")
        recorded = str(stamp.get("inputs") or "")
        # `and sha`: a stamp that names no commit is malformed, not unverifiable — `rev-parse`
        # fails for an empty sha too, so without this the shallow excuse coerced it to NOT MEASURED
        # (exit 2) where a full clone reds it (review wall-signal-followups-1, followup 1).
        if (
            shallow
            and sha
            and recorded
            and tip_audit.inputs_digest(paths, root) == recorded
            and not tip_audit.git(
                "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root
            )
        ):
            unverified.append(
                f"{name}: its sha {sha or '(none)'} is not in this shallow checkout, so its "
                f"recorded inputs ({len(paths)} input(s)) cannot be verified at it"
            )
            continue
        where = (
            clause(stamp, sha, paths, root)
            if stamp
            else f"no certificate is recorded at HEAD for its {len(paths)} input(s)"
        )
        remedy = (
            "the working tree already has the refreshed certificate — commit"
            if current(working.get(name, {}), paths, root)
            else redo
        )
        red.append(f"{name}: HEAD's stamp is stale — {where}; {remedy} scripts/tip_stamps.json")
    if red:
        print(f"wall-signal: RED at {head} — {len(red)} wall(s) need a fresh certificate")
        for line in red:
            print(f"wall-signal: {line}")
        for line in unverified:
            print(f"wall-signal: NOT MEASURED — {line}")
        return 1
    if unverified:
        print(
            f"wall-signal: NOT MEASURED at {head} — shallow checkout cannot verify "
            f"{len(unverified)} wall(s)' recorded sha; deepen with `git fetch --unshallow` "
            "(CI: `fetch-depth: 0`)"
        )
        for line in unverified:
            print(f"wall-signal: {line}")
        return 2
    print(
        f"wall-signal: {len(tip_audit.WALLS)} wall(s) current at {head} — "
        "scripts/tip_stamps.json matches every wall's input digest"
    )
    return 0


USAGE = (
    "usage: tip_stamps.py --record   (hand-sign this tree for every wall whose inputs moved: no "
    "verdict, so the audit grades them UNSIGNED -- red -- and this exits 2 until a run signs "
    "them; clean tree only)\n"
    "       tip_stamps.py --refresh  (re-read every stale wall with its own command, sign the "
    "walls that printed their verdict -- red or green -- and record nothing else; clean tree "
    "only)\n"
    "       tip_stamps.py --signal   (the cheap pre-push signal: red when HEAD's stamp is stale "
    "or a wall input moved in the working tree, naming the wall, the moved input and the "
    "scripts/tip_stamps.json to commit; reads, never writes)\n"
    "       tip_stamps.py --refresh --detach  (start that refresh in a new session, print the log "
    "path under this worktree's git dir, and return)\n"
    "       (the audit itself is `scripts/tip_audit.py`, and `make tip-audit` runs it)"
)

MODES = frozenset({"--record", "--refresh", "--signal"})
FLAGS = frozenset({"--detach"})


def main(argv: list[str], root: Path = ROOT) -> int:
    """The two modes that write a certificate. An argument nobody audited must not sign anything."""
    if not argv:
        print(f"tip-stamps: no mode given - nothing recorded\n{USAGE}", file=sys.stderr)
        return 2
    unknown = [one for one in argv if one not in MODES and one not in FLAGS]
    modes = [one for one in argv if one in MODES]
    flags = [one for one in argv if one in FLAGS]
    if unknown or len(set(argv)) != len(argv) or len(modes) != 1:
        print(
            f"tip-stamps: {unknown or argv} is not one mode of this verb - nothing recorded\n"
            f"{USAGE}",
            file=sys.stderr,
        )
        return 2
    if flags and modes != ["--refresh"]:
        print(
            f"tip-stamps: --detach is only for --refresh - nothing recorded\n{USAGE}",
            file=sys.stderr,
        )
        return 2
    if modes == ["--signal"]:
        return signal(root)
    if flags:
        return _detached_refresh(root)
    return refresh(root) if modes[0] == "--refresh" else record(root)


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
