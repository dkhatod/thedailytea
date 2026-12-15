"""Tests for `harness scrub` — the default pre-public-branch gate.

The harness resolves ROOT from its own file path, so each fixture repo runs
a copy of the harness inside it (same idiom as test_gate.py). The repo itself
lives in scrub_support; the reserved-domain rule is test_scrub_reserved.
"""

import subprocess
from pathlib import Path

from harness.tests.scrub_support import run

# `+` concatenation: implicit joins get re-merged by ruff format, re-creating
# the self-flag. No piece may match scrub's own patterns.
DIRTY_FILE = (
    "Old checkout was at /Users/"
    + "realname"
    + "/Documents/cs/proj.\n"
    + "Contact: dhruv@"
    + "example-real"
    + ".org\n"
)

# `+` pieces keep these fixture strings from tripping scrub's own patterns.
SUBSTACK_POST_LINK = "https://substack.com" + "/home" + "/post/p-12345"
REAL_HOME_PATH = "/Users/" + "realname" + "/Documents/"
REAL_LINUX_HOME_PATH = "/home/" + "realname" + "/Documents/"
REAL_LINUX_POSTMAN_PATH = "/home/" + "postman" + "/Documents/"
BARE_POST_ROUTE = "/home" + "/post/p-12345"


def test_clean_repo_passes(git_repo: Path) -> None:
    r = run(git_repo, "scrub")
    assert r.returncode == 0, r.stdout + r.stderr


def test_home_path_and_email_fail(git_repo: Path) -> None:
    (git_repo / "notes" / "dirty.md").parent.mkdir(parents=True)
    (git_repo / "notes" / "dirty.md").write_text(DIRTY_FILE)
    subprocess.run(["git", "add", "notes/dirty.md"], cwd=git_repo, check=True, capture_output=True)
    r = run(git_repo, "scrub")
    assert r.returncode == 1
    assert "home path" in r.stdout
    assert "email" in r.stdout


def test_a_binary_artifact_is_not_prose(git_repo: Path) -> None:
    """A tracked screenshot can contain bytes that look like an address."""
    if (git_repo / "notes" / "dirty.md").exists():
        subprocess.run(
            ["git", "rm", "-q", "-f", "notes/dirty.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
    shot = git_repo / "docs" / "shot.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00" + DIRTY_FILE.encode() + b"\x00")
    subprocess.run(["git", "add", "docs/shot.png"], cwd=git_repo, check=True, capture_output=True)
    r = run(git_repo, "scrub")
    assert r.returncode == 0, r.stdout + r.stderr


def test_substack_post_link_is_not_a_home_path(git_repo: Path) -> None:
    """A post URL's home/post segment is not a local home directory."""
    note = git_repo / "docs" / "substack.md"
    try:
        note.write_text(f"Link: {SUBSTACK_POST_LINK}\n")
        subprocess.run(
            ["git", "add", "docs/substack.md"],
            cwd=git_repo,
            check=True,
            capture_output=True,
        )
        r = run(git_repo, "scrub")
        assert r.returncode == 0, r.stdout + r.stderr

        note.write_text(f"Checkout: {REAL_HOME_PATH}\n")
        r = run(git_repo, "scrub")
        assert r.returncode == 1
        assert "home path" in r.stdout, r.stdout
    finally:
        subprocess.run(
            ["git", "rm", "-q", "-f", "docs/substack.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
        note.unlink(missing_ok=True)


def test_linux_home_path_fails(git_repo: Path) -> None:
    """A tracked `/home/<name>/` path is still a personal identifier."""
    note = git_repo / "docs" / "linux-home.md"
    try:
        note.write_text(f"Checkout: {REAL_LINUX_HOME_PATH}\n")
        subprocess.run(
            ["git", "add", "docs/linux-home.md"],
            cwd=git_repo,
            check=True,
            capture_output=True,
        )
        r = run(git_repo, "scrub")
        assert r.returncode == 1
        assert "home path" in r.stdout, r.stdout
    finally:
        subprocess.run(
            ["git", "rm", "-q", "-f", "docs/linux-home.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
        note.unlink(missing_ok=True)


def test_postman_home_path_fails(git_repo: Path) -> None:
    """A home/postman path is a username, not the post web route."""
    note = git_repo / "docs" / "postman-home.md"
    try:
        note.write_text(f"Checkout: {REAL_LINUX_POSTMAN_PATH}\n")
        subprocess.run(
            ["git", "add", "docs/postman-home.md"],
            cwd=git_repo,
            check=True,
            capture_output=True,
        )
        r = run(git_repo, "scrub")
        assert r.returncode == 1
        assert "home path" in r.stdout, r.stdout
    finally:
        subprocess.run(
            ["git", "rm", "-q", "-f", "docs/postman-home.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
        note.unlink(missing_ok=True)


def test_home_path_under_harness_tasks_fails(git_repo: Path) -> None:
    """No task-record exemption: a home path under harness/tasks/ still fails."""
    note = git_repo / "harness" / "tasks" / "active" / "task-home.md"
    try:
        note.parent.mkdir(parents=True)
        note.write_text(f"Checkout: {REAL_HOME_PATH}\n")
        subprocess.run(
            ["git", "add", "harness/tasks/active/task-home.md"],
            cwd=git_repo,
            check=True,
            capture_output=True,
        )
        r = run(git_repo, "scrub")
        assert r.returncode == 1
        assert "home path" in r.stdout, r.stdout
    finally:
        subprocess.run(
            ["git", "rm", "-q", "-f", "harness/tasks/active/task-home.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
        note.unlink(missing_ok=True)


def test_bare_post_route_passes(git_repo: Path) -> None:
    """A bare home/post route needs no URL context to be a route."""
    note = git_repo / "docs" / "route.md"
    try:
        note.write_text(f"Route: {BARE_POST_ROUTE}\n")
        subprocess.run(
            ["git", "add", "docs/route.md"],
            cwd=git_repo,
            check=True,
            capture_output=True,
        )
        r = run(git_repo, "scrub")
        assert r.returncode == 0, r.stdout + r.stderr
    finally:
        subprocess.run(
            ["git", "rm", "-q", "-f", "docs/route.md"],
            cwd=git_repo,
            check=False,
            capture_output=True,
        )
        note.unlink(missing_ok=True)
