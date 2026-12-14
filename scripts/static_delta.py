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
from collections.abc import Iterable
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
RUFF_FORMAT_LINE = re.compile(r"^Would reformat: (?P<path>.+)$")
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


def ruff_signatures(cwd: Path) -> set[str]:
    """`path|CODE` per finding, from JSON when the tool provides it."""
    _, out = run(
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
        code = str(item.get("code") or "")
        if path and code:
            found.add(f"{os.path.relpath(path, cwd)}|{code}")
    if payload:
        return found
    # Fallback for a ruff without JSON output.
    _, plain = run(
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
            found.add(f"{match['path']}|{match['code']}")
    return found


def format_signatures(cwd: Path) -> set[str]:
    _, out = run(
        ["uv", "run", "--no-sync", "--project", str(ROOT), "ruff", "format", "--check", "."], cwd
    )
    return {
        match["path"].strip()
        for line in out.splitlines()
        if (match := RUFF_FORMAT_LINE.match(line.strip()))
    }


def pyrefly_signatures(cwd: Path) -> set[str]:
    _, out = run(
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
            found.add(f"{location['path'].strip()}|{pending}")
            pending = None
    return found


def size_signatures(cwd: Path) -> set[str]:
    script = cwd / "scripts" / "check_sizes.py"
    if not script.exists():
        # A base ref that predates the size gate has no size failures to attribute. Running
        # ROOT's script here instead made both sides of the comparison the same tree, so a size
        # red could never be reported as introduced: a silent pass, not an attribution.
        return set()
    _, out = run(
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
    return {match["path"] for line in out.splitlines() if (match := SIZE_LINE.match(line.strip()))}


CHECKS = {
    "ruff": ruff_signatures,
    "format": format_signatures,
    "pyrefly": pyrefly_signatures,
    "sizes": size_signatures,
}


def render(name: str, introduced: set[str], preexisting: set[str], fixed: set[str]) -> list[str]:
    lines = [
        f"{name}: {len(introduced)} introduced, {len(preexisting)} pre-existing, {len(fixed)} fixed"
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
    current = {name: check(ROOT) for name, check in checks.items()}
    if args.base is None:
        total = sum(len(v) for v in current.values())
        for name, items in current.items():
            print(f"{name}: {len(items)} failing")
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
        base = {name: check(worktree) for name, check in checks.items()}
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
    for name in checks:
        introduced = current[name] - base[name]
        fixed = base[name] - current[name]
        preexisting = current[name] & base[name]
        introduced_total += len(introduced)
        print("\n".join(render(name, introduced, preexisting, fixed)))
    if introduced_total:
        print(f"\nstatic_delta: FAIL — this tree introduces {introduced_total} static failure(s)")
        return 1
    print("\nstatic_delta: PASS — every remaining failure predates this base")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
