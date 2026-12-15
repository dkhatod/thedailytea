"""`make lane-cost`: one row per lane branch, and the printed absence where an adapter is missing.

The product is the row, not the recorder: a checkout with branches and nothing else must be able
to answer what a lane cost, and every cell it cannot fill must print `nm` -- never a `0`, which
reads as a measurement. So the falsifiers are:

* **The synthetic repo is the portability proof.** Three commits, one path touched by two branch
  commits, one `Revert` subject, one unmerged branch -- built in `tmp_path`, and the numbers are
  checked exactly, cell by cell. A stranger's harness runs the same command.
* **`nm` is not `0`**: all six recorder cells print `nm` and the header names the adapter that
  answered.
* **The boundary**: no file under `harness/cost/` may name the recorder (`context`), because the
  product must not depend on the diary it was born beside.
* **The exit contract**: 0 answered, 2 could not answer. Never 1, so nobody reads it as a red.

Every case here fails if the module is reverted: the first two import it, the third names its
files, the fourth runs the CLI.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.cost.git import NM, RECORDER_CELLS, Change, Commit, cells  # noqa: E402

CLI = ROOT / "scripts" / "lane_cost.py"
PKG = ROOT / "harness" / "cost"
AT = "2026-01-01T00:00:00 +0000"


def _git(repo: Path, *args: str, at: str = AT) -> str:
    """One git call with a pinned clock, so `span` is a number and not a stopwatch."""
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}}
    done = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        env={**env, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at},
    )
    return done.stdout.strip()


def _fixture(root: Path) -> Path:
    """Three commits: `main` (c1), then `lane/x` with an edit (c2) and its revert (c3)."""
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q", "-b", "main")
    (root / "a.txt").write_text("one\n")
    (root / "b.txt").write_text("b\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "c1: two files")
    _git(root, "checkout", "-q", "-b", "lane/x", at="2026-01-01T00:10:00 +0000")
    (root / "a.txt").write_text("one\ntwo\n")
    _git(root, "commit", "-qam", "edit a", at="2026-01-01T00:10:00 +0000")
    (root / "a.txt").write_text("one\n")
    _git(root, "commit", "-qam", 'Revert "edit a"', at="2026-01-01T01:10:00 +0000")
    return root


def _cli(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI), "--repo", str(repo), *args],
        capture_output=True,
        text=True,
        cwd=repo,
    )


def _table_rows(page: str) -> tuple[list[str], list[str]]:
    """The header and the one lane row, without depending on the meta and footer lines."""
    lines = page.splitlines()
    start = next(i for i, line in enumerate(lines) if line.split()[:1] == ["lane"])
    return lines[start].split(), lines[start + 1].split()


# --- the synthetic repo: the numbers, exactly ---------------------------------


def test_one_lane_row_is_the_numbers_git_keeps(tmp_path: Path) -> None:
    """The portability proof: a throwaway repo, a known row, no recorder anywhere in sight."""
    repo = _fixture(tmp_path / "throwaway")
    done = _cli(repo, "--base", "main", "--json")
    assert done.returncode == 0, done.stderr
    sheet = json.loads(done.stdout)

    assert sheet["base"] == "main"
    assert sheet["adapters"] == ["git"]
    (row,) = sheet["rows"]
    assert row["lane"] == "lane/x"
    assert row["commits"] == 2  # c2 and c3 are not on main
    assert row["files_per_commit"] == {"median": 1, "max": 1}
    assert row["churn"] == 2  # +1 in c2, -1 in c3
    assert row["rework"] == [{"path": "a.txt", "commits": 2}]
    assert row["reverts"] == 1  # c3's subject starts `Revert`
    assert row["span_minutes"] == 60  # 00:10 -> 01:10
    assert row["landed"] is False


def test_every_cell_this_adapter_cannot_fill_prints_nm_never_zero(tmp_path: Path) -> None:
    """A `0` is measured; `nm` is absent. The header says which adapter answered."""
    repo = _fixture(tmp_path / "throwaway")
    row = json.loads(_cli(repo, "--base", "main", "--json").stdout)["rows"][0]
    for cell in RECORDER_CELLS:
        assert row[cell] == NM, f"{cell} must print nm, not {row[cell]!r}: it was not measured"

    page = _cli(repo, "--base", "main")
    assert page.returncode == 0, page.stderr
    assert "adapters: git" in page.stdout
    header, fields = _table_rows(page.stdout)
    assert [cell for cell in RECORDER_CELLS if cell in header] == list(RECORDER_CELLS)
    assert fields.count(NM) == len(RECORDER_CELLS)


def test_a_merged_branch_is_landed_and_says_so(tmp_path: Path) -> None:
    """`landed` is "every commit is an ancestor of the base", measured, not "the ref exists"."""
    repo = _fixture(tmp_path / "throwaway")
    _git(repo, "checkout", "-q", "main", at="2026-01-01T02:00:00 +0000")
    _git(
        repo,
        "merge",
        "-q",
        "--no-ff",
        "-m",
        "merge lane/x",
        "lane/x",
        at="2026-01-01T02:00:00 +0000",
    )
    done = _cli(repo, "--base", "main", "--json", "--lane", "lane/x")
    assert done.returncode == 0, done.stderr
    (row,) = json.loads(done.stdout)["rows"]
    assert (row["commits"], row["landed"]) == (0, True)


# --- the boundary: the recorder's name does not belong here -------------------


def test_no_product_file_names_the_recorder() -> None:
    """Adapter A is portable because it is only git; adapter B gets its own module, later."""
    for name in ("__init__.py", "git.py", "render.py"):
        module = PKG / name
        assert module.is_file(), f"{module} is the adapter split the design owns"
        assert "context" not in module.read_text(encoding="utf-8").lower(), f"{name} names it"


# --- the re-delete rule, where only the subject rule is cheap to stage --------


def test_a_commit_that_re_deletes_a_re_added_path_is_a_revert() -> None:
    """`Revert` in the subject is the easy half; the other half is deleting a re-added path."""
    at = datetime(2026, 1, 1, tzinfo=UTC)
    commits = (  # newest first, as `git log` hands them over
        Commit("c3", at, "tidy", (Change("gone.txt", 0, 3, removed=True),)),
        Commit(
            "c2", at, "readd", (Change("gone.txt", 3, 0, created=True), Change("kept.txt", 1, 0))
        ),
        Commit("c1", at, "drop", (Change("gone.txt", 0, 3, removed=True),)),
    )
    assert cells(commits).reverts == 1


# --- the exit contract: 0 answered, 2 could not answer, never 1 ----------------


def test_a_clean_row_exits_zero(tmp_path: Path) -> None:
    assert _cli(_fixture(tmp_path / "throwaway"), "--base", "main").returncode == 0


def test_it_never_writes_the_repository_it_reads(tmp_path: Path) -> None:
    """`git log` and `for-each-ref` only: no ref moves, no index write, no file touched."""
    repo = _fixture(tmp_path / "throwaway")
    before = ((repo / ".git" / "HEAD").read_text(), _git(repo, "for-each-ref"))
    assert _cli(repo, "--base", "main").returncode == 0
    after = ((repo / ".git" / "HEAD").read_text(), _git(repo, "for-each-ref"))
    assert after == before
    assert _git(repo, "status", "--porcelain") == ""


def test_an_unknown_lane_exits_two_and_names_it(tmp_path: Path) -> None:
    done = _cli(_fixture(tmp_path / "throwaway"), "--base", "main", "--lane", "lane/nope")
    assert done.returncode == 2, done.stdout
    assert "lane/nope" in done.stderr


def test_a_directory_that_is_not_a_repo_exits_two(tmp_path: Path) -> None:
    empty = tmp_path / "not-a-repo"
    empty.mkdir()
    done = _cli(empty, "--base", "main")
    assert done.returncode == 2, done.stdout
    assert "git" in done.stderr.lower()


def test_an_unreadable_since_exits_two(tmp_path: Path) -> None:
    done = _cli(_fixture(tmp_path / "throwaway"), "--base", "main", "--since", "the day before")
    assert done.returncode == 2, done.stdout
    assert "--since" in done.stderr


def test_an_empty_lane_set_exits_two_and_names_the_window(tmp_path: Path) -> None:
    """No row is not "everything was cheap": an empty table would read exactly like that."""
    repo = _fixture(tmp_path / "throwaway")
    done = _cli(repo, "--base", "main", "--since", "2030-01-01")
    assert done.returncode == 2, done.stdout
    assert "lane/*" in done.stderr and "2030-01-01" in done.stderr
