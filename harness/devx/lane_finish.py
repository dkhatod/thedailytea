"""Finish a lane at its final tracked tip: worklog, derived pins, context-map, checks, receipt.

The finish order is the contract, because the reverse order left three lanes red at review:
a worklog is only indexed once tracked, context-map and tree-derived pins must be written after
the last tracked edit, and a final green must still hold after any refresh.

    make lane-finish LANE=<lane> BASE=<sha>            # refresh derived pins/map, then check
    make lane-finish LANE=<lane> BASE=<sha> ARGS=--check-only
    make lane-finish LANE=<lane> BASE=<sha> ARGS=--dry-run

Default mode requires a clean tracked tip, validates the lane worklog's `## LOG` and `## 10`
blocks with the existing worklog rules, runs `scripts/land_precheck.py::tree_pins` (the existing
rederive steps for tree-derived pins), writes `evidence/context-map.json` last, then runs
log-lint, `make verify-static-changed BASE=<base>` (static, changed comments/sizes and
context-map) and a final context-map check. If a derived file changed it exits 1 naming the
files: commit them last and rerun; it never commits, pushes, or declares an uncommitted derived
change green. `--check-only` writes nothing and catches a stale/committed map; it does not
re-read tree-derived pins (rederive has no read-only mode) and says so in its receipt.
`--dry-run` prints the plan and writes or checks nothing.

Exit: 0 green at the tracked tip · 1 red (worklog blocks, dirty tree, failed check, derived files
awaiting the last commit) · 2 usage or NOT MEASURED (bad lane name, unresolved base).
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _path in (str(ROOT), str(ROOT / "scripts"), str(ROOT / "harness" / "devx")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import worklog_lint  # noqa: E402  # pyrefly: ignore[missing-import]
import worklog_log  # noqa: E402  # pyrefly: ignore[missing-import]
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


def worklog_relative(lane: str) -> str:
    return f"evidence/worklogs/lanes/{lane}.md"


def _worklog_defects(text: str) -> list[str]:
    return [
        *(f"LOG: {one}" for one in worklog_log.log_defects(text)),
        *(f"§10: {one}" for one in worklog_lint.defects(worklog_lint.parse(text))),
    ]


def preflight(lane: str, root: Path, run: Runner) -> tuple[int, str]:
    rel = worklog_relative(lane)
    path = root / rel
    if not path.is_file():
        print(f"lane-finish: worklog · exit 1 · no work log {rel}")
        print(
            f"lane-finish: next — make lane-start LANE={lane} writes ## LOG; add "
            "`## 10. Tools I did not use, and why` (docs/harness/WORKLOG.md), commit it, then rerun"
        )
        return 1, f"work log {rel} is missing"
    problems = _worklog_defects(path.read_text(encoding="utf-8"))
    if problems:
        for problem in problems:
            print(f"lane-finish: worklog · exit 1 · {problem}")
        print(
            f"lane-finish: next — make lane-start LANE={lane} repairs ## LOG; add "
            "`## 10. Tools I did not use, and why` (docs/harness/WORKLOG.md), commit it, then rerun"
        )
        return 1, f"work log {rel} fails the LOG/§10 rules"
    tracked = _git(root, run, "ls-files", "--error-unmatch", "--", rel)
    if tracked.code != 0:
        print(
            f"lane-finish: worklog · exit 1 · {rel} is not tracked — git add {rel} and commit it "
            "(context-map indexes tracked files only)"
        )
        return 1, f"work log {rel} is not tracked"
    status = _git(root, run, "status", "--porcelain", "--untracked-files=no")
    if status.code != 0:
        print(f"lane-finish: git · exit 2 · NOT MEASURED: {_last(status)}")
        return 2, "git status failed"
    dirty = [line for line in status.stdout.splitlines() if line.strip()]
    if dirty:
        shown = ", ".join(line[3:].strip() for line in dirty[:5])
        print(
            f"lane-finish: worklog · exit 1 · dirty tracked tree ({shown}): commit every tracked "
            "edit first — context-map indexes tracked files and derived files must follow the "
            "last tracked edit"
        )
        return 1, "tracked tree is dirty"
    print(f"lane-finish: worklog · exit 0 · ## LOG and ## 10 valid in {rel} (tracked, clean tip)")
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
        f"lane-finish: plan · worklog — validate ## LOG and ## 10 in "
        f"{worklog_relative(lane)} (tracked, clean tip)"
    )
    print(
        "lane-finish: plan · derived-pins — land_precheck.tree_pins(root): existing rederive "
        "checks, writes only stale tree-derived pins"
    )
    print(
        "lane-finish: plan · context-map-write — uv run python scripts/context_map.py --write "
        "(the last write)"
    )
    print("lane-finish: plan · log-lint — uv run python harness/devx/worklog_lint.py")
    print(f"lane-finish: plan · verify-static-changed — make verify-static-changed BASE={base}")
    print("lane-finish: plan · context-map-check — uv run python scripts/context_map.py --check")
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
            f"lane-finish: usage — {args.lane!r}: a lane name is a filename under "
            "evidence/worklogs/lanes/ — lowercase letters, digits, dot, dash, underscore, "
            "not starting with a dot"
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
        if pins_code == 0:
            outcomes.append(
                _command_step(
                    "context-map-write",
                    (PY, "scripts/context_map.py", "--write"),
                    root,
                    run,
                    120,
                )
            )
        else:
            print("lane-finish: context-map-write · skipped · derived pins red — map not refreshed")
    outcomes.append(
        _command_step(
            "log-lint",
            (PY, "harness/devx/worklog_lint.py", "--repo", str(root)),
            root,
            run,
            180,
        )
    )
    outcomes.append(
        _command_step(
            "verify-static-changed",
            ("make", "--no-print-directory", "verify-static-changed", f"BASE={base}"),
            root,
            run,
            600,
        )
    )
    outcomes.append(
        _command_step(
            "context-map-check",
            (PY, "scripts/context_map.py", "--check"),
            root,
            run,
            120,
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
                f"lane-finish: green (check-only) — worklog blocks, log-lint, "
                f"verify-static-changed and context-map green against {base} at tracked tip {tip}; "
                "derived-pin refresh was not run"
            )
        else:
            print(
                f"lane-finish: green — worklog blocks, derived pins, context-map, log-lint and "
                f"verify-static-changed (static/comments/sizes/map) green against {base} at "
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
