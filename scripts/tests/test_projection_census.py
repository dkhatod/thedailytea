"""The projection census and the doc's numbers may not outlive the tree.

`evidence/projection/census.json` is re-derived by `evidence/projection/census.py` from this tree,
and `docs/projection-layer-design.md` quotes its counts, line splits, wall-input sizes and page
baselines. Both are pinned: change a module, a class, a page or a wall input and this test reds, so
a number in the document cannot drift from the script that printed it. The script writes the file
in place, so the committed bytes are restored in a `finally` even when the comparison fails.
"""

from __future__ import annotations

import ast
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


def _git(*args: str) -> str:
    sys.path.insert(0, str(ROOT))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    ran = proc.run(["git", *args], cwd=ROOT, timeout=60)
    assert ran.code == 0, f"git {' '.join(args)} failed: {ran.stderr.strip()}"
    return ran.stdout.strip()


def _stem(module: str) -> str:
    """The doc's §4 label for an orphan module: its short stem (same rule as census._view_label)."""
    rel = module.removesuffix(".py")
    parts = rel.split("/")
    if parts[0] == "scripts":
        return "/".join(parts[1:])
    if parts[0] == "harness":
        if len(parts) > 2 and parts[1] in ("core", "bin"):
            return "/".join(parts[2:])
        return "/".join(parts[1:])
    return rel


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
            "`uv run python evidence/projection/census.py` and update the doc's numbers"
        )


def test_a_new_catalogue_row_moves_the_derived_tip_audit_pin(tmp_path: Path) -> None:
    """A row added in another lane moves the walls denominator; the writer derives the new pin.

    Red first against the hand-recorded constant: census.py wrote the old count unchanged while
    the page the tree prints moved by one, so the strengthened test_view guard red on the lane's
    dirty tree and the lane had to hand-edit census.py + quotes + census.json. With the pin
    derived from `tip_audit.checked_count`, one fake catalogue row in the scratch tree makes
    census.py write the old pin plus one and projection_quotes re-quote the doc from it.
    """
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from git_fixtures import head_tree  # pyrefly: ignore[missing-import]
    from harness.core import proc  # pyrefly: ignore[missing-import]

    before = _census()["byte_baselines"]["tip-audit checks"]
    assert isinstance(before, int)
    with head_tree(tmp_path) as tree:
        catalogue = tree / "scripts" / "sabotage_catalogue.py"
        text = catalogue.read_text(encoding="utf-8")
        marker = "ENTRIES: tuple[Entry, ...] = (*ENTRIES, *GATE_ENTRIES)"
        assert marker in text, "the catalogue tail moved; update this writer test's marker"
        fake = (
            marker
            + "\nENTRIES = (\n    *ENTRIES,\n    Entry(\n"
            '        name="auto-pin-fake-probe",\n'
            '        guard="scripts/sabotage.py::test_never_run",\n'
            '        target="missing-auto-pin-probe.txt",\n'
            '        create="# one extra catalogue row\\n",\n'
            '        gate="true",\n'
            '        expect="probe",\n'
            '        note="moves the walls denominator by one",\n'
            "    ),\n)"
        )
        catalogue.write_text(text.replace(marker, fake, 1), encoding="utf-8")
        ran = proc.run([sys.executable, "evidence/projection/census.py"], cwd=tree, timeout=300)
        assert ran.code == 0, ran.stderr
        out = json.loads((tree / "evidence" / "projection" / "census.json").read_text())
        after = out["byte_baselines"]["tip-audit checks"]
        assert after == before + 1, (
            f"a new sabotage row must move the derived tip-audit checks pin: {before} -> {after}"
        )
        quoted = proc.run(
            [sys.executable, "scripts/projection_quotes.py", "--write"], cwd=tree, timeout=120
        )
        assert quoted.code == 0, quoted.stderr
        doc = (tree / "docs" / "projection-layer-design.md").read_text(encoding="utf-8")
        assert f"{after} checks" in doc, "projection_quotes did not re-quote the moved pin"


