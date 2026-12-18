"""`harness scrub` URL-path exemption: a host is required, a local socket path is not.

`unix://` and `file://` name a local filesystem path; matching a scheme prefix alone
exempted a home path behind them. `https://host/path` stays exempt, and a home path in a
tracked worklog is still a finding (no worklog exemption).
"""

import subprocess
from pathlib import Path

from harness.tests.scrub_support import run  # pyrefly: ignore[missing-import]

# `+` pieces keep these fixture strings from tripping scrub's own patterns.
URL_HOME_PATH = "https://example.com" + "/Users/" + "realname" + "/notes"
UNIX_SOCKET_HOME = "DOCKER_HOST=unix:///Users/" + "realname" + "/.orbstack/run/docker.sock"
FILE_URL_HOME = "file:///Users/" + "realname" + "/Documents/"
WORKLOG_HOME = "Checkout: /Users/" + "realname" + "/Documents/"


def _scan(git_repo: Path, rel: str, text: str) -> tuple[int, str]:
    path = git_repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(text + "\n")
        subprocess.run(["git", "add", rel], cwd=git_repo, check=True, capture_output=True)
        r = run(git_repo, "scrub")
        return r.code, r.stdout
    finally:
        subprocess.run(
            ["git", "rm", "-q", "-f", rel], cwd=git_repo, check=False, capture_output=True
        )
        path.unlink(missing_ok=True)


def test_a_url_path_home_path_stays_exempt(git_repo: Path) -> None:
    code, out = _scan(git_repo, "docs/url.md", f"Link: {URL_HOME_PATH}")
    assert code == 0, out


def test_a_unix_socket_home_path_fails(git_repo: Path) -> None:
    code, out = _scan(git_repo, "docs/socket.md", UNIX_SOCKET_HOME)
    assert code == 1, out
    assert "home path" in out, out


def test_a_file_url_home_path_fails(git_repo: Path) -> None:
    code, out = _scan(git_repo, "docs/file-url.md", FILE_URL_HOME)
    assert code == 1, out
    assert "home path" in out, out


def test_a_home_path_in_a_worklog_fails(git_repo: Path) -> None:
    """A worklog is prose, not an exemption: the defect class's guard."""
    code, out = _scan(git_repo, "evidence/worklogs/lanes/fixture.md", WORKLOG_HOME)
    assert code == 1, out
    assert "home path" in out, out
