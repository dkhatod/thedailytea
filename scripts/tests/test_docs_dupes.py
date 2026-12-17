"""Rule-owner first: a restated root rule is a second home, and the baseline only falls.

The scout measured 10.9 non-ADR docs/rule at the stale tree; the 5-gram shingle gate alone (2.2 %)
would have been green while every non-negotiable lived in a dozen copies. So the deny-list runs
first and the shingle queue second, and `--check` refuses a new restatement against a baseline
that may only shrink.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from scripts import docs_dupes as dupes  # noqa: E402

OWNER = (
    "# Root\n\n"
    "- Every repository query takes `user_id`. Foreign resource -> 404, not 403.\n"
    "- `editions` and `item_versions` are append-only. Never update either.\n"
    "- Plugins import only the SDK. No internal services or DB.\n"
    "- Never log secrets or item content.\n"
    "- Reasons are `{kind, code, params}`, never prose.\n"
)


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


def base_files(**overrides: str) -> dict[str, str]:
    files: dict[str, str] = {
        "AGENTS.md": OWNER,
        "docs/one.md": "# One\n\nA clean page with no rule text.\n",
    }
    files.update(overrides)
    return files


def test_rule_table_is_the_eight_owner_rules() -> None:
    ids = [rule["id"] for rule in dupes.RULES]
    assert ids == [
        "user_id",
        "404_not_403",
        "append_only",
        "never_update",
        "plugins_sdk",
        "reasons_shape",
        "never_log_secrets",
        "verify_fast",
    ]
    assert all(rule["owner"] == "AGENTS.md" for rule in dupes.RULES)


def test_report_counts_each_rule_its_owner_and_restating_docs(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        base_files(**{"docs/two.md": "# Two\n\nEvery query takes user_id. Use verify-fast.\n"}),
    )
    report = dupes.rule_report(root)
    assert report["rules"] == 8
    assert report["in_scope_docs"] == 2
    by_id = {row["rule"]: row for row in report["rows"]}
    assert by_id["user_id"]["owner"] == "AGENTS.md"
    assert by_id["user_id"]["docs"] == ["docs/two.md"]
    assert by_id["user_id"]["count"] == 1
    assert by_id["verify_fast"]["docs"] == ["docs/two.md"]
    hit = by_id["user_id"]["hits"][0]
    assert hit["path"] == "docs/two.md"
    assert hit["line"] == 3
    assert "user_id" in hit["example"]
    assert report["avg"] == round(report["restatements"] / 8, 1)


def test_owner_file_is_not_its_own_restatement(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files())
    report = dupes.rule_report(root)
    for row in report["rows"]:
        assert "AGENTS.md" not in row["docs"], row


def test_adr_archive_and_evidence_records_are_excluded(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/adr/0001-rule.md": "# ADR\n\nuser_id 404 append-only verify-fast\n",
                "docs/archive/old.md": "# Old\n\nuser_id append-only\n",
                "evidence/worklogs/x.md": "# Log\n\nverify-fast user_id\n",
            }
        ),
    )
    report = dupes.rule_report(root)
    assert report["restatements"] == 0
    assert report["in_scope_docs"] == 1


def test_multiple_patterns_for_one_rule_and_case_insensitive(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/sdk.md": "# SDK\n\nPlugins import only the plugin SDK here.\n",
                "docs/reasons.md": "# Reasons\n\nReasons are {kind, code, params} always.\n",
                "docs/log.md": "# Log\n\nNever Log Secrets in a handler.\n",
            }
        ),
    )
    report = dupes.rule_report(root)
    by_id = {row["rule"]: row for row in report["rows"]}
    assert by_id["plugins_sdk"]["docs"] == ["docs/sdk.md"]
    assert by_id["reasons_shape"]["docs"] == ["docs/reasons.md"]
    assert by_id["never_log_secrets"]["docs"] == ["docs/log.md"]


def test_shingles_find_a_shared_paragraph_and_rank_the_pair(tmp_path: Path) -> None:
    paragraph = (
        "the page negotiates with its material and every choice names its knob in a structured "
        "reason for the colophon so a reader can see the measured fit and the desk that ran it"
    )
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/a.md": f"# A\n\n{paragraph}\n",
                "docs/b.md": f"# B\n\n{paragraph}\n",
                "docs/c.md": "# C\n\nAn unrelated sentence about migrations and indexes.\n",
            }
        ),
    )
    shingles = dupes.shingle_report(root)
    assert shingles["documents"] == 5
    assert shingles["shared_grams"] > 0
    assert 0 < shingles["shared_ratio"] <= 1
    top = shingles["top_pairs"][0]
    assert {top["a"], top["b"]} == {"docs/a.md", "docs/b.md"}
    assert top["shared"] == shingles["shared_grams"]
    assert 80.0 < top["pct_of_smaller"] <= 100.0


def test_shingles_exclude_archive_and_evidence(tmp_path: Path) -> None:
    text = "# X\n\n" + " ".join(f"word{i}" for i in range(40)) + "\n"
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/a.md": text,
                "evidence/worklogs/copy.md": text,
                "docs/archive/copy.md": text,
            }
        ),
    )
    shingles = dupes.shingle_report(root)
    assert shingles["documents"] == 3
    assert shingles["shared_grams"] == 0
    assert shingles["shared_ratio"] == 0.0


def test_write_baseline_then_check_is_green(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        base_files(**{"docs/two.md": "# Two\n\nEvery query takes user_id.\n"}),
    )
    baseline = tmp_path / "baseline.json"
    assert dupes.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["schema"] == 1
    assert saved["rules"]["user_id"]["owner"] == "AGENTS.md"
    assert saved["rules"]["user_id"]["docs"] == ["docs/two.md"]
    assert dupes.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0


def test_check_reds_when_a_new_restatement_appears(tmp_path: Path, capsys: Any) -> None:
    root = repo(
        tmp_path,
        base_files(**{"docs/two.md": "# Two\n\nEvery query takes user_id.\n"}),
    )
    baseline = tmp_path / "baseline.json"
    assert dupes.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    write(root, "docs/three.md", "# Three\n\nForeign resource -> 404, not 403.\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "new restatement")
    assert dupes.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 1
    out = capsys.readouterr().out
    assert "docs/three.md" in out and "404_not_403" in out
    assert dupes.main(["--root", str(root)]) == 0


def test_write_baseline_refuses_a_raise(tmp_path: Path, capsys: Any) -> None:
    root = repo(
        tmp_path,
        base_files(**{"docs/two.md": "# Two\n\nEvery query takes user_id.\n"}),
    )
    baseline = tmp_path / "baseline.json"
    assert dupes.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    before = baseline.read_bytes()
    write(root, "docs/three.md", "# Three\n\nUse verify-fast.\n")
    git(root, "add", "-A")
    assert dupes.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 1
    assert baseline.read_bytes() == before
    out = capsys.readouterr().out.lower()
    assert "refuse" in out and "docs/three.md" in out


def test_improved_doc_is_reported_and_baseline_may_shrink(tmp_path: Path, capsys: Any) -> None:
    root = repo(
        tmp_path,
        base_files(
            **{
                "docs/two.md": "# Two\n\nEvery query takes user_id.\n",
                "docs/three.md": "# Three\n\nUse verify-fast.\n",
            }
        ),
    )
    baseline = tmp_path / "baseline.json"
    assert dupes.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    write(root, "docs/two.md", "# Two\n\nCleaned up; links to the owner instead.\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "clean")
    assert dupes.main(["--root", str(root), "--check", "--baseline", str(baseline)]) == 0
    assert "docs/two.md" in capsys.readouterr().out
    assert dupes.main(["--root", str(root), "--write-baseline", "--out", str(baseline)]) == 0
    saved = json.loads(baseline.read_text(encoding="utf-8"))
    assert saved["rules"]["user_id"]["docs"] == []


def test_missing_baseline_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = repo(tmp_path, base_files())
    missing = tmp_path / "absent.json"
    assert dupes.main(["--root", str(root), "--check", "--baseline", str(missing)]) == 2


def test_not_a_git_repo_is_not_measured_exit_2(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    write(plain, "AGENTS.md", OWNER)
    assert dupes.main(["--root", str(plain), "--check"]) == 2


def test_missing_owner_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = repo(tmp_path, {"docs/one.md": "# One\n\nuser_id\n"})
    assert dupes.main(["--root", str(root), "--json"]) == 2


def test_json_output_carries_rules_and_shingles(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path, base_files())
    assert dupes.main(["--root", str(root), "--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["schema"] == 1
    assert "rules" in parsed and "shingles" in parsed
    assert len(parsed["rules"]["rows"]) == 8
