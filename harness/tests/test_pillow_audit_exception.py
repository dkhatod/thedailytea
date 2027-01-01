"""Pillow CVE-2026-137940 audit exception: narrow, dated, and safe for this tree.

Split from `test_verification_workflow.py` when that file reached its 754-line budget.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# pyrefly: ignore[missing-import] - a sibling test module, resolved by pytest's package import
from harness.tests.test_verification_workflow import (  # noqa: E402
    _nightly_job,
    _step_block,
    _verify_job,
)


def test_pip_audit_pillow_exception_is_narrow_dated_and_unexploitable() -> None:
    """Both audit commands ignore only the reported CVE, with evidence and an expiry."""
    verify_audit = _step_block(
        _verify_job("security"), "Audit Python dependencies (pip-audit, PyPI CVEs)"
    )
    nightly_audit = _step_block(_nightly_job("deps"), "Audit tonight's lock (pip-audit, PyPI CVEs)")
    for audit in (verify_audit, nightly_audit):
        assert audit.count("--ignore-vuln CVE-2026-137940") == 1
        assert "GHSA-rr9w-vmjp-9cg9" in audit
        assert "OWNER-APPROVED 2026-12-22" in audit
        assert "2027-01-31" in audit
        assert "no code in" in audit
        assert "ImageMath" in audit
    roots = (ROOT / "backend/app", ROOT / "scripts/edition_reel", ROOT / "plugins")
    offenders = [
        str(path.relative_to(ROOT))
        for root in roots
        for path in root.rglob("*.py")
        if "ImageMath" in path.read_text() or "lambda_eval" in path.read_text()
    ]
    assert not offenders, (
        f"Pillow CVE-2026-137940 exception assumes no ImageMath usage; re-review: {offenders}"
    )
