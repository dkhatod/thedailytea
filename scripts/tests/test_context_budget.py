"""The context budget: what an agent pays before its first command, and per task.

The scout measured a stale tree (385 tracked docs); this file pins the *behaviour* of the budget
tool on fixture trees — a budget is data, an over-budget layer is a fact (bytes), and a tree that
cannot be measured is exit 2, never a green. The scoreboard is generated, never hand-typed; the
second user is `make verify-docs`/`make where` (wired later) and a lane deciding whether a page is
worth opening.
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
from scripts import context_budget as budget  # noqa: E402


def git(root: Path, *args: str) -> str:
    done = proc.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=root,
    )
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


def base_files(**overrides: str) -> dict[str, str]:
    files: dict[str, str] = {
        "AGENTS.md": "# Root router\n\nShort.\n",
        "docs/README.md": "# Task map\n\nShort.\n",
        "backend/AGENTS.md": "# Backend\n\nShort.\n",
        "frontend/AGENTS.md": "# Frontend\n\nShort.\n",
        "docs/guide.md": "# Guide\n\nSmall page.\n",
    }
    files.update(overrides)
    return files


def test_budgets_are_data_with_the_scout_values() -> None:
    by_id = {row["id"]: row for row in budget.LAYER_BUDGETS}
    assert set(by_id) == {"L0", "L1", "L2", "L3", "L4", "L5"}
    assert by_id["L0"]["target"] == "AGENTS.md"
    assert by_id["L0"]["budget_bytes"] == 4096
    assert by_id["L1"]["budget_bytes"] == 6144
    assert by_id["L2"]["budget_bytes"] == 1536
    assert by_id["L3"]["budget_bytes"] == 8192
    assert by_id["L4"]["read"] is False
    assert by_id["L5"]["read"] is False
    assert budget.ALWAYS_READ_BUDGET == 8192
    assert budget.TASK_BUDGET == 32 * 1024
    assert budget.APPROXIMATION_NOTE == "bytes / 4 (approximation, not a tokenizer)"


def test_clean_fixture_is_within_budget_and_green(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, base_files())
    assert budget.main(["--root", str(root), "--check"]) == 0
    out = capsys.readouterr().out.lower()
    assert "within budget" in out or "ok" in out
    doc = budget.measure(root)
    assert doc["always_read"]["files"] == [
        "AGENTS.md",
        "docs/README.md",
        "backend/AGENTS.md",
        "frontend/AGENTS.md",
    ]
    pages = {page["path"]: page for page in doc["always_read"]["pages"]}
    assert pages["AGENTS.md"]["bytes"] == (root / "AGENTS.md").stat().st_size
    assert doc["always_read"]["bytes"] == sum(p["bytes"] for p in doc["always_read"]["pages"])
    assert doc["always_read"]["tokens_approx"] == doc["always_read"]["bytes"] // 4
    assert doc["violations"] == []


def test_router_over_budget_is_red_and_named(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, base_files(**{"AGENTS.md": "x" * 4097}))
    code = budget.main(["--root", str(root), "--check"])
    out = capsys.readouterr().out
    assert code == 1
    assert "L0" in out and "AGENTS.md" in out
    assert any("L0" in line for line in budget.violations(budget.measure(root)))


def test_task_map_over_budget_is_red(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files(**{"docs/README.md": "x" * 6145}))
    assert budget.main(["--root", str(root), "--check"]) == 1
    assert any("L1" in line for line in budget.violations(budget.measure(root)))


def test_context_file_over_budget_is_red(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files(**{"backend/CONTEXT.md": "x" * 1537}))
    assert budget.main(["--root", str(root), "--check"]) == 1
    assert any("L2" in line for line in budget.violations(budget.measure(root)))


def test_one_owner_page_over_cut_without_tldr_is_red(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/guide.md": "# Guide\n\nSmall page.\n",
                "docs/big.md": "# Big\n\n" + "word " * 2000,
            }
        ),
    )
    assert budget.main(["--root", str(root), "--check"]) == 1
    lines = [line for line in budget.violations(budget.measure(root)) if "L3" in line]
    assert lines, "an over-cut page without a TL;DR is red"
    assert "1 of 2 L3 page(s)" in lines[0], (
        f"the L3 violation must print its denominator (offenders / L3 pages): {lines[0]!r}"
    )


def test_one_owner_page_over_cut_with_tldr_passes_no_byte_cap(tmp_path: Path) -> None:
    page = "**TL;DR:** one signpost line.\n\n# Big\n\n" + "word " * 4000
    root = repo(tmp_path, base_files(**{"docs/big.md": page}))
    assert budget.main(["--root", str(root), "--check"]) == 0
    assert budget.violations(budget.measure(root)) == []


def test_always_read_stack_over_budget_is_red(tmp_path: Path) -> None:
    files = base_files(
        **{
            "AGENTS.md": "x" * 4000,
            "docs/README.md": "x" * 5000,
            "backend/AGENTS.md": "x" * 500,
            "frontend/AGENTS.md": "x" * 500,
        }
    )
    root = repo(tmp_path, files)
    assert budget.main(["--root", str(root), "--check"]) == 1
    assert any("always-read" in line for line in budget.violations(budget.measure(root)))


def test_task_read_set_over_budget_is_red(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files(**{"docs/plugins.md": "x" * 33000}))
    assert budget.main(["--root", str(root), "--check"]) == 1
    assert any("T2" in line for line in budget.violations(budget.measure(root)))
    doc = budget.measure(root)
    task = next(row for row in doc["tasks"] if row["id"] == "T2")
    assert task["minimal_bytes"] >= 33000
    assert task["budget_bytes"] == 32 * 1024
    assert task["over"] is True


def over_stack_files(**overrides: str) -> dict[str, str]:
    """A fixture whose only over-budget fact is the always-read stack (10,000 B)."""
    files = base_files(
        **{
            "AGENTS.md": "x" * 4000,
            "docs/README.md": "x" * 5000,
            "backend/AGENTS.md": "x" * 500,
            "frontend/AGENTS.md": "x" * 500,
        }
    )
    files.update(overrides)
    return files


def test_check_is_green_at_the_recorded_floor(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, over_stack_files())
    baseline = tmp_path / "baseline.json"
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["schema"] == 1
    assert saved["pinned"] == 1
    entry = saved["violations"]["always_read"]
    assert entry["number"] == 10000
    for field in ("identity", "measure", "reason", "owner", "reversal"):
        assert entry[field], f"a recorded floor row carries {field}"
    capsys.readouterr()
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out.lower()
    assert "floor" in out and "accepted" in out
    assert budget.main(["--root", str(root)]) == 0
    assert "floor" in capsys.readouterr().out.lower()


def test_check_reds_on_a_new_violation_not_in_the_floor(
    tmp_path: Path, capsys: Any
) -> None:
    root = repo(tmp_path, over_stack_files())
    baseline = tmp_path / "baseline.json"
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    write(root, "docs/big.md", "# Big\n\n" + "word " * 2000)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "new big page")
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out.lower()
    assert "new" in out and "l3" in out


def test_check_reds_when_a_pinned_number_grows(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, over_stack_files())
    baseline = tmp_path / "baseline.json"
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    write(root, "docs/README.md", "x" * 5001)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "grow the stack")
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out.lower()
    assert "grew" in out and "10000" in out and "10001" in out


def test_l3_count_growth_is_red(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, base_files(**{"docs/big.md": "# Big\n\n" + "word " * 2000}))
    baseline = tmp_path / "baseline.json"
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["violations"]["L3"]["number"] == 1
    write(root, "docs/bigger.md", "# Bigger\n\n" + "word " * 2000)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "second page without TL;DR")
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out.lower()
    assert "grew" in out and "l3" in out


def test_trimmed_doc_is_green_and_write_baseline_lowers(
    tmp_path: Path, capsys: Any
) -> None:
    root = repo(tmp_path, over_stack_files())
    baseline = tmp_path / "baseline.json"
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    before = json.loads(baseline.read_text(encoding="utf-8"))["violations"]["always_read"]
    write(root, "docs/README.md", "x" * 4000)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "trim the task map")
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0
    capsys.readouterr()
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    lowered = json.loads(baseline.read_text(encoding="utf-8"))["violations"]["always_read"]
    assert lowered["number"] == 9000
    for field in ("reason", "owner", "reversal", "identity"):
        assert lowered[field] == before[field], "lowering keeps the recorded metadata"
    write(root, "docs/README.md", "x" * 1000)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "trim the task map under the budget")
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0
    capsys.readouterr()
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["pinned"] == 0 and saved["violations"] == {}


def test_write_baseline_refuses_to_add_or_grow_a_row(
    tmp_path: Path, capsys: Any
) -> None:
    root = repo(tmp_path, over_stack_files())
    baseline = tmp_path / "baseline.json"
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 0
    )
    before = baseline.read_bytes()
    write(root, "docs/big.md", "# Big\n\n" + "word " * 2000)
    git(root, "add", "-A")
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 1
    )
    assert baseline.read_bytes() == before
    assert "refuse" in capsys.readouterr().out.lower()
    (root / "docs/big.md").unlink()
    write(root, "docs/README.md", "x" * 5001)
    git(root, "add", "-A")
    assert (
        budget.main(["--root", str(root), "--write-baseline", "--baseline", str(baseline)])
        == 1
    )
    assert baseline.read_bytes() == before
    assert "refuse" in capsys.readouterr().out.lower()


def test_unreadable_baseline_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files())
    baseline = tmp_path / "baseline.json"
    baseline.write_text("not json", encoding="utf-8")
    assert budget.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 2


def test_not_a_git_repo_is_not_measured_exit_2(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    write(plain, "AGENTS.md", "# Root\n")
    assert budget.main(["--root", str(plain), "--check"]) == 2
    assert budget.main(["--root", str(plain), "--json"]) == 2


def test_no_tracked_docs_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "commit", "-q", "--allow-empty", "-m", "empty")
    assert budget.main(["--root", str(root), "--check"]) == 2


def test_missing_router_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = repo(tmp_path, {"docs/README.md": "# Task map\n"})
    assert budget.main(["--root", str(root), "--check"]) == 2


def test_scoreboard_has_the_five_rows_and_counts(tmp_path: Path) -> None:
    verified = "---\ngoverns: docs/guide.md\nverified: 2026-12-17\n---\n\n# Guide\n\nSmall.\n"
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/guide.md": verified,
                "docs/adr/0001-x.md": "# ADR\n",
                "docs/orphan.md": "# Orphan\n",
                "evidence/worklogs/x.md": "# log\n",
            }
        ),
    )
    doc = budget.measure(root)
    board = doc["scoreboard"]
    md_files = [
        "AGENTS.md",
        "backend/AGENTS.md",
        "docs/README.md",
        "docs/adr/0001-x.md",
        "docs/guide.md",
        "docs/orphan.md",
        "evidence/worklogs/x.md",
        "frontend/AGENTS.md",
    ]
    assert board["tracked_doc_files"] == len(md_files)
    assert board["tracked_doc_bytes"] == sum((root / rel).stat().st_size for rel in md_files)
    assert board["verified_pages"] == 1
    assert board["unverified_pages"] == len(md_files) - 1
    assert board["duplicate_rules"]["rules"] == 8
    assert board["orphans"]["documents"] == len(md_files)
    assert board["orphans"]["orphan_docs"] >= 3
    assert board["read_cut"]["offenders"] == 0
    assert board["red_gates"] == {}
    assert set(board["task_minimal_bytes"]) == {"T1", "T2", "T3"}
    assert doc["layers"]["L4"]["files"] == 2
    assert doc["token_note"] == budget.APPROXIMATION_NOTE


def test_write_and_check_evidence(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, base_files())
    evidence = tmp_path / "context-budget.json"
    assert budget.main(["--root", str(root), "--write", "--out", str(evidence)]) == 0
    saved = json.loads(evidence.read_text(encoding="utf-8"))
    assert saved["schema"] == 1
    assert saved["always_read"]["bytes"] > 0
    assert budget.main(["--root", str(root), "--check-evidence", "--out", str(evidence)]) == 0
    write(root, "docs/guide.md", "# Guide\n\nGrown.\n")
    code = budget.main(["--root", str(root), "--check-evidence", "--out", str(evidence)])
    assert code == 1
    assert "stale" in capsys.readouterr().out.lower()


def test_check_evidence_without_file_is_not_measured(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files())
    missing = tmp_path / "absent.json"
    assert budget.main(["--root", str(root), "--check-evidence", "--out", str(missing)]) == 2


def test_json_output_is_the_measured_document(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, base_files())
    assert budget.main(["--root", str(root), "--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["schema"] == 1
    assert parsed["layers"]["L0"]["budget_bytes"] == 4096


@pytest.mark.parametrize("field", ["budget_bytes", "measured_bytes", "over"])
def test_layer_rows_carry_budget_measured_and_verdict(tmp_path: Path, field: str) -> None:
    root = repo(tmp_path, base_files())
    doc = budget.measure(root)
    assert field in doc["layers"]["L0"]
    assert field in doc["layers"]["L1"]
    assert field in doc["layers"]["L3"]
