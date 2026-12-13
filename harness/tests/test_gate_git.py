"""Git path discovery for the seam gate, against synthetic repositories.

Every way a path can enter or leave a seam is exercised: staged, unstaged,
untracked, committed since --base, deleted (staged and committed), and
renamed in both directions. A rename out of a seam must still count: the
old seam path is part of the change. Paths with spaces survive because all
git output is parsed NUL-delimited.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SEAM = "backend/app/plugins/foo.py"


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return r.stdout.strip()


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def _make_repo(tmp_path: Path) -> tuple[Path, str]:
    (tmp_path / "harness").mkdir()
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(REPO / "harness" / "harness.toml", tmp_path / "harness")
    config = tmp_path / "harness" / "harness.toml"
    text = re.sub(r"\[seam_checks\].*?(?=\n\[|\Z)", "", config.read_text(), flags=re.S)
    config.write_text(text.rstrip() + '\n\n[seam_checks]\n"backend/app/plugins/" = ["true"]\n')
    seam = tmp_path / SEAM
    seam.parent.mkdir(parents=True)
    seam.write_text("# plugin seam\n")
    plain = tmp_path / "notes" / "plain.txt"
    plain.parent.mkdir()
    plain.write_text("plain\n")
    (tmp_path / "README.md").write_text("fixture\n")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path, _git(tmp_path, "rev-parse", "HEAD")


def _hits(repo: Path, *args: str) -> list[str]:
    r = _run(repo, "check", *args)
    assert r.returncode == 0, r.stderr
    return [ln.strip()[2:] for ln in r.stderr.splitlines() if ln.strip().startswith("- ")]


def test_unstaged_seam_edit_is_detected(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    (repo / SEAM).write_text("# edited, not staged\n")
    assert SEAM in " ".join(_hits(repo))


def test_staged_seam_edit_is_detected(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    (repo / SEAM).write_text("# edited and staged\n")
    _git(repo, "add", SEAM)
    assert SEAM in " ".join(_hits(repo))


def test_staged_seam_change_undone_in_worktree_is_detected(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    (repo / SEAM).write_text("# staged seam change\n")
    _git(repo, "add", SEAM)
    # Undo the change in the working tree only; the index still holds it.
    (repo / SEAM).write_text(_git(repo, "show", f"HEAD:{SEAM}") + "\n")
    assert SEAM in " ".join(_hits(repo))


def test_untracked_seam_file_is_detected(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    (repo / "backend" / "app" / "plugins" / "new plugin.py").write_text("# new\n")
    hits = " ".join(_hits(repo))
    assert "backend/app/plugins/new plugin.py" in hits


def test_committed_seam_edit_since_base_is_detected_on_clean_tree(tmp_path: Path) -> None:
    repo, base = _make_repo(tmp_path)
    (repo / SEAM).write_text("# committed seam change\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seam")
    assert SEAM in " ".join(_hits(repo, "--base", base))
    r = _run(repo, "check", "--fail-on-seam", "--base", base)
    assert r.returncode == 0, r.stderr
    assert "seam gate passed" in r.stdout
    # The same commit is invisible when the base is HEAD itself.
    head = _git(repo, "rev-parse", "HEAD")
    assert _hits(repo, "--base", head) == []


def test_unstaged_seam_deletion_is_detected(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    (repo / SEAM).unlink()
    assert SEAM in " ".join(_hits(repo))


def test_committed_seam_deletion_since_base_is_detected(tmp_path: Path) -> None:
    repo, base = _make_repo(tmp_path)
    _git(repo, "rm", "-q", SEAM)
    _git(repo, "commit", "-q", "-m", "delete seam file")
    assert SEAM in " ".join(_hits(repo, "--base", base))


def test_rename_out_of_seam_counts_the_old_seam_path(tmp_path: Path) -> None:
    repo, base = _make_repo(tmp_path)
    _git(repo, "mv", SEAM, "notes/moved.py")
    _git(repo, "commit", "-q", "-m", "rename out of seam")
    # The new name is not a seam path and is not reported; the old seam
    # path is reported, which is exactly the rename-out touch.
    hits = " ".join(_hits(repo, "--base", base))
    assert SEAM in hits
    assert "notes/moved.py" not in hits


def test_rename_into_seam_is_detected(tmp_path: Path) -> None:
    repo, base = _make_repo(tmp_path)
    _git(repo, "mv", "notes/plain.txt", "backend/app/plugins/plain.txt")
    _git(repo, "commit", "-q", "-m", "rename into seam")
    assert "backend/app/plugins/plain.txt" in " ".join(_hits(repo, "--base", base))


def test_base_is_the_merge_base_not_a_tree_diff(tmp_path: Path) -> None:
    """--base origin/main after main advances must not report main's own changes."""
    repo, base = _make_repo(tmp_path)
    _git(repo, "checkout", "-q", "-b", "feature")
    (repo / SEAM).write_text("# feature seam change\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "feature seam")
    _git(repo, "checkout", "-q", "main")
    other = repo / "backend" / "app" / "composition" / "other.py"
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_text("# main-only composition change\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "main advances")
    main_tip = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "feature")
    hits = " ".join(_hits(repo, "--base", main_tip))
    assert SEAM in hits
    assert "backend/app/composition/other.py" not in hits
    assert base  # the branch point, for readers tracing the setup above
