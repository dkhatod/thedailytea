"""The certificate ceremony: where a wall's reading is recorded, and the one verb that takes it.

`STAMPS` is `scripts/tip_stamps.json`, `{wall: {sha, inputs, seconds}}`. `record` signs only
walls whose inputs moved or whose old red reading was at another tree; `refresh` runs exactly the
stale walls' own commands with per-wall timeouts and signs only what reported a verdict. A crash,
timeout or usage error signs nothing. `--refresh --wall NAME` refreshes one wall at a time under
its own timeout; `--refresh --detach` starts the same run in a new session. Single-flight,
cancel-safe and clean-tree only: nothing is signed when HEAD or the tracked worktree moved while
the walls ran. `current`/`clause` grade a stamp (`sha` ancestor of `HEAD`, digest at both);
`signal` reads HEAD's certificate for the cheap pre-push red. `tip_audit` owns `WALLS` and
imports this module, so this module imports `tip_audit` only inside functions.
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
from tip_signal import reachable, signal  # noqa: E402  # pyrefly: ignore[missing-import]

if TYPE_CHECKING:  # the audit is imported at call time, so its name is needed only here
    import tip_audit

STAMPS = ROOT / "scripts" / "tip_stamps.json"

RUN_CAP = 900.0
WALL_CAPS: dict[str, float] = {
    "sabotage": 600.0,
    "parameter-proofs": 600.0,
    "scenarios": 240.0,
    "parity": 240.0,
}


def wall_cap(name: str) -> float:
    return min(RUN_CAP, WALL_CAPS.get(name, RUN_CAP))


TERM_GRACE = wall_process.TERM_GRACE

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

    The digest alone was blind to a hand-edited `sha`; the second read asks `git ls-tree` at the
    stamp's own `sha`, and the sha must be an ancestor of `HEAD` so an object only a local
    clone holds (a dangling pre-rebase commit) cannot keep the certificate.
    """
    import tip_audit

    recorded = str(stamp.get("inputs") or "")
    sha = str(stamp.get("sha") or "")
    if not recorded or tip_audit.inputs_digest(paths, root) != recorded:
        return False
    return reachable(sha, root) and tip_audit.inputs_digest(paths, root, sha) == recorded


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

    `tip_audit.certs` prints this after the wall's stamp sha and `HEAD`. A sha that resolves locally
    is refused when it is not reachable from `HEAD`; a digest match with a reachable sha names
    another tree; otherwise the inputs moved, quantified and naming the first few.
    """
    import tip_audit

    recorded = str(stamp.get("inputs") or "")
    named = tip_audit.git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root)
    if named and not reachable(sha, root):
        return (
            f"its sha {sha} is not reachable from HEAD (a dangling or non-ancestor commit), so "
            f"the recorded {recorded or '(none)'} were not read here"
        )
    if tip_audit.inputs_digest(paths, root) == recorded:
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
    A wall whose inputs did *not* move keeps its older reading only when that sha is reachable from
    `HEAD`; `--record` may never upgrade a certificate nobody re-read, which would let one lane's
    re-read sign for the other three. The exception is a red reading taken at another tree: a run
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
        signed = bool(old.get("state"))
        red_elsewhere = old.get("state") == "red" and old.get("sha") != head
        keep = old.get("inputs") == digest and reachable(str(old.get("sha") or ""), root)
        if keep and (signed or not said) and not (said and red_elsewhere):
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


def _cost(name: str, seconds: object) -> str:
    if isinstance(seconds, (int, float)):
        return f"{_secs(seconds)}, last read"
    return f"unmeasured, {wall_cap(name):g} s cap"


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


def _detached_refresh(root: Path = ROOT, walls: list[str] | None = None) -> int:
    """Start `--refresh` in a new session with its output in the git dir's log; print the log."""
    try:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        log = _git_dir(root) / f"walls-refresh-{stamp}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("ARGS", "MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES")
        }
        with log.open("ab") as handle:
            argv = _detached_argv(root)
            for name in sorted(set(walls or ())):
                argv += ["--wall", name]
            child = _popen(
                argv,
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
            kind, out, seconds = runner.run(command, cap=wall_cap(name))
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


def refresh(root: Path = ROOT, walls: frozenset[str] | None = None) -> int:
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
        return _refresh_locked(root, walls)
    except wall_process.Stopped as stop:
        print(
            f"walls-refresh: interrupted by signal {stop.signum} - stopped the wall's process "
            "group and signed nothing",
            file=sys.stderr,
        )
        return 128 + stop.signum
    finally:
        _release_lock(lock)


def _refresh_locked(root: Path, walls: frozenset[str] | None = None) -> int:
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
    known = {wall.name for wall in tip_audit.WALLS}
    unknown = sorted(set(walls or ()) - known)
    if unknown:
        print(
            f"walls-refresh: unknown wall(s) {', '.join(unknown)} — choose from "
            f"{', '.join(sorted(known))}",
            file=sys.stderr,
        )
        return 2
    stale = [
        one[0] for one in current if one[3] != tip_audit.OK or (one[4] == "red" and one[2] != head)
    ]
    remaining = [name for name in stale if walls is not None and name not in walls]
    if walls is not None:
        stale = [name for name in stale if name in walls]
    if not stale:
        if remaining:
            print(
                f"walls-refresh: selected wall(s) current at {head}; {len(remaining)} other "
                f"wall(s) still stale: {', '.join(remaining)}"
            )
            return 0
        print(
            f"walls-refresh: 0 of {len(current)} wall(s) to re-read at {head} - nothing to "
            "re-read, nothing spent"
        )
        return 0
    kept = stamps()
    cost = {name: kept.get(name, {}).get("seconds") for name in stale}
    print(f"walls-refresh: {len(stale)} of {len(current)} wall(s) to re-read at {head}:")
    for name in stale:
        print(
            f"  {name:<12} {_cost(name, cost[name]):<26} {table.get(name, 'no command declared')}"
        )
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
    code = record(root, only=frozenset(read), seconds=read, states=states)
    if remaining:
        print(
            f"walls-refresh: {len(remaining)} other wall(s) still stale at {head}: "
            f"{', '.join(remaining)} — refresh them with --wall or a full --refresh"
        )
    return code


USAGE = (
    "usage: tip_stamps.py --record   (hand-sign this tree for every wall whose inputs moved: no "
    "verdict, so the audit grades them UNSIGNED -- red -- and this exits 2 until a run signs "
    "them; clean tree only)\n"
    "       tip_stamps.py --refresh  (re-read every stale wall with its own command, sign the "
    "walls that printed their verdict -- red or green -- and record nothing else; clean tree "
    "only; --wall NAME narrows it to named walls, each under its own timeout)\n"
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
    args = list(argv)
    walls: list[str] = []
    while "--wall" in args:
        at = args.index("--wall")
        if at + 1 >= len(args):
            print("tip-stamps: --wall needs a wall name - nothing recorded", file=sys.stderr)
            return 2
        walls.append(args.pop(at + 1))
        del args[at]
    unknown = [one for one in args if one not in MODES and one not in FLAGS]
    modes = [one for one in args if one in MODES]
    flags = [one for one in args if one in FLAGS]
    if unknown or len(set(args)) != len(args) or len(modes) != 1:
        print(
            f"tip-stamps: {unknown or args} is not one mode of this verb - nothing recorded\n"
            f"{USAGE}",
            file=sys.stderr,
        )
        return 2
    if (flags or walls) and modes != ["--refresh"]:
        print(
            f"tip-stamps: --detach/--wall are only for --refresh - nothing recorded\n{USAGE}",
            file=sys.stderr,
        )
        return 2
    if modes == ["--signal"]:
        return signal(root)
    if flags:
        return _detached_refresh(root, walls)
    return refresh(root, frozenset(walls) or None) if modes[0] == "--refresh" else record(root)


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
