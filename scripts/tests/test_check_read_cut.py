"""The read cut, widened from `docs/harness/` to the whole documentation corpus, as a ratchet.

No page is asked to be short (owner ruling 14 Dec): over 8 KB a page opens with a TL;DR in its
first 20 lines. The baseline records today's offenders as data; `--check` reds on a new offender,
on one that grew (not improved), and on a stale row whose page was fixed until the baseline shrinks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from scripts import check_read_cut as cut  # noqa: E402

BIG = "# Big\n\n" + ("word " * 2000)


def git(root: Path, *args: str) -> str:
    done = proc.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout.strip()


def write(root: Path, rel: str, text: str) -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def repo(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    for rel, text in files.items():
        write(root, rel, text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "tree")
    return root


def test_scope_includes_docs_and_agents_pages_not_records() -> None:
    assert cut.in_scope("docs/guide.md")
    assert cut.in_scope("docs/adr/0001-x.md")
    assert cut.in_scope("docs/harness/HEAD.md")
    assert cut.in_scope("AGENTS.md")
    assert cut.in_scope("backend/AGENTS.md")
    assert cut.in_scope("README.md")
    assert cut.in_scope("CONTRIBUTING.md")
    assert cut.in_scope("SECURITY.md")
    assert not cut.in_scope("evidence/worklogs/lane.md")
    assert not cut.in_scope("backend/README.md")
    assert not cut.in_scope("harness/README.md")
    assert not cut.in_scope("STATE.md")


def test_tldr_must_open_a_line_within_the_first_20_lines() -> None:
    head = ["# Page", "", "intro line"] + ["filler"] * 11
    early = "\n".join([*head, "**TL;DR:** the signpost.", "body"]) + "\n"
    assert cut.has_tldr(early)
    plain = "\n".join([*head, "TL;DR: the signpost."]) + "\n"
    assert cut.has_tldr(plain)
    late = "\n".join([*head, *(["filler"] * 6), "**TL;DR:** too late."]) + "\n"
    assert not cut.has_tldr(late)
    prose = "\n".join(["# Page", "", "A page that needs more opens with a `**TL;DR:**`."]) + "\n"
    assert not cut.has_tldr(prose)


def test_scan_finds_big_pages_without_tldr_and_counts_them(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        {
            "docs/big.md": BIG,
            "docs/small.md": "# Small\n\nFine.\n",
            "docs/signposted.md": "**TL;DR:** signpost.\n\n" + BIG,
            "docs/records-big.md": "# Big record\n\n",
            "evidence/worklog.md": BIG,
            "backend/README.md": BIG,
        },
    )
    result = cut.scan(root)
    offenders = [row["path"] for row in result["offenders"]]
    assert offenders == ["docs/big.md"]
    assert result["scope_pages"] == 4
    assert result["over_cut"] == 2
    assert result["with_tldr"] == 1
    assert result["top"][0] == {
        "path": "docs/big.md",
        "bytes": (root / "docs/big.md").stat().st_size,
    }


def test_write_baseline_then_check_is_green(tmp_path: Path) -> None:
    root = repo(tmp_path, {"docs/big.md": BIG, "docs/small.md": "# Small\n"})
    baseline = tmp_path / "baseline.json"
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["schema"] == 1
    assert saved["read_cut_bytes"] == 8192
    assert saved["pinned"] == 1
    assert saved["pages"] == {"docs/big.md": (root / "docs/big.md").stat().st_size}
    assert cut.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0


def test_check_reds_on_a_new_offender(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, {"docs/big.md": BIG})
    baseline = tmp_path / "baseline.json"
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    write(root, "docs/new-big.md", BIG)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "new big page")
    assert cut.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out
    assert "docs/new-big.md" in out and "new" in out.lower()
    assert cut.main(["--root", str(root), "--json"]) == 0


def test_check_reds_when_a_baseline_entry_is_not_improved(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, {"docs/big.md": BIG})
    baseline = tmp_path / "baseline.json"
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    write(root, "docs/big.md", BIG + "\nmore words to grow it\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "grow")
    assert cut.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out.lower()
    assert "not improved" in out and "docs/big.md" in out


def test_check_reds_on_a_stale_row_until_the_baseline_shrinks(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, {"docs/big.md": BIG})
    baseline = tmp_path / "baseline.json"
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    write(root, "docs/big.md", "**TL;DR:** signpost.\n\n" + BIG)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "signpost")
    assert cut.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out.lower()
    assert "stale" in out or "no longer an offender" in out
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["pinned"] == 0
    assert saved["pages"] == {}
    assert cut.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0


def test_write_baseline_refuses_to_add_or_grow_a_row(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, {"docs/big.md": BIG})
    baseline = tmp_path / "baseline.json"
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    before = baseline.read_bytes()
    write(root, "docs/new-big.md", BIG)
    git(root, "add", "-A")
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 1
    assert baseline.read_bytes() == before
    assert "refuse" in capsys.readouterr().out.lower()
    (root / "docs/new-big.md").unlink()
    write(root, "docs/big.md", BIG + "\nbigger still\n")
    assert cut.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 1
    assert baseline.read_bytes() == before


def test_check_with_no_baseline_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = repo(tmp_path, {"docs/big.md": BIG})
    missing = tmp_path / "absent.json"
    assert cut.main(["--root", str(root), "--check", "--baseline", str(missing)]) == 2


def test_non_git_tree_is_not_measured_exit_2(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    write(plain, "docs/big.md", BIG)
    assert cut.main(["--root", str(plain), "--json"]) == 2


def test_no_tracked_markdown_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "commit", "-q", "--allow-empty", "-m", "empty")
    assert cut.main(["--root", str(root), "--json"]) == 2


def test_default_report_prints_count_and_top_ten(tmp_path: Path, capsys: Any) -> None:
    files = {f"docs/big-{i:02d}.md": BIG + f"\npage {i}\n" for i in range(12)}
    root = repo(tmp_path, files)
    assert cut.main(["--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "12" in out
    assert out.count("docs/big-") == 10
    assert "top 10" in out.lower() or "top ten" in out.lower()


@pytest.mark.parametrize("size,offender", [(8192, False), (8193, True)])
def test_the_cut_is_exactly_8192_bytes(tmp_path: Path, size: int, offender: bool) -> None:
    body = "# P\n\n" + ("a" * (size - 5))
    assert len(body.encode()) == size
    root = repo(tmp_path, {"docs/exact.md": body})
    result = cut.scan(root)
    assert [row["path"] for row in result["offenders"]] == (["docs/exact.md"] if offender else [])
