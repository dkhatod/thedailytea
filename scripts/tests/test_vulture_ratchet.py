"""The vulture @60 baseline ratchet: one owner, three states, never a silent pass.

The defect these pin: the compare-against-baseline lived as an inline heredoc in the nightly
`vulture-triage` job, so the only gate that ran @60 was a night away from the commit -- and a
new unused function landed green in every land-path gate. `scripts/vulture_ratchet.py` is now
the one owner of the compare; the nightly job and the land path call the same script.

Exit codes are the contract: 0 green, 1 new findings (listed with the triage hint), 2 NOT
MEASURED (vulture itself failed, the baseline is unreadable, or the output is unparseable).
Vulture exits 3 when it finds dead code and 0 when clean -- rc 3 is findings, never a failure.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import vulture_ratchet  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script

OLD = "backend/app/api/errors.py:44: unused function '_app_error' (60% confidence)"
NEW = "backend/app/api/errors.py:99: unused function 'brand_new_dead' (60% confidence)"
GONE = "backend/app/api/old.py:12: unused function 'long_gone' (60% confidence)"


def runner(
    stdout: str, rc: int, stderr: str = ""
) -> Callable[..., subprocess.CompletedProcess[str]]:
    """A fake `subprocess.run`: what vulture printed and its rc, nothing else."""

    def fake(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        return subprocess.CompletedProcess(cmd, rc, stdout, stderr)

    return fake


def repo_with_baseline(tmp_path: Path, entries: list[str]) -> Path:
    (tmp_path / "backend").mkdir(parents=True, exist_ok=True)
    lines = ["# header comment", *entries]
    (tmp_path / "backend" / "vulture_baseline.txt").write_text("\n".join(lines) + "\n")
    return tmp_path


def test_a_new_finding_reds_and_names_the_triage_hint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A new dead def vs the baseline is exit 1 and lists the normalized finding."""
    root = repo_with_baseline(tmp_path, [vulture_ratchet.normalize(OLD).pop()])
    code = vulture_ratchet.main([], run=runner(f"{OLD}\n{NEW}\n", 3), root=root)
    out = capsys.readouterr().out
    assert code == 1, out
    assert "NEW backend/app/api/errors.py: unused function 'brand_new_dead'" in out, out
    assert "::error" in out, out
    assert "vulture_whitelist.py" in out, out
    assert "Regenerating the baseline" in out, out


def test_a_removed_finding_is_a_notice_never_fatal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A shrinking baseline is the welcome direction: exit 0, notice and removed line."""
    root = repo_with_baseline(
        tmp_path,
        [vulture_ratchet.normalize(OLD).pop(), vulture_ratchet.normalize(GONE).pop()],
    )
    code = vulture_ratchet.main([], run=runner(f"{OLD}\n", 3), root=root)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "removed from baseline set" in out and "long_gone" in out, out
    assert "::notice" in out, out


def test_vulture_rc_3_is_findings_not_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """rc 3 with an exact baseline match is green -- vulture's 'found things' code is data."""
    root = repo_with_baseline(tmp_path, [vulture_ratchet.normalize(OLD).pop()])
    code = vulture_ratchet.main([], run=runner(f"{OLD}\n", 3), root=root)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "0 new" in out, out


def test_a_vulture_failure_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Any rc other than 0 or 3 is vulture itself failing: exit 2, stderr shown."""
    root = repo_with_baseline(tmp_path, [vulture_ratchet.normalize(OLD).pop()])
    code = vulture_ratchet.main([], run=runner("", 1, stderr="boom: syntax error"), root=root)
    out = capsys.readouterr().out
    assert code == 2, out
    assert "NOT MEASURED" in out, out
    assert "boom: syntax error" in out, out


def test_an_unreadable_baseline_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing baseline is a question with no answer: exit 2, never a green over 0 entries."""
    code = vulture_ratchet.main([], run=runner(f"{OLD}\n", 3), root=tmp_path)
    out = capsys.readouterr().out
    assert code == 2, out
    assert "NOT MEASURED" in out, out
    assert "vulture_baseline.txt" in out, out


def test_unrecognized_output_is_not_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Findings vulture printed in a format we cannot parse refuse a silent pass: exit 2."""
    root = repo_with_baseline(tmp_path, [])
    code = vulture_ratchet.main([], run=runner("garbage that is not a finding\n", 3), root=root)
    out = capsys.readouterr().out
    assert code == 2, out
    assert "NOT MEASURED" in out, out
    assert "unrecognized format" in out, out


def test_normalize_strips_the_line_and_confidence_suffix() -> None:
    """Line shifts never churn the baseline: normalize to `path: kind 'name'`."""
    assert vulture_ratchet.normalize(f"{OLD}\n") == {
        "backend/app/api/errors.py: unused function '_app_error'"
    }


def test_the_command_is_the_one_the_baseline_header_documents() -> None:
    """One owner of the argv: backend/app + SDK, the whitelist, and --min-confidence 60."""
    cmd = vulture_ratchet.vulture_command()
    assert "--min-confidence" in cmd and cmd[cmd.index("--min-confidence") + 1] == "60"
    assert "backend/app" in cmd and "backend/thedailytea_sdk" in cmd
    assert "backend/vulture_whitelist.py" in cmd
