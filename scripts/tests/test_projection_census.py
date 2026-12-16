"""The projection census and the doc's numbers may not outlive the tree.

`evidence/projection/census.json` is re-derived by `evidence/projection/census.py` from this tree,
and `docs/projection-layer-design.md` quotes its counts, line splits, wall-input sizes and page
baselines. Both are pinned: change a module, a class, a page or a wall input and this test reds, so
a number in the document cannot drift from the script that printed it. The script writes the file
in place, so the committed bytes are restored in a `finally` even when the comparison fails.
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


def _census() -> dict[str, Any]:
    return json.loads(CENSUS.read_text(encoding="utf-8"))


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _int(text: str) -> int:
    return int(text.replace(" ", "").replace("\u202f", ""))


def _lead_int(cell: str) -> int:
    got = re.match(r"(\d[\d ]*)", cell.replace("*", "").strip())
    assert got, f"expected a leading count in table cell {cell!r}"
    return _int(got.group(1))


def _space(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def _table(text: str, header: str) -> list[list[str]]:
    """Rows of the Markdown table whose header line starts with `header`."""
    got = re.search(rf"^{re.escape(header)}[^\n]*\n\|[-:| ]+\n((?:\|[^\n]*\n)+)", text, re.M)
    assert got, f"table {header!r} is gone or reworded"
    return [_cells(line) for line in got.group(1).strip().splitlines()]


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
    data = _census()
    counts = data["counts"]
    assert counts["unclassified"] == 0, "every page-orphan needs a class in census.py::CLASSES"
    assert counts["views_without_ir"] == 0, "every view must read a named store"
    assert counts["view_share"] == round(counts["views"] / counts["orphans"], 3)
    text = _doc()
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
    legs = re.search(
        r"\*\*(\d+) page-orphans\*\* \((\d+)\s+renderer-name \+ (\d+)\s+printer\)", text
    )
    assert legs, "§1's found-by legs line is gone or reworded"
    assert tuple(int(g) for g in legs.groups()) == (
        counts["orphans"],
        counts["found_by"]["renderer"],
        counts["found_by"]["printer"],
    ), "§1's renderer-name/printer legs drifted from census.json"
    share = counts["views"] / counts["orphans"] * 100
    reports = counts["views"] + counts["one_off"]
    report_share = counts["views"] / reports * 100
    assert f"{counts['views']} of {counts['orphans']} = {share:.1f} %" in text
    assert f"{counts['views']}/{reports} = {report_share:.1f} %" in text
    heading = re.search(r"^## 3\. The (\d+) page-orphans", text, re.M)
    assert heading, "§3's heading is gone or reworded"
    assert int(heading.group(1)) == counts["orphans"], "§3's heading count drifted from §1"


def test_the_doc_enumerates_the_orphans_the_census_holds() -> None:
    orphans = {c["module"]: c for c in _census()["orphans"]}
    text = _doc()
    section = text[text.index("## 3.") : text.index("## 4.")]
    rows = re.findall(r"^\| `([^`]+)` \| (\d+) \| (renderer|printer) \|", section, re.M)
    assert {mod for mod, _, _ in rows} == set(orphans), "§3's orphan table drifted from census.json"
    for mod, lines, leg in rows:
        assert int(lines) == orphans[mod]["lines"], f"§3's line count for {mod} drifted"
        assert leg == orphans[mod]["found_by"], f"§3's found-by leg for {mod} drifted"


def test_the_doc_quotes_the_page_tools_and_baselines_the_census_holds() -> None:
    data = _census()
    text = _doc()
    base = data["byte_baselines"]
    cat = data["explain_catalogue"]
    quoted_cat = re.search(
        r"catalogue: (\d+) gates, (\d+) targets, (\d+) with an entry, (\d+) aliases, "
        r"\*\*(\d+) declared non-gate\*\*, (\d+) unclassified",
        text,
    )
    assert quoted_cat, "§2's explain catalogue line is gone or reworded"
    assert tuple(int(g) for g in quoted_cat.groups()) == (
        cat["gates"],
        cat["targets"],
        cat["with_entry"],
        cat["aliases"],
        cat["non_gate"],
        cat["unclassified"],
    ), "§2's explain catalogue drifted from census.json"
    quoted_flags = re.search(r"`--json` exists in \*\*(\d+)\*\*\s+scripts/harness modules", text)
    assert quoted_flags, "§2's --json count is gone or reworded"
    assert int(quoted_flags.group(1)) == data["flags"]["json"], "§2's --json count drifted"
    assert data["flags"]["brief"] == 0 and "There is no `--brief` flag" in text
    rows: dict[str, list[str]] = {}
    for found in re.finditer(
        r"^\| \*\*(explain|selftest|tip-audit|scorecard)\*\* \|.*$", text, re.M
    ):
        rows[found.group(1)] = _cells(found.group(0))
    assert set(rows) == {"explain", "selftest", "tip-audit", "scorecard"}, "§2's tool table changed"
    got = re.search(
        r"(\d[\d ]*) B default / (\d[\d ]*) B map / (\d[\d ]*) B one gate", rows["explain"][-1]
    )
    assert got and tuple(_int(g) for g in got.groups()) == (
        base["explain brief"],
        base["explain map"],
        base["explain one gate"],
    ), "§2's explain bytes drifted"
    got = re.search(r"brief (\d[\d ]*) B / `--full` (\d[\d ]*) B", rows["selftest"][-1])
    assert got and tuple(_int(g) for g in got.groups()) == (
        base["selftest brief"],
        base["selftest full"],
    ), "§2's selftest bytes drifted"
    assert f"`--json` {_space(base['scorecard json'])} B" in rows["scorecard"][-1]
    assert rows["tip-audit"][-1].startswith(f"{_space(base['tip-audit'])} B")
    assert f"{base['tip-audit checks']} checks" in rows["tip-audit"][2]
    baselines = {
        row[0]: [_int(n) for n in re.findall(r"(\d[\d ]*) B", row[1])]
        for row in _table(text, "| Page | Baseline | Note |")
    }
    assert baselines["explain brief / `--map`"] == [base["explain brief"], base["explain map"]]
    assert baselines["selftest brief / `--full`"] == [base["selftest brief"], base["selftest full"]]
    assert baselines["tip-audit"] == [base["tip-audit"]]
    assert baselines["scorecard `--json`"] == [base["scorecard json"]]
    assert baselines["test-taxonomy `--report`"] == [base["test-taxonomy report"]]
    assert baselines["quick"] == [base["quick"]]
    assert baselines["value_report"] == [base["value-report refusal"]]


def test_the_doc_quotes_the_consumer_counts_the_census_holds() -> None:
    data = _census()
    text = _doc()
    consumers = data["consumers"]
    keys = ("total", "code", "docs", "tests", "records")
    for tool in ("explain", "selftest", "tip-audit", "scorecard"):
        row = re.search(rf"^\| {tool} \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|", text, re.M)
        assert row, f"§6's {tool} consumer row is gone or reworded"
        assert tuple(int(g) for g in row.groups()) == tuple(consumers[tool][k] for k in keys), (
            f"§6's {tool} consumer counts drifted from census.json"
        )
    totals = [consumers[t]["total"] for t in ("explain", "selftest", "tip-audit", "scorecard")]
    summed = re.search(r"(\d+) \+ (\d+) \+ (\d+) \+ (\d+) = (\d+) file mentions", text)
    assert summed, "§6's consumer-sum line is gone or reworded"
    assert [int(summed.group(i)) for i in range(1, 5)] == totals
    assert int(summed.group(5)) == sum(totals)
    for tool in ("tip-audit", "scorecard"):
        line = re.search(rf"^\| {tool} \|.*$", text, re.M)
        assert line, f"§6's {tool} row is gone"
        named = re.search(r"(\d+) test files", line.group(0))
        assert named and int(named.group(1)) == len(consumers[tool]["test_files"])


def test_the_doc_quotes_the_line_split_and_fold_the_census_holds() -> None:
    data = _census()
    text = _doc()
    split = data["line_split"]
    fold = split["fold"]
    rows = {
        row[0].strip("`"): row
        for row in _table(text, "| Module | Total | render | logic | overhead | Class |")
    }
    for row in split["modules"]:
        mod = row["module"]
        assert mod in rows, f"§6's line-split row for {mod} is gone or reworded"
        cells = rows[mod]
        assert tuple(_lead_int(c) for c in cells[1:5]) == (
            row["total"],
            row["render"],
            row["logic"],
            row["overhead"],
        ), f"§6's line split for {mod} drifted from census.json"
    total = split["sum"]
    assert tuple(_lead_int(c) for c in rows["**sum of the 8**"][1:5]) == (
        total["total"],
        total["render"],
        total["logic"],
        total["overhead"],
    ), "§6's line-split sum drifted from census.json"
    proved = re.search(
        r"the line split of the 8 page halves "
        r"\((\d+)\s+render / (\d+)\s+logic / (\d+)\s+overhead\)",
        text,
    )
    assert proved and tuple(int(g) for g in proved.groups()) == (
        total["render"],
        total["logic"],
        total["overhead"],
    ), "§7's line-split numbers drifted from census.json"
    one_off = re.search(
        r"the \*\*(\d+) one-off page halves\*\* \((\d+) lines total; (\d+) render lines", text
    )
    assert one_off and tuple(int(g) for g in one_off.groups()) == (
        fold["one_off_halves"]["modules"],
        fold["one_off_halves"]["total"],
        fold["one_off_halves"]["render"],
    ), "§6's not-bought one-off line drifted from census.json"
    diff = re.search(r"the \*\*(\d+) different-things' renderers\*\* \((\d+) lines\)", text)
    assert diff and tuple(int(g) for g in diff.groups()) == (
        fold["different_renderers"]["modules"],
        fold["different_renderers"]["render"],
    ), "§6's not-bought different renderers drifted from census.json"
    logic = re.search(r"the \*\*(\d+) logic lines\*\* inside the", text)
    assert logic and int(logic.group(1)) == total["logic"]
    formatting = re.search(r"\((\d+) of them page formatting", text)
    assert formatting and int(formatting.group(1)) == fold["page_formatting_logic"]
    fold_rows = _table(text, "| Fold item | Modules | Lines |")

    def by_phrase(phrase: str) -> list[str]:
        for cells in fold_rows:
            if phrase in cells[0]:
                return cells
        raise AssertionError(f"§6's fold row {phrase!r} is gone")

    views = by_phrase("View `render` functions of the")
    assert (_lead_int(views[1]), _lead_int(views[2])) == (
        fold["views"]["modules"],
        fold["views"]["render"],
    ), "§6's view-render fold row drifted from census.json"
    assert _lead_int(by_phrase("non-render page formatting")[2]) == fold["taxonomy_nonrender"]
    assert _lead_int(by_phrase("whole file (render 19")[2]) == fold["explain_brief"]
    assert _lead_int(by_phrase("`selftest_page.py` render")[2]) == fold["selftest_page_render"]
    tools = by_phrase("Tool renderers")
    got = re.search(
        r"`explain\.py` (\d+), `tip_audit\.py` (\d+), `scorecard/__init__\.py` (\d+)", tools[0]
    )
    assert got and [int(g) for g in got.groups()] == [
        fold["tool_renderers"]["scripts/explain.py"],
        fold["tool_renderers"]["scripts/tip_audit.py"],
        fold["tool_renderers"]["harness/scorecard/__init__.py"],
    ]
    assert _lead_int(tools[2]) == fold["tool_renderers"]["sum"]
    total_row = by_phrase("total foldable")
    distinct = re.search(r"(\d+) distinct", total_row[1])
    assert distinct and int(distinct.group(1)) == fold["distinct"]
    assert _lead_int(total_row[2]) == fold["total"]
    assert f"{_space(fold['total'])} foldable lines" in text


def test_the_doc_quotes_the_wall_input_counts_the_census_holds() -> None:
    data = _census()
    text = _doc()
    walls = data["wall_inputs"]
    quoted = re.search(
        r"input sets at `[0-9a-f]+`: sabotage (\d+),\s+knob-proofs (\d+), scenarios (\d+), "
        r"parity (\d+) paths",
        text,
    )
    assert quoted, "§6's wall-input counts line is gone or reworded"
    assert tuple(int(g) for g in quoted.groups()) == (
        walls["sabotage"]["paths"],
        walls["knob-proofs"]["paths"],
        walls["scenarios"]["paths"],
        walls["parity"]["paths"],
    ), "§6's wall-input sizes drifted from census.json"
    members = re.search(r"\((\d+) of the (\d+) universe modules are in a wall input set", text)
    assert members, "§7's wall-input membership line is gone or reworded"
    assert int(members.group(1)) == walls["universe_in_any"]
    assert int(members.group(2)) == data["counts"]["universe"]


def test_the_header_names_the_sha_the_numbers_were_measured_at() -> None:
    text = _doc()
    header = re.search(r"^Measured at `([0-9a-f]{7,40})`", text, re.M)
    assert header, "the doc header must name the sha the numbers were measured at"
    sha = header.group(1)
    assert "52c5eb8ff" not in text, "the doc still quotes the old measurement sha"
    for pattern in (
        rf"rest are measured at `{sha}`",
        rf"input sets at `{sha}`",
        rf"wall_inputs` at `{sha}`",
    ):
        assert re.search(pattern, text), f"measurement-sha mention disagrees with header: {pattern}"
