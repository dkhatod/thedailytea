"""The report's captured study source reads from the product-local evidence root."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import report_facts  # noqa: E402  # pyrefly: ignore[missing-import]


def test_capture_studies_reads_the_product_neutral_result_path(tmp_path: Path) -> None:
    result = tmp_path / "harness-local" / "evidence" / "studies" / "s2-specificity" / "RESULT.md"
    result.parent.mkdir(parents=True)
    result.write_text("The study is UNSCORABLE, not safe.\n", encoding="utf-8")
    taken = report_facts._capture_studies(tmp_path)
    assert taken["s2-specificity.txt"] == (
        "harness-local/evidence/studies/s2-specificity/RESULT.md",
        "The study is UNSCORABLE, not safe.",
    )
