"""The projection census and the doc's numbers may not outlive the tree.

`evidence/projection/census.json` is re-derived by `evidence/projection/census.py` from this tree,
and `docs/projection-layer-design.md` §1 quotes its counts. Both are pinned: change a module or a
class and this test reds, so a number in the document cannot drift from the script that printed it.
The script writes the file in place, so the committed bytes are restored in a `finally` even when
the comparison fails.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CENSUS = ROOT / "evidence" / "projection" / "census.json"
DOC = ROOT / "docs" / "projection-layer-design.md"


def test_the_committed_census_is_what_the_script_prints_now() -> None:
    sys.path.insert(0, str(ROOT))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    before = CENSUS.read_bytes()
    try:
        ran = proc.run([sys.executable, "evidence/projection/census.py"], cwd=ROOT, timeout=300)
        assert ran.code == 0, ran.stderr
        assert CENSUS.read_bytes() == before, (
            "evidence/projection/census.json is stale — run "
            "`uv run python evidence/projection/census.py` and update the doc's numbers"
        )
    finally:
        CENSUS.write_bytes(before)


def test_the_doc_quotes_the_counts_the_census_holds() -> None:
    counts = json.loads(CENSUS.read_text(encoding="utf-8"))["counts"]
    assert counts["unclassified"] == 0, "every page-orphan needs a class in census.py::CLASSES"
    assert counts["views_without_ir"] == 0, "every view must read a named store"
    assert counts["view_share"] == round(counts["views"] / counts["orphans"], 3)
    text = DOC.read_text(encoding="utf-8")
    quoted = re.search(
        r"\*\*The universe today: (\d+) modules\*\* = (\d+) tool modules \(4 page tools\) "
        r"\+ \*\*(\d+) page-orphans\*\*",
        text,
    )
    assert quoted, "§1's `The universe today` line is gone or reworded — update this test with it"
    assert tuple(int(g) for g in quoted.groups()) == (
        counts["universe"],
        counts["tool_modules"],
        counts["orphans"],
    ), "§1's headline counts drifted from census.json"
    for cls, key in (("view", "views"), ("one-off", "one_off"), ("different", "different")):
        row = re.search(rf"^\| \*{{0,2}}{cls}\*{{0,2}} \| \*{{0,2}}(\d+)\*{{0,2}} \|", text, re.M)
        assert row, f"§1's {cls} table row is gone or reworded"
        assert int(row.group(1)) == counts[key], f"§1's {cls} count drifted from census.json"
