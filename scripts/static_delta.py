"""Static-gate delta: is this red yours?

The repo-wide static gate is honestly red for reasons that predate a lane
(the `known-reds` note in the agent recon index). A lane asking "did my change
break this?" must not have to hand-build a clean worktree to find out. This
script runs the same four static checks at a base ref and in the working tree,
compares the *failure signatures* as sets, and fails only on failures that the
working tree introduces.

    uv run python scripts/static_delta.py                    # current state only
    uv run python scripts/static_delta.py --base origin/main  # attributed
    make verify-static-delta BASE=origin/main

Signature shape per check (stable across the tools' cosmetic output):

    ruff    ``path|CODE``            (concise output; colour disabled)
    format  ``path``                 (ruff format --check)
    pyrefly ``path|code``            (the bracketed error code)
    sizes   ``path``                 (one line per over-budget file)

Exit codes: 0 when nothing was introduced (pre-existing reds are reported, not
fatal), 1 when the working tree introduced at least one failure, 2 on a usage
or environment error (bad ref, git failure) — never a silent pass.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_TOOL_DIR = ROOT / "harness" / "bin"
if str(_TOOL_DIR) not in sys.path:
    # The ANSI/OSC-8 stripper has one owner in the visibility library, and this script imports it
    # rather than keeping a second pattern (a copy here and one in `vitest_list` already drifted).
    # Appended, never inserted at 0: `harness/bin/harness.py` would shadow the `harness` package for
    # anything importing `harness.core` in this process (13 Dec).
    sys.path.append(str(_TOOL_DIR))

from tdt_test_visibility.text import ANSI  # noqa: E402 - after the path line above

PYREFLY_EXCLUDES = (
    "--project-excludes",
    "harness-local/**",
    "--project-excludes",
    "frontend/scripts/**",
)
RUFF_LINE = re.compile(r"^(?P<path>[^\s:][^:]*):\d+:\d+: (?P<code>[A-Z]+[0-9]+)")
RUFF_FORMAT_OLD = re.compile(r"^Would reformat: (?P<path>.+)$")  # ruff <= 0.15
RUFF_FORMAT_NEW = re.compile(r"^\s+--> (?P<path>[^:]+):\d+:\d+$")  # ruff >= 0.16
PYREFLY_ERROR = re.compile(r"^(?:ERROR|WARNING) .*\[(?P<code>[a-z-]+)\]$")
PYREFLY_LOCATION = re.compile(r"^\s+--> (?P<path>[^:]+):\d+:\d+$")
SIZE_LINE = re.compile(r"^size: (?P<path>\S+): \d+ lines, budget \d+$")
MAX_LISTED = 25


def run(args: Iterable[str], cwd: Path) -> tuple[int, str]:
    env = {**os.environ, "NO_COLOR": "1"}
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell
        list(args), cwd=cwd, capture_output=True, text=True, env=env, check=False
    )
    return done.returncode, ANSI.sub("", done.stdout + done.stderr)


def tree_key(path: str, cwd: Path) -> str:
    """A tool-reported path as a key that is the same tree-relative string in every checkout.

    Tools spell the tree they checked their own way: ruff reports an absolute path *resolved through
    symlinks* (`/private/var/…` for a `/var/…` cwd, which is what `tempfile.mkdtemp` hands the base
    checkout), while `cwd` keeps the spelling it was given. `relpath` between two spellings of one
    directory invents `../../..` noise that matches nothing on the other side, so one untouched
    file came back as both introduced and fixed for every lane. Canonicalize both sides; `join`
    first so a project-relative path (the shape the reach lane expected) lands on the same key.
    """
    return os.path.relpath(os.path.realpath(os.path.join(cwd, path)), os.path.realpath(cwd))


def ruff_signatures(cwd: Path) -> tuple[set[str], int | None]:
    """`path|CODE` per finding, from JSON when the tool provides it."""
    code, out = run(
        [
            "uv",
            "run",
            "--no-sync",
            "--project",
            str(ROOT),
            "ruff",
            "check",
            ".",
            "--output-format",
            "json",
        ],
        cwd,
    )
    found: set[str] = set()
    payload: list[dict[str, object]] = []
    if "[" in out:
        try:
            payload = json.loads(out[out.index("[") :])
        except ValueError:
            payload = []
    for item in payload:
        path = str(item.get("filename") or "")
        error_code = str(item.get("code") or "")
        if path and error_code:
            found.add(f"{tree_key(path, cwd)}|{error_code}")
    if payload:
        return found, code
    # Fallback for a ruff without JSON output.
    code, plain = run(
        [
            "uv",
            "run",
            "--no-sync",
            "--project",
            str(ROOT),
            "ruff",
            "check",
            ".",
            "--output-format",
            "concise",
        ],
        cwd,
    )
    for line in plain.splitlines():
        match = RUFF_LINE.match(line.strip())
        if match:
            found.add(f"{tree_key(match['path'], cwd)}|{match['code']}")
    return found, code


def format_signatures(cwd: Path) -> tuple[set[str], int | None]:
    """Every file ruff would reformat, in both output shapes ruff has used.

    Ruff <= 0.15 printed `Would reformat: <path>`. 0.16 prints a diff whose header is
    `unformatted: File would be reformatted` and whose first body line is `--> <path>:row:col`. The
    old pattern matched nothing on 0.16, so this check returned an empty set and reported
    `0 failing` while `ruff format --check` exited 1 on six files (14 Dec). A parser that quietly
    stops matching is a check that passes without measuring, so both shapes are read and the tool's
    own exit code is reported beside the count.
    """
    code, out = run(
        ["uv", "run", "--no-sync", "--project", str(ROOT), "ruff", "format", "--check", "."], cwd
    )
    found: set[str] = set()
    for line in out.splitlines():
        match = RUFF_FORMAT_OLD.match(line.strip()) or RUFF_FORMAT_NEW.match(line)
        if match:
            found.add(tree_key(match["path"].strip(), cwd))
    return found, code


def pyrefly_signatures(cwd: Path) -> tuple[set[str], int | None]:
    code, out = run(
        [
            "uv",
            "run",
            "--no-sync",
            "--project",
            str(ROOT),
            "pyrefly",
            "check",
            ".",
            *PYREFLY_EXCLUDES,
        ],
        cwd,
    )
    found: set[str] = set()
    pending: str | None = None
    for line in out.splitlines():
        stripped = line.strip()
        error = PYREFLY_ERROR.match(stripped)
        if error:
            pending = error["code"]
            continue
        location = PYREFLY_LOCATION.match(line)
        if location and pending:
            found.add(f"{tree_key(location['path'].strip(), cwd)}|{pending}")
            pending = None
    return found, code


def size_signatures(cwd: Path) -> tuple[set[str], int | None]:
    script = cwd / "scripts" / "check_sizes.py"
    if not script.exists():
        # A base ref that predates the size gate has no size failures to attribute. Running
        # ROOT's script here instead made both sides of the comparison the same tree, so a size
        # red could never be reported as introduced: a silent pass, not an attribution. `None`
        # says "not run" rather than the `0` a clean run gives, so the summary cannot confuse them.
        return set(), None
    code, out = run(
        [
            "uv",
            "run",
            "--no-sync",
            "--project",
            str(ROOT),
            "python",
            str(script),
        ],
        cwd,
    )
    found = {
        tree_key(match["path"], cwd)
        for line in out.splitlines()
        if (match := SIZE_LINE.match(line.strip()))
    }
    return found, code


#: The tool's name (not the check's: a reader must know which program answered), then the function.
CHECKS: dict[str, tuple[str, Callable[[Path], tuple[set[str], int | None]]]] = {
    "ruff": ("ruff check", ruff_signatures),
    "format": ("ruff format", format_signatures),
    "pyrefly": ("pyrefly", pyrefly_signatures),
    "sizes": ("check_sizes", size_signatures),
}


def exit_note(tool: str, code: int | None, *, base: bool = False) -> str:
    """The tool's own verdict beside the count: a bare `0` can hide a silent parser."""
    return f"{'base ' if base else ''}{tool} " + ("not run" if code is None else f"exit {code}")