def test_the_doc_quotes_the_counts_the_census_holds() -> None:
    data = _census()
    counts = data["counts"]
    assert counts["unclassified"] == 0, "a page-orphan needs a class: census_classes.py::CLASSES"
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
    classes = {"named views": "view", "one-offs": "one-off", "different things": "different"}
    seen: dict[str, str] = {}
    for part in re.split(r"^### ", section, flags=re.M)[1:]:
        head = part.splitlines()[0].strip()
        matched = [cls for prefix, cls in classes.items() if head.startswith(prefix)]
        assert len(matched) == 1, f"§3's subsection {head!r} is not one of the three classes"
        cls = matched[0]
        count = re.search(r"\((\d+)\)", head)
        assert count, f"§3's subsection {head!r} lost its count"
        rows = re.findall(
            r"^\| `([^`]+)` \| (\d+) \| (renderer|printer) \| (.*?) \| (.*?) \| (.*?) \|$",
            part,
            re.M,
        )
        expected = sum(1 for o in orphans.values() if o["cls"] == cls)
        assert int(count.group(1)) == expected == len(rows), (
            f"§3's {head!r} count drifted from census.json ({expected} {cls} rows)"
        )
        for mod, lines, leg, targets, ir, _why in rows:
            assert mod not in seen, f"§3 lists {mod} in two subsections"
            seen[mod] = cls
            assert mod in orphans, f"§3 lists {mod}, which census does not hold"
            o = orphans[mod]
            assert o["cls"] == cls, f"§3 puts {mod} under {head!r}; census classes it {o['cls']!r}"
            assert int(lines) == o["lines"], f"§3's line count for {mod} drifted"
            assert leg == o["found_by"], f"§3's found-by leg for {mod} drifted"
            got_targets = (
                [] if targets.strip() in ("—", "") else [t.strip() for t in targets.split(",")]
            )
            assert got_targets == o["targets"], f"§3's targets for {mod} drifted from census.json"
            got_ir = [] if ir.strip() in ("—", "") else [t.strip() for t in ir.split(",")]
            assert got_ir == o["ir"], f"§3's IR for {mod} drifted from census.json"
    assert set(seen) == set(orphans), "§3's orphan table drifted from census.json"


