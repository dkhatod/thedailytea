"""Every call to git.

One query set defines "what changed" for the seam check:

* with an explicit `--base`: the committed diff from the merge-base of that
  base and HEAD to HEAD, plus staged, unstaged, and untracked work;
* without a base: staged, unstaged, and untracked work only.

Uncommitted work is the union of `git diff HEAD` (working tree),
`git diff --cached` (index -- so a staged change later undone in the
working tree still counts), and untracked files. All queries use
`--name-only -z --no-renames`: output is NUL-delimited (paths with spaces
survive) and a rename appears as a deletion plus an addition, so both
sides of a rename count as changed paths.

Failures raise `ValueError`; nothing is silently swallowed. An explicit
base that does not resolve to a commit, or shares no merge-base with
HEAD, is likewise an error.
"""

from __future__ import annotations

import subprocess

import env


def _name_only_paths(args: list[str]) -> set[str]:
    try:
        out = subprocess.check_output(args, text=True, cwd=env.ROOT)
    except (OSError, subprocess.CalledProcessError) as err:
        raise ValueError(f"git command failed: {' '.join(args)} ({err})") from err
    return {p for p in out.split("\0") if p}


def uncommitted_paths() -> list[str]:
    """Staged, unstaged, and untracked paths. Raises ValueError if git fails."""
    paths: set[str] = set()
    for args in (
        ["git", "diff", "--name-only", "-z", "--no-renames", "HEAD"],
        ["git", "diff", "--name-only", "-z", "--no-renames", "--cached"],
        ["git", "ls-files", "-z", "--others", "--exclude-standard"],
    ):
        paths.update(_name_only_paths(args))
    return sorted(paths)


def paths_since(base: str) -> list[str]:
    """Paths changed since `base`, plus uncommitted work. Strict about the base.

    Raises ValueError when `base` is empty, starts with a dash, does not
    resolve to a commit, or has no merge-base with HEAD.
    """
    if not base or not base.strip() or base.strip().startswith("-"):
        raise ValueError(f"invalid --base {base!r}: base must name a commit")
    base = base.strip()
    try:
        resolved = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"],
            capture_output=True,
            text=True,
            cwd=env.ROOT,
        )
    except OSError as err:
        raise ValueError(f"invalid --base {base!r}: cannot run git ({err})") from err
    if resolved.returncode != 0:
        raise ValueError(f"invalid --base {base!r}: does not resolve to a commit")
    committed = _name_only_paths(
        ["git", "diff", "--name-only", "-z", "--no-renames", f"{base}...HEAD"]
    )
    return sorted(committed | set(uncommitted_paths()))


def tracked_files() -> list[str] | None:
    """Every file git tracks, or None when this is not a git checkout."""
    r = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, cwd=env.ROOT)
    if r.returncode != 0:
        return None
    return sorted(p for p in r.stdout.split("\0") if p)
