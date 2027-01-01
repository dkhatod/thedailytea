"""Nightly workflow and selftest blockers: runner history, ripgrep, life fixture, budget pages."""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest

from harness.core import selftest
from harness.core.selftest import Outcome, audit, load_manifest

ROOT = Path(__file__).resolve().parents[2]
NIGHTLY = ROOT / ".github" / "workflows" / "nightly.yml"


def _job(name: str) -> str:
    text = NIGHTLY.read_text(encoding="utf-8")
    match = re.search(rf"^  {name}:\n.*?^(?=  [\w-]+:\n|\Z)", text, re.M | re.S)
    assert match, name
    return match.group(0)


def _step(section: str, name: str) -> str:
    match = re.search(
        rf"^      - name: {re.escape(name)}\n.*?^(?=      - (?:name|uses):|\Z)",
        section,
        re.M | re.S,
    )
    assert match, name
    return match.group(0)


def test_nightly_scripts_tests_has_full_history_and_ripgrep_before_the_run() -> None:
    section = _job("scripts-tests")
    checkout = section[: section.index("setup-uv")]
    assert "fetch-depth: 0" in checkout
    install = _step(section, "Install ripgrep")
    assert "ripgrep" in install
    assert section.index("- name: Install ripgrep") < section.index(
        "- name: Run scripts/tests under the frozen red list"
    )


def test_nightly_guards_runs_parameter_proofs_in_its_own_budget_step() -> None:
    section = _job("guards")
    registry = _step(section, "Instrument registry (make selftest)")
    assert 'make selftest ARGS="--skip-own-budget"' in registry
    proofs = _step(section, "Parameter proofs (own 90 s budget)")
    assert 'make selftest ARGS="--only parameter-proofs"' in proofs
    assert section.index("- name: Instrument registry (make selftest)") < section.index(
        "- name: Parameter proofs (own 90 s budget)"
    )


def test_parameter_proofs_is_an_own_budget_manifest_row() -> None:
    manifest = load_manifest(ROOT / "harness" / "selftest.toml")
    row = next(r for r in manifest.rows if r.name == "parameter-proofs")
    assert getattr(row, "own_budget", False) is True
    groups = selftest.pages(manifest, only=None)
    assert len(groups) == 2
    normal = [r.name for r in groups[0]]
    own = [r.name for r in groups[1]]
    assert "concepts" in normal and "parameter-proofs" not in normal
    assert own == ["parameter-proofs"]


def test_life_valid_fixture_answers_and_refuses_from_its_own_lake() -> None:
    manifest = load_manifest(ROOT / "harness" / "selftest.toml")
    row = next(r for r in manifest.rows if r.name == "life")
    assert row.valid.setup and "events.jsonl" in row.valid.setup
    report = audit(manifest, root=ROOT, allow_dirty=True, only="life")
    graded = report.rows[0]
    assert graded.answer is True, graded.answer_detail
    assert graded.refuse is True, graded.refuse_detail


def test_own_budget_page_starts_with_a_fresh_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest = load_manifest(ROOT / "harness" / "selftest.toml")
    monkeypatch.setattr(selftest, "BUDGET_S", 0.35)
    calls: list[str] = []

    def fake_run_row(row, root, remaining):
        calls.append(row.name)
        if len(calls) == 1:
            time.sleep(0.3)
        return Outcome(row=row, answer=True, refuse=True)

    monkeypatch.setattr(selftest, "run_row", fake_run_row)
    report = audit(manifest, root=ROOT, allow_dirty=True)
    by_name = {o.row.name: o for o in report.rows}
    assert by_name["parameter-proofs"].reds == []
    assert "parameter-proofs" in calls