def test_the_doc_groups_the_views_the_census_groups() -> None:
    data = _census()
    text = _doc()
    groups = data["view_groups"]
    counts = data["counts"]
    assert groups["count"] == 13
    heading = re.search(r"^## 4\. The named views they really are \((\d+)\)", text, re.M)
    assert heading, "§4's heading is gone or reworded"
    assert int(heading.group(1)) == groups["count"]
    intro = re.search(
        r"The (\d+) view-orphans and (\d+) tools fall into \*\*(\d+) named views\*\*", text
    )
    assert intro, "§4's intro line is gone or reworded"
    assert tuple(int(g) for g in intro.groups()) == (
        counts["views"],
        counts["page_tools"],
        groups["count"],
    ), "§4's intro counts drifted from census.json"
    rows = {
        row[0].strip("`"): row
        for row in _table(text, "| View | Reads | Modules (orphans + tool) | Folded |")
    }
    assert set(rows) == set(groups["groups"]), "§4's view table drifted from census.json"
    for name, group in groups["groups"].items():
        cells = rows[name]
        for token in group["reads"]:
            assert token in cells[1], f"§4's {name} Reads cell lost {token!r}"
        labels = set(re.findall(r"`([^`]+)`", cells[2])) | set(
            re.findall(r"\*\*([^*]+)\*\*", cells[2])
        )
        assert labels == set(group["labels"]), f"§4's {name} module list drifted from census.json"
        assert _int(cells[3]) == group["folded"] == len(group["modules"])
    adoption = groups["groups"]["adoption"]
    assert len(adoption["modules"]) == 5, "§4's adoption prose says five modules"
    assert "five modules read the same receipts lake" in text
    assert (
        sum(g["folded"] for g in groups["groups"].values())
        == counts["views"] + counts["page_tools"]
    )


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
    got = re.search(
        r"brief (\d[\d ]*)[\u2013-](\d[\d ]*) B / `--full` (\d[\d ]*)[\u2013-](\d[\d ]*) B",
        rows["selftest"][-1],
    )
    assert got and tuple(_int(g) for g in got.groups()) == (
        base["selftest brief"]["min"],
        base["selftest brief"]["max"],
        base["selftest full"]["min"],
        base["selftest full"]["max"],
    ), "§2's selftest bytes drifted"
    got = re.search(r"`--json` (\d[\d ]*)[\u2013-](\d[\d ]*) B", rows["scorecard"][-1])
    assert got and tuple(_int(g) for g in got.groups()) == (
        base["scorecard json"]["min"],
        base["scorecard json"]["max"],
    ), "§2's scorecard bytes drifted"
    assert rows["tip-audit"][-1].startswith(f"{_space(base['tip-audit'])} B")
    assert f"{base['tip-audit checks']} checks" in rows["tip-audit"][2]
    baseline_cells = {row[0]: row[1] for row in _table(text, "| Page | Baseline | Note |")}
    baseline_notes = {row[0]: row[2] for row in _table(text, "| Page | Baseline | Note |")}

    def bytes_in(cell: str) -> list[int]:
        return [_int(n) for n in re.findall(r"(\d[\d ]*) B", cell)]

    def ranges_in(cell: str) -> list[int]:
        return [
            n
            for pair in re.findall(r"(\d[\d ]*)[\u2013-](\d[\d ]*) B", cell)
            for n in (_int(pair[0]), _int(pair[1]))
        ]

    assert bytes_in(baseline_cells["explain brief / `--map`"]) == [
        base["explain brief"],
        base["explain map"],
    ]
    assert ranges_in(baseline_cells["selftest brief / `--full`"]) == [
        base["selftest brief"]["min"],
        base["selftest brief"]["max"],
        base["selftest full"]["min"],
        base["selftest full"]["max"],
    ]
    assert bytes_in(baseline_cells["tip-audit"]) == [base["tip-audit"]]
    assert ranges_in(baseline_cells["scorecard `--json`"]) == [
        base["scorecard json"]["min"],
        base["scorecard json"]["max"],
    ]
    assert ranges_in(baseline_cells["quick"]) == [base["quick"]["min"], base["quick"]["max"]]

    def formula_in(cell: str) -> tuple[int, int]:
        got = re.search(r"(\d[\d ]*) B \+ (\d+) \u00d7 repo path", cell)
        assert got, f"expected a normalized `N B + F x repo path` baseline in {cell!r}"
        return _int(got.group(1)), int(got.group(2))

    def examples_in(cell: str) -> list[tuple[int, int]]:
        got = re.findall(r"(\d[\d ]*) B at (?:a )?(\d+)(?:-char| char|\))", cell)
        assert got, f"expected worked `N B at a L-char path` examples in {cell!r}"
        return [(_int(n), int(chars)) for n, chars in got]

    # Expected bytes in any clean worktree are `fixed + path_factor x len(this checkout's path)`:
    # the doc states that formula, not a checkout-specific total, so it holds wherever the worktree
    # sits; a wrong constant or path factor in census.py or the doc reds here.
    path_len = len(str(ROOT))
    for label, key, factor in (
        ("test-taxonomy `--report`", "test-taxonomy report", 2),
        ("value_report", "value-report refusal", 1),
    ):
        entry = base[key]
        assert set(entry) == {"fixed", "path_factor"}, f"{key} must store fixed + path_factor"
        assert entry["path_factor"] == factor, f"{key} prints the repo path {factor}x"
        cell = baseline_cells[label]
        doc_fixed, doc_factor = formula_in(cell)
        assert (doc_fixed, doc_factor) == (entry["fixed"], entry["path_factor"]), (
            f"{label}'s doc baseline drifted from census.json"
        )
        assert (
            doc_fixed + doc_factor * path_len == entry["fixed"] + entry["path_factor"] * path_len
        ), f"{label}'s expected bytes for this {path_len}-char checkout disagree with census.json"
        examples = examples_in(baseline_notes[label])
        expected = [(entry["fixed"] + entry["path_factor"] * n, n) for n in (19, 23)]
        assert examples == expected, f"{label}'s worked examples drifted"
        assert all(ex in examples_in(text.partition("## 7.")[2]) for ex in examples), f"§7 {label}"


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
    kinds = {
        c["module"]: ("tool" if c["tool"] else c["cls"])
        for c in data["orphans"] + data["tool_modules"]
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
        expected = kinds.get(mod)
        assert expected and expected in cells[5].replace("*", ""), (
            f"§6's class for {mod} drifted from census.json ({expected})"
        )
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
    ops_row = rows["scripts/ops_page.py"]
    ops_split = next(r for r in split["modules"] if r["module"] == "scripts/ops_page.py")
    spans = {k: int(v) for k, v in ops_split["logic_spans"].items()}
    named = re.findall(
        r"`(selftest_facts|reds_facts|claims_facts|three_numbers|escalations|what_ran)` (\d+)",
        ops_row[3],
    )
    assert named, "§6's ops_page logic breakdown is gone or reworded"
    for fn, size in named:
        assert spans[fn] == int(size), f"§6's ops_page span for {fn} drifted from census.json"
    ops_tree = ast.parse((ROOT / "scripts" / "ops.py").read_text(encoding="utf-8"))
    imported_nodes = [
        node
        for node in ast.walk(ops_tree)
        if isinstance(node, ast.ImportFrom) and node.module == "ops_page"
    ]
    imported = {alias.name for node in imported_nodes for alias in node.names}
    imported_logic = [fn for fn in spans if fn in imported]
    assert set(imported_logic) == {"selftest_facts", "reds_facts", "claims_facts"}, (
        "§6's ops_page imported set drifted from scripts/ops.py"
    )
    kept = sum(spans[fn] for fn in imported_logic)
    rest = sum(spans[fn] for fn in spans if fn not in imported_logic)
    assert set(spans) - set(imported_logic) == {"three_numbers", "escalations", "what_ran"}
    assert (kept, rest) == (34, 127), "§6's ops_page 34/127 split drifted"
    assert (
        f"**{kept} of the {sum(spans.values())} logic lines** "
        "(`selftest_facts`, `reds_facts`, `claims_facts`)"
    ) in ops_row[6]
    other = re.search(
        r"the other \*\*(\d+)\*\* \(`three_numbers`, `escalations`, `what_ran`\)", text
    )
    assert other and int(other.group(1)) == rest
    not_bought = re.search(
        r"`ops_page`\s+(\d+) — of which only (\d+) are imported by `scripts/ops\.py:(\d+)`, "
        r"the other (\d+)",
        text,
    )
    assert not_bought, "§6's Not-bought ops_page sentence is gone or reworded"
    assert (
        int(not_bought.group(1)),
        int(not_bought.group(2)),
        int(not_bought.group(4)),
    ) == (sum(spans.values()), kept, rest), "§6's Not-bought ops_page sentence drifted"
    assert (
        imported_nodes and min(n.lineno for n in imported_nodes) == int(not_bought.group(3)) == 84
    )
    ops_page_tree = ast.parse((ROOT / "scripts" / "ops_page.py").read_text(encoding="utf-8"))
    render_fn = next(
        n
        for n in ops_page_tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "render"
    )
    trio = {"three_numbers", "escalations", "what_ran"}
    calls = [
        (n.func.id, n.lineno)
        for n in ast.walk(ops_page_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in trio
    ]
    assert render_fn.end_lineno is not None, "an ast.parse'd render function has an end_lineno"
    assert calls and all(render_fn.lineno <= line <= render_fn.end_lineno for _, line in calls), (
        "§6 says the other three logic functions are called only inside render in ops_page.py"
    )
    test_ops = (ROOT / "harness" / "tests" / "test_ops.py").read_text(encoding="utf-8").splitlines()
    refs = [(i, name) for i, line in enumerate(test_ops, 1) for name in trio if name in line]
    assert refs == [(382, "escalations")], (
        "§6 says the other three are called once from harness/tests/test_ops.py:382"
    )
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
    tax_row = by_phrase("non-render page formatting")
    assert _lead_int(tax_row[2]) == fold["taxonomy_nonrender"]
    assert "(same 1)" in tax_row[1]
    assert _lead_int(by_phrase("whole file (render 19")[2]) == fold["explain_brief"]
    assert _lead_int(by_phrase("whole file (render 19")[1]) == 1
    assert _lead_int(by_phrase("`selftest_page.py` render")[2]) == fold["selftest_page_render"]
    assert _lead_int(by_phrase("`selftest_page.py` render")[1]) == 1
    tools = by_phrase("Tool renderers")
    got = re.search(
        r"`explain\.py` (\d+), `tip_audit\.py` (\d+), `scorecard/__init__\.py` (\d+)", tools[0]
    )
    assert got and [int(g) for g in got.groups()] == [
        fold["tool_renderers"]["scripts/explain.py"],
        fold["tool_renderers"]["scripts/tip_audit.py"],
        fold["tool_renderers"]["harness/scorecard/__init__.py"],
    ]
    assert _lead_int(tools[1]) == sum(1 for k in fold["tool_renderers"] if k != "sum")
    assert _lead_int(tools[2]) == fold["tool_renderers"]["sum"]
    total_row = by_phrase("total foldable")
    distinct = re.search(r"(\d+) distinct", total_row[1])
    assert distinct and int(distinct.group(1)) == fold["distinct"]
    assert _lead_int(total_row[2]) == fold["total"]
    assert f"{_space(fold['total'])} foldable lines" in text


def test_the_doc_quotes_the_wall_input_counts_and_matrix_the_census_holds() -> None:
    data = _census()
    text = _doc()
    walls = data["wall_inputs"]
    names = ("sabotage", "parameter-proofs", "scenarios", "parity")
    quoted = re.search(
        r"input sets at `[0-9a-f]+`: sabotage (\d+),\s+parameter-proofs (\d+), scenarios (\d+), "
        r"parity (\d+) paths",
        text,
    )
    assert quoted, "§6's wall-input counts line is gone or reworded"
    assert tuple(int(g) for g in quoted.groups()) == tuple(walls[n]["paths"] for n in names), (
        "§6's wall-input sizes drifted from census.json"
    )
    members = re.search(r"\((\d+) of the (\d+) universe modules are in a wall input set", text)
    assert members, "§7's wall-input membership line is gone or reworded"
    assert int(members.group(1)) == walls["universe_in_any"]
    assert int(members.group(2)) == data["counts"]["universe"]
    path_sets = {n: set(walls[n]["path_list"]) for n in names}
    all_paths = set().union(*path_sets.values())
    assert re.search(r"`Makefile` and\s+`harness/selftest\.toml` are in all four", text)
    for required in ("Makefile", "harness/selftest.toml"):
        assert all(required in path_sets[n] for n in names), f"{required} is not in all four walls"

    def resolve(token: str, row_tokens: list[str]) -> tuple[str, str]:
        if "*" in token:
            return "glob", token.split("*")[0]
        candidates = [token]
        for other in row_tokens:
            if "/" in other and other != token:
                candidates.append(str(Path(other).parent / token))
        candidates.extend([f"scripts/{token}", f"harness/core/{token}"])
        for cand in candidates:
            if cand in all_paths:
                return "path", cand
        return "path", token

    def is_file_token(token: str) -> bool:
        if "*" in token or token == "Makefile":
            return True
        return Path(token).suffix in (".py", ".toml", ".json", ".jsonl", ".md", ".yaml", ".yml")

    table = _table(text, "| File a P4 change would touch | sab | parameter | scen | parity |")
    assert len(table) >= 10, "§6's wall-input matrix is gone or truncated"
    for cells in table:
        row_tokens = [token for token in re.findall(r"`([^`]+)`", cells[0]) if is_file_token(token)]
        assert row_tokens, f"§6's wall-input matrix row has no file: {cells[0]!r}"
        claimed = [n for n, mark in zip(names, cells[1:], strict=True) if "●" in mark]
        for token in row_tokens:
            kind, val = resolve(token, row_tokens)
            if kind == "glob":
                actual = [n for n in names if any(p.startswith(val) for p in path_sets[n])]
            else:
                actual = [n for n in names if val in path_sets[n]]
            assert actual == claimed, (
                f"§6's wall-input matrix marks {token!r} as {claimed}; census says {actual}"
            )
    also = text[text.index("Also in wall inputs") : text.index("**The trap")]
    for segment in also.split(":", 1)[1].split(";"):
        files = re.findall(r"`([^`]+)`", segment)
        rhs = segment.split("→", 1)[1]
        claimed = [n for n in names if n in rhs]
        for mod in files:
            actual = [n for n in names if mod in path_sets[n]]
            assert actual == claimed, (
                f"§6's Also-in-wall-inputs line puts {mod!r} in {claimed}; census says {actual}"
            )
    trap = text[text.index("**The trap") :]
    toml_lines = (ROOT / "harness" / "selftest.toml").read_text(encoding="utf-8").splitlines()
    assert toml_lines[114].strip() == 'entry = "scripts/tip_audit.py"'
    assert toml_lines[661].strip() == 'entry = "scripts/tip_stamps.py"'
    assert "(lines 115, 662; all four walls)" in trap
    assert all("harness/selftest.toml" in path_sets[n] for n in names)
    trap_tokens = set(re.findall(r"`([^`]+)`", trap))
    assert {
        "scripts/tip_audit.py",
        "tip_inputs.py",
        "tip_stamps.py",
        "tip_stamps.json",
    } <= trap_tokens, "§6's trap no longer names the scripts that are in no wall input set"
    assert re.search(
        r"\*\*not\*\* `scripts/tip_audit\.py`,\s+`tip_inputs\.py`, `tip_stamps\.py` or "
        r"`tip_stamps\.json`, which are in \*\*none\*\* of the four input\s+sets today",
        trap,
    ), "§6's trap no longer states the four scripts are in no wall input set"
    assert re.search(
        r"`parity`'s command includes\s+`harness/tests/test_selftest\.py` "
        r"\(the registry agreement\)\s+"
        r"and its declared inputs include\s+`explain_gates\.py`, `explain_provenance\.py`, "
        r"`explain_non_gates\.py`",
        trap,
    ), "§6's trap no longer states what parity watches"
    assert re.search(
        r"adding the `view` target\s+to the Makefile stales \*\*all four\*\* walls", trap
    ), "§6's trap no longer states that the Makefile target stales all four walls"
    assert re.search(r"changing `report_facts\.py` stales none of them", trap)
    for mod in (
        "scripts/tip_audit.py",
        "scripts/tip_inputs.py",
        "scripts/tip_stamps.py",
        "scripts/tip_stamps.json",
    ):
        actual = [n for n in names if mod in path_sets[n]]
        assert actual == [], f"§6's trap says {mod} is in no wall input set; census says {actual}"
    parity = walls["parity"]
    assert "harness/tests/test_selftest.py" in parity["command"]
    assert "harness/tests/test_selftest.py" in trap
    for mod in (
        "scripts/explain_gates.py",
        "scripts/explain_provenance.py",
        "scripts/explain_non_gates.py",
    ):
        assert Path(mod).name in trap, f"§6's trap no longer names parity's declared input {mod}"
        assert mod in parity["declared"], f"parity's declared inputs lost {mod}"
        assert mod in parity["path_list"]


def test_the_doc_restates_the_counts_it_pins() -> None:
    data = _census()
    text = _doc()
    counts = data["counts"]
    base = data["byte_baselines"]
    printer_views = sorted(
        _stem(c["module"])
        for c in data["orphans"]
        if c["cls"] == "view" and c["found_by"] == "printer"
    )
    assert len(printer_views) == 6
    phrase = r",\s+".join(
        f"`{name}`" for name in ("reds", "reviews", "claims", "lanes", "reachable", "toolbelt_card")
    )
    assert re.search(rf"6 views \({phrase}\) are found by the printer leg", text)
    assert printer_views == ["claims", "lanes", "reachable", "reds", "reviews", "toolbelt_card"]
    assert f"**{counts['one_off']} one-offs** keep their own" in text
    assert f"The **{counts['different']} different** modules are untouched" in text
    assert f"explain's today is {base['explain brief']} B" in text
    assert (
        f"selftest's is {base['selftest brief']['min']}\u2013{base['selftest brief']['max']} B"
        in text
    )
    assert re.search(rf"{data['flags']['json']} `--json` flags, no\s+`--brief`", text)
    assert "2 default-page parser sites in 2 files" in text
    assert (
        f"explain brief {base['explain brief']} B + `--map` {_space(base['explain map'])} B" in text
    )
    assert f"tip-audit {base['tip-audit']} B" in text
    assert re.search(r"\*\*Four\*\* are stored.*\*\*Two\*\* path-printing", text, re.S)


def test_the_header_names_the_sha_the_numbers_were_measured_at() -> None:
    text = _doc()
    header = re.search(r"^Measured at `([0-9a-f]{7,40})`", text, re.M)
    assert header, "the doc header must name the sha the numbers were measured at"
    sha = header.group(1)
    assert _git("cat-file", "-t", sha) == "commit", f"header sha {sha} is not a commit here"
    lane = "lane/projection-design"
    branch = lane if _git("branch", "--list", lane) else "HEAD"
    tip = _git("rev-parse", "--verify", f"{branch}^{{commit}}")
    base = _git("merge-base", branch, "origin/land/final5")  # CI has no local land branch
    if base == tip or branch == "HEAD":  # landed, or no lane branch: read the merge off land
        merges = _git("log", "--merges", "--format=%P\t%s", "origin/land/final5").splitlines()
        named = rf"(?<![A-Za-z0-9_-]){re.escape(lane)}(?![A-Za-z0-9_-])"
        # exact parent first (tip is P2, or P1 swapped), then the lane named at a word edge
        p = next((q for q in map(str.split, reversed(merges)) if tip in q[:2]), None)
        p = p or next((ps.split() for ps in merges if re.search(named, ps)), None)
        base = _git("merge-base", *p[:2]) if p else None
        base = base or (_git("merge-base", sha, "HEAD") if not merges else f"no merge of {lane}")
    assert _git("rev-parse", "--verify", f"{sha}^{{commit}}") == base, f"fork {base} (header {sha})"
    assert "52c5eb8ff" not in text, "the doc still quotes the old measurement sha"
    pat = r"(?:(?:Measured|measured)\s+at|clean|(?<![A-Za-z])at)\s+`([0-9a-f]{7,40})`"
    mentions = set(re.findall(pat, text))
    assert mentions, "the doc has no measurement-sha mention besides the header"
    assert mentions == {sha}, f"measurement-sha mentions disagree with the header {sha}: {mentions}"
    assert f"rest are measured at `{sha}`" in text
    assert f"input sets at `{sha}`" in text
    assert f"wall_inputs` at `{sha}`" in text