def render(
    name: str, introduced: set[str], preexisting: set[str], fixed: set[str], note: str
) -> list[str]:
    lines = [
        f"{name}: {len(introduced)} introduced, {len(preexisting)} pre-existing,"
        f" {len(fixed)} fixed ({note})"
    ]
    for label, items in (("INTRODUCED", introduced), ("fixed", fixed)):
        if not items:
            continue
        lines.append(f"  {label}:")
        lines.extend(f"    {item}" for item in sorted(items)[:MAX_LISTED])
        if len(items) > MAX_LISTED:
            lines.append(f"    … {len(items) - MAX_LISTED} more")
    return lines


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", help="git ref to attribute failures against")
    parser.add_argument(
        "--only", action="append", choices=sorted(CHECKS), help="limit to one check (repeatable)"
    )
    args = parser.parse_args(argv)

    checks = {n: c for n, c in CHECKS.items() if not args.only or n in args.only}
    current = {name: check(ROOT) for name, (_tool, check) in checks.items()}
    if args.base is None:
        total = sum(len(items) for items, _code in current.values())
        for name, (items, code) in current.items():
            print(f"{name}: {len(items)} failing ({exit_note(checks[name][0], code)})")
            for item in sorted(items)[:MAX_LISTED]:
                print(f"    {item}")
        print(
            f"\nstatic_delta: {total} failure(s) in the working tree (no --base, so no attribution)"
        )
        return 0

    worktree = Path(tempfile.mkdtemp(prefix="static-delta-base-"))
    try:
        add = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "worktree", "add", "--detach", str(worktree), args.base],  # noqa: S607 - git is on PATH
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if add.returncode != 0:
            print(
                f"static_delta: cannot check out {args.base}: {add.stderr.strip()}", file=sys.stderr
            )
            return 2
        base = {name: check(worktree) for name, (_tool, check) in checks.items()}
    finally:
        subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "worktree", "remove", "--force", str(worktree)],  # noqa: S607 - git is on PATH
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        shutil.rmtree(worktree, ignore_errors=True)

    introduced_total = 0
    print(f"static_delta vs {args.base}\n")
    for name, (tool, _check) in checks.items():
        cur_items, cur_code = current[name]
        base_items, base_code = base[name]
        introduced = cur_items - base_items
        fixed = base_items - cur_items
        preexisting = cur_items & base_items
        introduced_total += len(introduced)
        note = f"{exit_note(tool, cur_code)}, {exit_note(tool, base_code, base=True)}"
        print("\n".join(render(name, introduced, preexisting, fixed, note)))
    if introduced_total:
        print(f"\nstatic_delta: FAIL — this tree introduces {introduced_total} static failure(s)")
        return 1
    print("\nstatic_delta: PASS — every remaining failure predates this base")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
