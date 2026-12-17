"""The projection census is re-derived from the tree, and the design page quotes none of it.

`evidence/projection/census.json` is written by `evidence/projection/census.py` from this tree and
is the **one home** of the projection design's measurements; `docs/projection-layer-design.md`
points at it and holds no count of its own. The guard is therefore a census guard:

* the committed census must be what the script prints now — the failure message names the command;
* the census's own invariants must hold: every page-orphan carries a class, every view reads a named
  store, the view share stays below half (the falsifier decided against the layer's original
  shape), the grouping covers every view and tool entry once, the line split and the fold add up,
  the consumer totals are their buckets, and the wall input sets hold what the trap says they hold;
* the design page must hold **no hand-copy of a census count** — the shapes it used to quote (the
  §1 class table, a §2 measured-bytes column, the §3 orphan rows, the §4 view table, the §6
  consumer row and sum, the line-split and fold tables, the byte-baseline table, the wall-input
  counts and matrix, and a "measured at `<sha>`" header) are asserted absent.

The last two are what make the old drift class impossible: **nothing here compares the page with a
census number**, so a census re-derive can never leave the page red — there is no second copy to go
stale. A number copied back into the page is a red test, and its fix is a pointer, not a re-quote.
`reviews/surface-ratchet.json` and `reviews/p7-night-dispatch.json` recorded the class (a re-derive
left the §3/§6 rows quoting pre-derive counts, and `verify-changed` did not select this file for a
`census.json` change — the edge is now declared in `harness/harness.toml` as
`[[visibility.data_edges]]` and pinned by `scripts/tests/test_impact_base.py`). The script writes
the file in place, so the guard runs it in a `head_tree` copy of the committed tree
(`git_fixtures.head_tree`) and never mutates the working tree.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CENSUS = ROOT / "evidence" / "projection" / "census.json"
DOC = ROOT / "docs" / "projection-layer-design.md"
TOOLS = ("explain", "selftest", "tip-audit", "scorecard")
WALLS = ("sabotage", "parameter-proofs", "scenarios", "parity")
TIP_SCRIPTS = (
    "scripts/tip_audit.py",
    "scripts/tip_inputs.py",
    "scripts/tip_stamps.py",
    "scripts/tip_stamps.json",
)


def _census() -> dict[str, Any]:
    return json.loads(CENSUS.read_text(encoding="utf-8"))


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_committed_census_is_what_the_script_prints_now(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from git_fixtures import head_tree  # pyrefly: ignore[missing-import]
    from harness.core import proc  # pyrefly: ignore[missing-import]

    with head_tree(tmp_path) as tree:
        ran = proc.run([sys.executable, "evidence/projection/census.py"], cwd=tree, timeout=300)
        assert ran.code == 0, ran.stderr
        out = tree / "evidence" / "projection" / "census.json"
        assert out.read_bytes() == CENSUS.read_bytes(), (
            "evidence/projection/census.json is stale — run "
            "`uv run python evidence/projection/census.py` (or `uv run python scripts/rederive.py`)"
        )


def test_the_census_classes_every_page_orphan_and_every_view_reads_a_store() -> None:
    data = _census()
    counts = data["counts"]
    assert counts["unclassified"] == 0, "every page-orphan needs a class in census.py::CLASSES"
    assert counts["views_without_ir"] == 0, "every view must read a named store"
    orphans = data["orphans"]
    assert (
        counts["orphans"]
        == len(orphans)
        == (counts["views"] + counts["one_off"] + counts["different"] + counts["unclassified"])
    ), "the class counts must add up to the orphan list"
    assert counts["universe"] == counts["tool_modules"] + counts["orphans"]
    assert counts["tool_modules"] == len(data["tool_modules"])
    assert counts["page_tools"] == len(data["page_tools"]) == len(TOOLS)
    for tool in TOOLS:
        assert data["page_tools"][tool]["entry"].endswith(".py"), tool
    assert counts["found_by"] == {
        leg: sum(1 for c in orphans if c["found_by"] == leg) for leg in ("renderer", "printer")
    }, "the found-by legs must count the orphan list"
    assert counts["view_share"] == round(counts["views"] / counts["orphans"], 3)
    assert counts["orphan_lines"] == sum(c["lines"] for c in orphans)


def test_the_falsifier_is_decided_against_the_original_shape() -> None:
    """Most page-orphans are not views: the layer as "collapse them into views" stays wrong.

    Pinned on the data, not on a sentence in the design page — a tree that moves the share over
    half reds here, and the decision to widen the layer is then a design question with a test.
    """
    counts = _census()["counts"]
    assert counts["views"] / counts["orphans"] < 0.5, "the view share crossed half"


def test_the_view_grouping_covers_every_view_and_tool_entry_once() -> None:
    data = _census()
    groups = data["view_groups"]
    assert groups["count"] == len(groups["groups"])
    seen: list[str] = []
    for name, group in groups["groups"].items():
        assert group["folded"] == len(group["modules"]) == len(group["labels"]), name
        assert group["reads"], f"§4's view {name} reads no store"
        seen.extend(group["modules"])
    assert len(seen) == len(set(seen)), "a module is in two view groups"
    assert sum(g["folded"] for g in groups["groups"].values()) == (
        data["counts"]["views"] + data["counts"]["page_tools"]
    )
    assert "scripts/view.py" in seen or data["counts"]["views"] > 0


def test_the_line_split_sums_to_its_rows_and_its_fold_to_the_total() -> None:
    data = _census()
    split = data["line_split"]
    summed = split["sum"]
    for key in ("total", "render", "logic", "overhead"):
        assert summed[key] == sum(row[key] for row in split["modules"]), key
    fold = split["fold"]
    tool_sum = fold["tool_renderers"]["sum"]
    assert tool_sum == sum(
        value for key, value in fold["tool_renderers"].items() if key != "sum"
    ), fold["tool_renderers"]
    rows = [
        fold["views"]["render"],
        fold["taxonomy_nonrender"],
        fold["explain_brief"],
        fold["selftest_page_render"],
        tool_sum,
    ]
    assert fold["total"] == sum(rows), "the fold rows must add to the foldable total"
    assert fold["distinct"] <= fold["views"]["modules"] + 1 + 1 + 1 + 3
    for row in split["modules"]:
        assert row["logic"] >= sum(row["logic_spans"].values()), row["module"]


def test_the_consumer_totals_are_the_sum_of_their_buckets() -> None:
    consumers = _census()["consumers"]
    assert set(consumers) == set(TOOLS)
    for tool in TOOLS:
        row = consumers[tool]
        buckets = ("code", "docs", "tests", "records")
        assert row["total"] == sum(row[b] for b in buckets), tool
        assert row["code"] == len(row["code_files"]), tool
        assert row["tests"] == len(row["test_files"]), tool
        assert not any(f.startswith("evidence/projection/") for f in row["code_files"]), tool


def test_the_wall_input_sets_hold_what_the_trap_says_they_hold() -> None:
    data = _census()
    walls = data["wall_inputs"]
    sets = {name: set(walls[name]["path_list"]) for name in WALLS}
    assert all(walls[name]["paths"] == len(sets[name]) for name in WALLS)
    union = set().union(*sets.values())
    for required in ("Makefile", "harness/selftest.toml"):
        assert all(required in path_set for path_set in sets.values()), required
    for module in TIP_SCRIPTS:
        assert not any(module in path_set for path_set in sets.values()), module
    universe = {row["module"] for row in data["orphans"] + data["tool_modules"]}
    assert walls["universe_in_any"] == len(universe & union)
    for name in WALLS:
        assert walls[name]["universe"] == len(universe & sets[name]), name
    assert "harness/tests/test_selftest.py" in walls["parity"]["command"]


#: The shapes this page used to carry a census number in. Each is asserted **absent**: the page
#: points at `census.json` instead, so a re-derive cannot leave it quoting an old count.
HAND_COPIES = (
    ("the measured-at header", r"^Measured at `[0-9a-f]{7,40}`", re.M),
    ("§1's universe line", r"\*\*The universe today: \d+ modules\*\*", 0),
    ("§1's class table row", r"^\| \*{0,2}(view|one-off|different)\*{0,2} \| \*{0,2}\d+", re.M),
    ("§1's share arithmetic", r"of \d+ = \d+\.\d+ %", 0),
    ("§2's measured-bytes column", r"Measured bytes", 0),
    ("§2's --json count", r"--json` exists in \*\*\d+\*\*", 0),
    ("§3's numbered title", r"^#{2,3} .*\b\d+ (page-orphans|named views|one-offs|different)", re.M),
    ("§3's orphan row", r"^\| `[^`]+` \| \d+ \| (renderer|printer) \|", re.M),
    ("§4's numbered title", r"^## 4\. The named views they really are \(\d+\)", re.M),
    ("§4's view table", r"^\| View \| Reads \| Modules", re.M),
    ("§6's consumer row", r"^\| (explain|selftest|tip-audit|scorecard) \| \d+ \| \d+ \|", re.M),
    ("§6's consumer sum", r"\d+ \+ \d+ \+ \d+ \+ \d+ = \d+ file mentions", 0),
    ("§6's line-split table", r"^\| Module \| Total \| render \| logic \| overhead", re.M),
    ("§6's fold table", r"^\| Fold item \| Modules \| Lines \|", re.M),
    ("§6's byte-baseline table", r"^\| Page \| Baseline \| Note \|", re.M),
    ("§6's wall-input counts", r"input sets at `[0-9a-f]+`", 0),
    ("§6's wall-input membership", r"of the \d+ universe modules are in a wall input set", 0),
    ("§6's wall-input matrix", r"^\| File a P4 change would touch \|", re.M),
)


def test_the_design_page_quotes_no_census_number() -> None:
    """The class this file exists for: the page held a second copy of the census's numbers.

    A census re-derive then left the page quoting pre-derive counts and redded this file outside
    the selection of the branch that moved it. The page now quotes none: the shapes above are gone,
    and nothing here compares the page with a census figure, so a re-derive cannot red it.
    """
    text = _doc()
    found = [
        f"{name}: {text[match.start() : match.end()]!r}"
        for name, pattern, flags in HAND_COPIES
        if (match := re.search(pattern, text, flags))
    ]
    assert not found, (
        "docs/projection-layer-design.md carries a hand-copied census number again — point at "
        "evidence/projection/census.json instead:\n" + "\n".join(found)
    )


def test_the_design_page_points_at_the_one_owner() -> None:
    """A page that removed its numbers must say where they went, and how to re-derive them."""
    text = _doc()
    assert "evidence/projection/census.json" in text
    assert "evidence/projection/census.py" in text
    assert "uv run python evidence/projection/census.py" in text
    assert "scripts/tests/test_projection_census.py" in text
    assert "reviews/surface-ratchet.json" in text and "reviews/p7-night-dispatch.json" in text
