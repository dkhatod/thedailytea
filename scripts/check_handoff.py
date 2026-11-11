"""Check the manager handoff against the tree.

A handoff is a record. A record speaks only for the inputs it was taken under, and this one lied
within the hour it was written: it quoted a commit that a fix had already replaced. The fix is not
a promise to be careful. The fix is a judge -- this file -- which fails when the page drifts.

It verifies four things and nothing more:

  1. the state block (`head`, `commits_ahead`, `active_tasks`) against git and the task directories;
  2. every path written in backticks that names a file or directory;
  3. every `TASK-DK####` against `harness/tasks/active` and `harness/tasks/done`;
  4. every `ADR-00NN` against `docs/adr`.

Run it after editing the handoff. Exit 1 means the page lies about something the tree can settle.

    uv run python scripts/check_handoff.py
    uv run python scripts/check_handoff.py --fix     # rewrite the state block from the tree
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = ROOT / "harness-local/agent-workflow/handoffs/manager-next-session.md"
TASKS = ROOT / "harness/tasks"

STATE = re.compile(r"<!-- handoff-state\n(?P<body>.*?)\n-->", re.S)
BACKTICK = re.compile(r"`([^`\n]+)`")
# The page writes `TASK-DK0264` in prose and `DK0266` in the queue; both name a task file.
TASK_ID = re.compile(r"(?<![A-Za-z-])(DK\d{4})(?![0-9])")
ADR_ID = re.compile(r"ADR-(\d{4})")
LINE_SUFFIX = re.compile(r":\d+$")
# The frontend's one bundler alias: `#lib/x` is `frontend/src/lib/x`.
ALIASES = {"#lib/": "frontend/src/lib/"}
ROOTS = ("docs/", "backend/", "frontend/", "scripts/", "harness/", "harness-local/", "models/")
SUFFIXES = (".md", ".py", ".mjs", ".ts", ".svelte", ".json", ".toml", ".yaml", ".yml", ".html")


def git(*args: str) -> str:
    done = subprocess.run(  # noqa: S603 - a fixed argument list, no shell
        ["git", *args],  # noqa: S607 - git is on PATH by construction of the repo
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def truth() -> dict[str, str]:
    """What the tree says now. The only authority in this file."""
    return {
        "head": git("rev-parse", "--short=7", "HEAD"),
        "commits_ahead": git("rev-list", "--count", "main..HEAD"),
        "active_tasks": str(len(list((TASKS / "active").glob("*.md")))),
    }


def parse_state(text: str) -> dict[str, str]:
    found = STATE.search(text)
    if not found:
        return {}
    pairs: dict[str, str] = {}
    for line in found.group("body").splitlines():
        key, _, value = line.partition("=")
        if key.strip():
            pairs[key.strip()] = value.strip()
    return pairs


def resolved(token: str) -> Path:
    for alias, target in ALIASES.items():
        if token.startswith(alias):
            return ROOT / (target + token[len(alias) :])
    return ROOT / token


def looks_like_path(token: str) -> bool:
    """A token that names a file or directory: not a flag, an expression or a placeholder."""
    if not token or " " in token or any(ch in token for ch in "<>*{}|$`"):
        return False
    if token.startswith("-") or token.startswith(("http://", "https://")):
        return False
    if token.endswith(":"):
        return False
    if (
        not token.startswith(ROOTS)
        and not token.startswith("#lib/")
        and not any(token.endswith(s) for s in SUFFIXES)
    ):
        return False
    return "/" in token or any(token.endswith(s) for s in SUFFIXES)


def check_paths(text: str) -> tuple[list[str], int]:
    wrong: list[str] = []
    seen: set[str] = set()
    for token in BACKTICK.findall(text):
        token = LINE_SUFFIX.sub("", token.strip())
        if token in seen or not looks_like_path(token):
            continue
        seen.add(token)
        if not resolved(token).exists():
            wrong.append(f"path does not exist: {token}")
    return wrong, len(seen)


def check_tasks(text: str) -> tuple[list[str], int]:
    wrong: list[str] = []
    for task_id in sorted(set(TASK_ID.findall(text))):
        hits = list((TASKS / "active").glob(f"TASK-{task_id}-*.md"))
        hits += list((TASKS / "done").glob(f"TASK-{task_id}-*.md"))
        if not hits:
            wrong.append(f"task does not exist: {task_id}")
    return wrong, len(set(TASK_ID.findall(text)))


def check_adrs(text: str) -> tuple[list[str], int]:
    wrong: list[str] = []
    for adr in sorted(set(ADR_ID.findall(text))):
        if not list((ROOT / "docs/adr").glob(f"{adr}-*.md")):
            wrong.append(f"ADR does not exist: ADR-{adr}")
    return wrong, len(set(ADR_ID.findall(text)))


def check_state(text: str, now: dict[str, str]) -> list[str]:
    stated = parse_state(text)
    if not stated:
        return ["no handoff-state block: the document states no checkable snapshot"]
    wrong: list[str] = []
    for key, actual in now.items():
        claimed = stated.get(key)
        if claimed is None:
            wrong.append(f"state block omits {key}")
        elif claimed != actual:
            wrong.append(f"state block says {key}={claimed}, the tree says {actual}")
    return wrong


def fix(text: str, now: dict[str, str]) -> str:
    block = "<!-- handoff-state\n" + "".join(f"{k}={v}\n" for k, v in now.items()) + "-->"
    if STATE.search(text):
        return STATE.sub(lambda _: block, text)
    return text.rstrip("\n") + "\n\n" + block + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fix", action="store_true", help="rewrite the state block from the tree")
    parser.add_argument("--path", default=str(HANDOFF), help="the handoff to check")
    args = parser.parse_args(argv)

    path = Path(args.path)
    if not path.exists():
        # The handoff is untracked working material. Another checkout (CI, a fresh clone) has none,
        # and that is not a defect -- so this exits 0 rather than demanding a file that is not part
        # of the product.
        print(f"no handoff at {path}: nothing to check")
        return 0
    text = path.read_text()
    now = truth()

    if args.fix:
        path.write_text(fix(text, now))
        print(f"state block written from the tree: {now}")
        return 0

    state, paths, tasks, adrs = (
        check_state(text, now),
        check_paths(text),
        check_tasks(text),
        check_adrs(text),
    )
    problems = state + paths[0] + tasks[0] + adrs[0]
    if problems:
        print(f"{path.relative_to(ROOT)}: {len(problems)} finding(s)")
        for problem in problems:
            print(f"  - {problem}")
        print("\n`--fix` repairs the state block; paths, tasks and ADRs you repair yourself.")
        return 1

    summary = f"{now['head']}, {now['commits_ahead']} ahead, {now['active_tasks']} active tasks"
    counted = f"{paths[1]} paths, {tasks[1]} tasks, {adrs[1]} ADRs"
    print(f"{path.relative_to(ROOT)}: true to the tree ({summary}; checked {counted})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
