"""Finish a lane at its final tracked tip: derived pins, checks, receipt.

The finish order is the contract, because the reverse order left lanes red at review:
tree-derived pins must be written after the last tracked edit, and a final green must still hold
after any refresh.

    make lane-finish LANE=<lane> BASE=<sha>            # refresh derived pins, then check
    make lane-finish LANE=<lane> BASE=<sha> ARGS=--check-only
    make lane-finish LANE=<lane> BASE=<sha> ARGS=--dry-run

Default mode requires a clean tracked tip, runs `scripts/land_precheck.py::tree_pins` (the existing
rederive steps for tree-derived pins), then runs `make verify-static-changed BASE=<base>` (static,
changed comments/sizes and doc sweeps). If a derived file changed it exits 1 naming the files:
commit them last and rerun; it never commits, pushes, or declares an uncommitted derived change
green. `--check-only` writes nothing and does not re-read tree-derived pins (rederive has no
read-only mode) and says so in its receipt. `--dry-run` prints the plan and writes or checks
nothing.

Exit: 0 green at the tracked tip · 1 red (dirty tree, failed check, derived files awaiting the last
commit) · 2 usage or NOT MEASURED (bad lane name, unresolved base).
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402
from harness.core.ran import Ran  # noqa: E402
from scripts import evidence  # noqa: E402

Runner = Callable[..., Ran]
PY = sys.executable


def _run(run: Runner, argv: Sequence[object], root: Path, timeout: float = 600) -> Ran:
    return run(tuple(str(one) for one in argv), cwd=root, timeout=timeout)


def _git(root: Path, run: Runner, *args: str) -> Ran:
    return _run(run, ("git", *args), root, 60)


def _last(ran: Ran, limit: int = 160) -> str:
    text = "\n".join(str(part) for part in (ran.stdout, ran.stderr) if part)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return (lines[-1] if lines else f"exit {ran.code} (no output)")[:limit]


def _say(name: str, code: int, detail: str, seconds: float) -> None:
    state = "exit 0" if code == 0 else f"exit {code}"
    print(f"lane-finish: {name:<21} · {state} · {detail} ({seconds:.1f} s)", flush=True)


def preflight(lane: str, root: Path, run: Runner) -> tuple[int, str]:
    status = _git(root, run, "status", "--porcelain", "--untracked-files=no")
    if status.code != 0:
        print(f"lane-finish: git · exit 2 · NOT MEASURED: {_last(status)}")
        return 2, "git status failed"
    dirty = [line for line in status.stdout.splitlines() if line.strip()]
    if dirty:
        shown = ", ".join(line[3:].strip() for line in dirty[:5])
        print(
            f"lane-finish: tree · exit 1 · dirty tracked tree ({shown}): commit every tracked "
            "edit first — derived files must follow the last tracked edit"
        )
        return 1, "tracked tree is dirty"
    print(f"lane-finish: tree · exit 0 · clean tracked tip for lane {lane}")
    return 0, ""


def resolve_base(root: Path, explicit: str | None, run: Runner) -> tuple[str, str]:
    argv: list[object] = [PY, "scripts/static_changed.py", "--print-base"]
    if explicit:
        argv.extend(["--base", explicit])
    ran = _run(run, argv, root, 60)
    if ran.code != 0:
        return "", _last(ran) or "base could not be resolved"
    ref = str(ran.stdout).strip()
    if not ref:
        return "", "static_changed.py --print-base printed no ref"
    known = _git(root, run, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if known.code != 0:
        return "", f"BASE {ref!r} is not a commit in this repo"
    return ref, ref


def derived_pins(root: Path = ROOT) -> tuple[int, str]:
    import land_precheck  # pyrefly: ignore[missing-import] - a sibling script

    return land_precheck.tree_pins(root)


def _command_step(
    name: str,
    argv: Sequence[object],
    root: Path,
    run: Runner,
    timeout: float = 600,
) -> int:
    started = time.monotonic()
    ran = _run(run, argv, root, timeout)
    _say(name, ran.code, _last(ran), time.monotonic() - started)
    return int(ran.code)


def _pending_tracked(root: Path, run: Runner) -> tuple[int, list[str]]:
    status = _git(root, run, "status", "--porcelain", "--untracked-files=no")
    if status.code != 0:
        return 2, [_last(status)]
    return 0, [line[3:].strip() for line in status.stdout.splitlines() if line.strip()]


def _plan(lane: str, base: str) -> None:
    print("lane-finish: dry-run — nothing written and nothing checked")
    print(
        "lane-finish: plan · derived-pins — land_precheck.tree_pins(root): existing rederive "
        "checks, writes only stale tree-derived pins"
    )
    print(f"lane-finish: plan · verify-static-changed — make verify-static-changed BASE={base}")
    print(
        "lane-finish: plan · derived-files — exit 1 if derived files changed uncommitted; commit "
        "them last and rerun"
    )
    print(f"lane-finish: plan · rerun — make lane-finish LANE={lane} BASE={base}")


def _exit_code(outcomes: Sequence[int]) -> int:
    if any(code == 2 for code in outcomes):
        return 2
    if any(code != 0 for code in outcomes):
        return 1
    return 0


def main(
    argv: Sequence[str] | None = None,
    *,
    root: Path = ROOT,
    run: Runner = proc.run,
) -> int:
    parser = argparse.ArgumentParser(
        prog="lane-finish",
        description=(__doc__ or "").splitlines()[0],
    )
    parser.add_argument("--lane", required=True)
    parser.add_argument("--base")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check-only", action="store_true")
    modes.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    lane = args.lane.strip()
    if not evidence.LANE_NAME.fullmatch(lane):
        print(
            f"lane-finish: usage — {args.lane!r}: a lane name is a filename "
            "(lowercase letters, digits, dot, dash, underscore, not starting with a dot)"
        )
        return 2
    if args.dry_run:
        base, why = resolve_base(root, args.base, run)
        if not base:
            print(f"lane-finish: exit 2 — NOT MEASURED: {why}")
            return 2
        _plan(lane, base)
        return 0
    code, reason = preflight(lane, root, run)
    if code:
        if code == 2:
            print(f"lane-finish: exit 2 — NOT MEASURED: {reason}")
        else:
            print(f"lane-finish: red — {reason}")
        return code
    base, why = resolve_base(root, args.base, run)
    if not base:
        print(f"lane-finish: exit 2 — NOT MEASURED: {why}")
        return 2
    tip = _git(root, run, "rev-parse", "--short", "HEAD").stdout.strip() or "unknown"
    mode = "check-only" if args.check_only else "finish"
    print(f"lane-finish: lane {lane} · base {base} · tree {tip} · mode {mode}")
    outcomes: list[int] = []
    if args.check_only:
        print(
            "lane-finish: derived-pins · skipped · check-only writes nothing and rederive has no "
            "read-only mode"
        )
    else:
        started = time.monotonic()
        pins_code, pins_detail = derived_pins(root)
        _say("derived-pins", pins_code, pins_detail, time.monotonic() - started)
        outcomes.append(pins_code)
    outcomes.append(
        _command_step(
            "verify-static-changed",
            ("make", "--no-print-directory", "verify-static-changed", f"BASE={base}"),
            root,
            run,
            600,
        )
    )
    pending: list[str] = []
    status_code, status_body = _pending_tracked(root, run)
    if status_code != 0:
        _say("derived-files", status_code, status_body[0], 0.0)
        outcomes.append(status_code)
    else:
        pending = status_body
        if args.check_only:
            if pending:
                _say("derived-files", 1, f"unexpected tracked changes: {', '.join(pending)}", 0.0)
                outcomes.append(1)
            else:
                _say("derived-files", 0, "clean tracked tip (no writes)", 0.0)
        elif pending:
            _say(
                "derived-files",
                1,
                f"uncommitted derived file(s): {', '.join(pending)} — commit them LAST, then rerun",
                0.0,
            )
            outcomes.append(1)
        else:
            _say("derived-files", 0, "clean tracked tip", 0.0)
    verdict = _exit_code(outcomes)
    rerun = f"make lane-finish LANE={lane} BASE={base}"
    if verdict == 0:
        if args.check_only:
            print(
                f"lane-finish: green (check-only) — verify-static-changed green "
                f"against {base} at tracked tip {tip}; derived-pin refresh was not run"
            )
        else:
            print(
                f"lane-finish: green — derived pins and "
                f"verify-static-changed (static/comments/sizes/docs) green against {base} at "
                f"tracked tip {tip}"
            )
    elif verdict == 2:
        print("lane-finish: exit 2 — NOT MEASURED: a step could not measure; see receipt above")
    else:
        if pending:
            print(
                "lane-finish: red — derived files changed and are uncommitted: "
                f"{', '.join(pending)}; commit them LAST, then rerun: {rerun}"
            )
        else:
            print(
                f"lane-finish: red — see the exit-code line(s) above; fix them and rerun: {rerun}"
            )
    print(f"lane-finish: rerun — {rerun}")
    return verdict


if __name__ == "__main__":
    raise SystemExit(main())
