"""Every call to git.

One query set defines "work in progress" -- unstaged, staged, untracked -- so
`check`, `check --task` and the seam warning cannot disagree about what changed.
"""

from __future__ import annotations

import subprocess

import env


def uncommitted_cmds() -> list[list[str]]:
    """The three git queries that see work in progress: unstaged, staged, untracked."""
    return [
        ["git", "diff", "--name-only", "HEAD"],
        ["git", "diff", "--name-only", "--cached"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ]


def git_paths(cmds: list[list[str]]) -> list[str]:
    paths: set[str] = set()
    for c in cmds:
        try:
            out = subprocess.check_output(c, text=True, cwd=env.ROOT)
        except subprocess.CalledProcessError:
            continue
        paths.update(p for p in out.split() if p)
    return sorted(paths)


def changed_paths() -> list[str]:
    """Union of unstaged, staged, untracked, and (if a base exists) committed-not-merged."""
    if not (env.ROOT / ".git").exists():
        return []
    cmds = uncommitted_cmds()
    has_remote = subprocess.run(
        ["git", "remote"], capture_output=True, text=True, cwd=env.ROOT
    ).stdout.strip()
    if has_remote:
        for base in ("origin/main", "origin/master"):
            r = subprocess.run(
                ["git", "rev-parse", "--verify", base],
                capture_output=True,
                cwd=env.ROOT,
            )
            if r.returncode == 0:
                cmds.append(["git", "diff", "--name-only", f"{base}...HEAD"])
                break
    return git_paths(cmds)


def head_sha() -> str:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=env.ROOT)
        return sha.strip()
    except subprocess.CalledProcessError:
        return ""


def tracked_files() -> list[str] | None:
    """Every file git tracks, or None when this is not a git checkout."""
    r = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=env.ROOT)
    if r.returncode != 0:
        return None
    return sorted(r.stdout.split())


def diff_paths(base: str | None) -> list[str]:
    """Changed paths since `base`, plus unstaged/staged/untracked."""
    since = [["git", "diff", "--name-only", f"{base}..HEAD"]] if base else []
    return git_paths(since + uncommitted_cmds())


def identity() -> tuple[str, str]:
    """Return (user.name, user.email) as configured, or ('', '')."""

    def cfg(key: str) -> str:
        try:
            return subprocess.check_output(
                ["git", "config", "--get", key], text=True, cwd=env.ROOT
            ).strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return ""

    return cfg("user.name"), cfg("user.email")
