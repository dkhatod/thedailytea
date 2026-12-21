"""Re-quote the projection design doc's census numbers and `view.py`'s census baselines.

`evidence/projection/census.py` owns the numbers; `scripts/tests/test_projection_census.py` and
`scripts/tests/test_view.py` own the quotes. Every census-derived row, sum and baseline those
tests read out of `docs/projection-layer-design.md` and `scripts/view.py` is rewritten here from
`evidence/projection/census.json`, so a moved census re-quotes the paragraph instead of turning
the suite red in a train:

    uv run python scripts/projection_quotes.py --check   # exit 1 and name what drifted
    uv run python scripts/projection_quotes.py --write   # rewrite the doc and the view pins

The document's hand-written prose, its header sha and the non-census page baselines are left
alone. **It refuses rather than blanks:** a table, row or phrase it cannot parse is named, exit 2
and no file is written. Exit: 0 green/unchanged · 1 drift in `--check` · 2 refused.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from projection_doc import (  # noqa: E402  # pyrefly: ignore[missing-import]
    E2,
    E3,
    FOLD_ROWS,
    TIMES,
    Rewrite,
    also_line,
    lead,
    load_census,
    range_text,
    rewrite_view,
    section3,
    section4_rows,
    space,
    split_cells,
    wall_matrix,
)

CENSUS = "evidence/projection/census.json"
DOC = "docs/projection-layer-design.md"
VIEW = "scripts/view.py"
OPS = "scripts/ops.py"


def _doc_rewrites(rw: Rewrite, data: dict[str, Any], root: Path) -> None:
    counts = data["counts"]
    base = data["byte_baselines"]
    cat = data["explain_catalogue"]
    flags = data["flags"]
    consumers = data["consumers"]
    split = data["line_split"]
    fold = split["fold"]
    walls = data["wall_inputs"]
    orphans = data["orphans"]
    views = counts["views"]
    orphan_n = counts["orphans"]
    reports = views + counts["one_off"]
    shares = {
        "view": views / orphan_n * 100,
        "one_off": counts["one_off"] / orphan_n * 100,
        "different": counts["different"] / orphan_n * 100,
    }
    printer_views = sorted(
        o["module"] for o in orphans if o["cls"] == "view" and o["found_by"] == "printer"
    )
    # §1 — the population line, the class table, the falsifier shares and the §3 heading.
    rw.sub(
        "§1 population",
        r"\*\*The universe today: (\d+) modules\*\* = (\d+) tool modules \((\d+) page tools\) "
        r"\+ \*\*(\d+) page-orphans\*\* \((\d+)\s+renderer-name \+ (\d+)\s+printer\)",
        lambda m: (
            f"**The universe today: {counts['universe']} modules** = {counts['tool_modules']} "
            f"tool modules ({counts['page_tools']} page tools) + **{counts['orphans']} "
            f"page-orphans** ({counts['found_by']['renderer']}\n"
            f"renderer-name + {counts['found_by']['printer']} printer)"
        ),
    )
    rw.sub(
        "§1 view row",
        r"^\| \*\*view\*\* \| \*\*\d+\*\* \| \*\*[\d.]+ %\*\* \|$",
        f"| **view** | **{counts['views']}** | **{shares['view']:.1f} %** |",
    )
    rw.sub(
        "§1 one-off row",
        r"^\| one-off \| \d+ \| [\d.]+ % \|$",
        f"| one-off | {counts['one_off']} | {shares['one_off']:.1f} % |",
    )
    rw.sub(
        "§1 different row",
        r"^\| different \| \d+ \| [\d.]+ % \|$",
        f"| different | {counts['different']} | {shares['different']:.1f} % |",
    )
    rw.sub(
        "§1 orphans row",
        r"^\| \*\*page-orphans\*\* \| \*\*\d+\*\* \| 100 % \|$",
        f"| **page-orphans** | **{counts['orphans']}** | 100 % |",
    )
    rw.sub(
        "§1 tools row",
        r"^\| tool modules \(\d+ tools\) \| \d+ \| " + E3 + r" \|$",
        f"| tool modules ({counts['page_tools']} tools) | {counts['tool_modules']} | {E3} |",
    )
    rw.sub(
        "§1 falsifier share",
        r"\d+ of \d+ = [\d.]+ %",
        f"{views} of {orphan_n} = {shares['view']:.1f} %",
    )
    rw.sub(
        "§1 reader-report share",
        r"views are \d+/\d+ = [\d.]+ %",
        f"views are {views}/{reports} = {views / reports * 100:.1f} %",
    )
    rw.sub(
        "§3 heading",
        r"^## 3\. The \d+ page-orphans",
        f"## 3. The {orphan_n} page-orphans",
    )
    # §2 — catalogue, flags, tool rows and baseline table.
    rw.sub(
        "§2 catalogue",
        r"catalogue: \d+ gates, \d+ targets, \d+ with an entry, \d+ aliases, "
        r"\*\*\d+ declared non-gate\*\*, \d+ unclassified",
        f"catalogue: {cat['gates']} gates, {cat['targets']} targets, {cat['with_entry']} with "
        f"an entry, {cat['aliases']} aliases, **{cat['non_gate']} declared non-gate**, "
        f"{cat['unclassified']} unclassified",
    )
    rw.sub(
        "§2 json flags",
        r"\*\*\d+\*\*(\s+)scripts/harness modules",
        lambda m: f"**{flags['json']}**{m.group(1)}scripts/harness modules",
    )
    rw.sub(
        "§2 brief flags",
        r"A `--brief` flag exists in \*\*\d+\*\*(\s+)module",
        lambda m: f"A `--brief` flag exists in **{flags['brief']}**{m.group(1)}module",
    )
    rw.line(
        "§2 explain row",
        "| **explain** |",
        r"\d[\d ]* B default / \d[\d ]* B map / \d[\d ]* B one gate",
        f"{space(base['explain brief'])} B default / {space(base['explain map'])} B map / "
        f"{space(base['explain one gate'])} B one gate",
    )
    rw.line(
        "§2 selftest row",
        "| **selftest** |",
        r"brief \d[\d ]*" + E2 + r"\d[\d ]* B / `--full` \d[\d ]*" + E2 + r"\d[\d ]* B",
        f"brief {range_text(base['selftest brief'])} B / "
        f"`--full` {range_text(base['selftest full'])} B",
    )
    rw.line(
        "§2 tip-audit row",
        "| **tip-audit** |",
        r"\d+ checks",
        f"{base['tip-audit checks']} checks",
    )
    rw.line(
        "§2 tip-audit row bytes",
        "| **tip-audit** |",
        r"\d[\d ]* B \(measured\)",
        f"{space(base['tip-audit'])} B (measured)",
    )
    rw.line(
        "§2 scorecard row",
        "| **scorecard** |",
        r"`--json` \d[\d ]*" + E2 + r"\d[\d ]* B",
        f"`--json` {range_text(base['scorecard json'])} B",
    )
    rw.line(
        "§2 explain baseline",
        "| explain brief / `--map` |",
        r"\d[\d ]* B / \d[\d ]* B",
        f"{space(base['explain brief'])} B / {space(base['explain map'])} B",
    )
    rw.line(
        "§2 explain baseline note",
        "| explain brief / `--map` |",
        r"one gate \(`sabotage`\) \d[\d ]* B",
        f"one gate (`sabotage`) {space(base['explain one gate'])} B",
    )
    rw.line(
        "§2 selftest baseline",
        "| selftest brief / `--full` |",
        r"\d[\d ]*" + E2 + r"\d[\d ]* B / \d[\d ]*" + E2 + r"\d[\d ]* B",
        f"{range_text(base['selftest brief'])} B / {range_text(base['selftest full'])} B",
    )
    rw.row(
        "§2 tip-audit baseline",
        r"^\| tip-audit \| \d[\d ]* B \|",
        r"\d[\d ]* B",
        f"{space(base['tip-audit'])} B",
    )
    rw.line(
        "§2 scorecard baseline",
        "| scorecard `--json` |",
        r"\d[\d ]*" + E2 + r"\d[\d ]* B",
        f"{range_text(base['scorecard json'])} B",
    )
    rw.line(
        "§2 quick baseline",
        "| quick |",
        r"\d[\d ]*" + E2 + r"\d[\d ]* B",
        f"{range_text(base['quick'])} B",
    )
    for label, prefix, key in (
        ("taxonomy baseline", "| test-taxonomy `--report` |", "test-taxonomy report"),
        ("value_report baseline", "| value_report |", "value-report refusal"),
    ):
        entry = base[key]
        rw.line(
            label,
            prefix,
            r"\d[\d ]* B \+ \d+ " + TIMES + r" repo path",
            f"{space(entry['fixed'])} B + {entry['path_factor']} {TIMES} repo path",
        )
        examples = ", ".join(
            f"{space(entry['fixed'] + entry['path_factor'] * n)} B at "
            + ("a 19-char path" if n == 19 else "23 chars")
            for n in (19, 23)
        )
        rw.line(
            label + " examples",
            prefix,
            r"\d[\d ]* B at a 19-char path, \d[\d ]* B at 23 chars",
            examples,
        )
    tax = base["test-taxonomy report"]
    tax19, tax23 = (space(tax["fixed"] + tax["path_factor"] * n) for n in (19, 23))

    def tax_examples(m: re.Match[str]) -> str:
        return (
            f"{m.group(1)}{space(tax['fixed'])} B + {tax['path_factor']} {TIMES} repo path "
            f"({tax19} B at a 19-char{m.group(2)}path, {tax23} B at 23)"
        )

    rw.sub(
        "§7 taxonomy examples",
        r"(`test-taxonomy --report` )\d[\d ]* B \+ \d+ "
        + TIMES
        + r" repo path \(\d[\d ]* B at a 19-char(\s+)path, \d[\d ]* B at 23\)",
        tax_examples,
    )
    val = base["value-report refusal"]
    val19, val23 = (space(val["fixed"] + val["path_factor"] * n) for n in (19, 23))

    def val_examples(m: re.Match[str]) -> str:
        return (
            f"{m.group(1)}{space(val['fixed'])} B + {val['path_factor']} {TIMES} repo path "
            f"({val19} B at 19 chars,{m.group(2)}{val23} B at 23)"
        )

    rw.sub(
        "§7 value_report examples",
        r"(`test_value --report` refusal )\d[\d ]* B \+ \d+ "
        + TIMES
        + r" repo path \(\d[\d ]* B at 19 chars,(\s+)\d[\d ]* B at 23\)",
        val_examples,
    )
    # §3 — the three orphan subsections, regenerated whole.
    start = rw.text.find("### named views")
    end = rw.text.find("## 4.")
    if start < 0 or end < 0 or end < start:
        rw.misses.append("doc: §3: `### named views` or `## 4.` marker is gone")
    else:
        rw.text = rw.text[:start] + section3(orphans) + "\n" + rw.text[end:]
    # §4 — heading, intro and the view table rows.
    rw.sub(
        "§4 heading",
        r"^## 4\. The named views they really are \(\d+\)",
        f"## 4. The named views they really are ({data['view_groups']['count']})",
    )
    rw.sub(
        "§4 intro",
        r"The \d+ view-orphans and \d+ tools fall into \*\*\d+ named views\*\*",
        f"The {counts['views']} view-orphans and {counts['page_tools']} tools fall into "
        f"**{data['view_groups']['count']} named views**",
    )
    header = "| View | Reads | Modules (orphans + tool) | Folded |"
    rows = section4_rows(data, rw.text, rw.misses)
    if rows:
        pos = rw.text.find(header)
        block = rw.text[pos:].split("\n\n", 1)[0]
        rw.text = rw.text[:pos] + "\n".join(rows) + rw.text[pos + len(block) :]
    # §6 — consumer rows and sum, line-split rows, fold rows, not-bought sums, wall inputs.
    keys = ("total", "code", "docs", "tests", "records")
    for tool in ("explain", "selftest", "tip-audit", "scorecard"):
        values = [consumers[tool][k] for k in keys]
        rw.sub(
            f"§6 {tool} consumer row",
            rf"^\| {tool} \| \d+ \| \d+ \| \d+ \| \d+ \| \d+ \|",
            f"| {tool} | " + " | ".join(str(v) for v in values) + " |",
        )
    for tool in ("tip-audit", "scorecard"):
        rw.row(
            f"§6 {tool} test files",
            rf"^\| {tool} \| \d+ \| \d+ \| \d+ \| \d+ \| \d+ \|",
            r"\d+ test files",
            f"{len(consumers[tool]['test_files'])} test files",
        )
    totals = [consumers[t]["total"] for t in ("explain", "selftest", "tip-audit", "scorecard")]
    rw.sub(
        "§6 consumer sum",
        r"\d+ \+ \d+ \+ \d+ \+ \d+ = \d+ file mentions",
        f"{' + '.join(str(t) for t in totals)} = {sum(totals)} file mentions",
    )
    lines = rw.text.split("\n")
    kinds = {
        c["module"]: ("tool" if c["tool"] else c["cls"]) for c in orphans + data["tool_modules"]
    }
    ops_tree = ast.parse((root / OPS).read_text(encoding="utf-8"))
    imported_nodes = [
        node
        for node in ast.walk(ops_tree)
        if isinstance(node, ast.ImportFrom) and node.module == "ops_page"
    ]
    imported = {alias.name for node in imported_nodes for alias in node.names}
    ops_split = next(r for r in split["modules"] if r["module"] == "scripts/ops_page.py")
    spans = {k: int(v) for k, v in ops_split["logic_spans"].items()}
    kept_names = [fn for fn in spans if fn in imported]
    kept = sum(spans[fn] for fn in kept_names)
    rest = sum(spans.values()) - kept
    import_line = min((n.lineno for n in imported_nodes), default=0)

    def cell_numbers(cell: str, values: list[int]) -> str:
        parts = cell.split("|")
        for idx, value in zip((1, 2, 3, 4), values, strict=True):
            if idx < len(parts):
                parts[idx] = lead(parts[idx], value)
        return "|".join(parts)

    section = lines.index(
        next(line for line in lines if line.startswith("### Deletion list the layer buys"))
    )
    for row in split["modules"]:
        mod = row["module"]
        prefix = f"| `{mod}` |"
        hits = [i for i, line in enumerate(lines) if i > section and line.startswith(prefix)]
        if len(hits) != 1:
            rw.misses.append(f"doc: §6 line-split row for {mod}: expected one row, got {len(hits)}")
            continue
        line = lines[hits[0]]
        parts = split_cells(line)
        if len(parts) < 8:
            rw.misses.append(f"doc: §6 line-split row for {mod}: not seven cells")
            continue
        for idx, key in ((2, "total"), (3, "render"), (4, "logic"), (5, "overhead")):
            if not re.match(r"\s*\d", parts[idx]):
                rw.misses.append(f"doc: §6 line-split row for {mod}: no count in cell {idx}")
                continue
            parts[idx] = lead(parts[idx], row[key])
        logic_cell = parts[4]
        row_spans = {k: int(v) for k, v in row.get("logic_spans", {}).items()}
        if "`" in logic_cell:

            def fix_span(match: re.Match[str], spans=row_spans, module=mod) -> str:
                name = match.group(1)
                if name not in spans:
                    rw.misses.append(f"doc: §6 {module} logic: `{name}` is not a census logic span")
                    return match.group(0)
                return f"`{name}` {spans[name]}"

            parts[4] = re.sub(r"`([A-Za-z_]\w*)` (\d+)", fix_span, logic_cell)
        expected_kind = kinds.get(mod, "")
        kind_match = re.match(
            r"^(\s*)\*{0,2}(tool|view|one-off|different)\*{0,2}(\s+.*)?$", parts[6]
        )
        if not kind_match or not expected_kind:
            rw.misses.append(f"doc: §6 line-split row for {mod}: class cell has no kind")
        else:
            bold = "" if expected_kind == "tool" else "**"
            tail = kind_match.group(3) or ""
            parts[6] = f"{kind_match.group(1)}{bold}{expected_kind}{bold}{tail}"
        if mod == "scripts/ops_page.py":
            names = ", ".join(f"`{fn}`" for fn in kept_names)
            new_buys, count = re.subn(
                r"\*\*\d+ of the \d+ logic lines\*\* \([^)]*\)",
                f"**{kept} of the {sum(spans.values())} logic lines** ({names})",
                parts[7],
            )
            if count == 0:
                rw.misses.append("doc: §6 ops_page row: logic-lines breakdown is gone")
            parts[7] = new_buys
        lines[hits[0]] = "|".join(parts)
    rw.text = "\n".join(lines)
    # The line-split sum row.
    total = split["sum"]
    rw.sub(
        "§6 line-split sum label",
        r"^\| \*\*sum of the \d+\*\* \|",
        f"| **sum of the {len(split['modules'])}** |",
    )
    sum_prefix = f"| **sum of the {len(split['modules'])}** |"
    rw.line(
        "§6 line-split sum",
        sum_prefix,
        r"^\| \*\*sum of the \d+\*\* \| \d+ \| \d+ \| \d+ \| \d+ \|",
        f"| **sum of the {len(split['modules'])}** | {total['total']} | {total['render']} | "
        f"{total['logic']} | {total['overhead']} |",
    )
    # The fold table.
    fold_lines = rw.text.split("\n")
    phrase_index = {
        phrase: next(
            (i for i, line in enumerate(fold_lines) if phrase in line and line.startswith("|")),
            None,
        )
        for phrase in FOLD_ROWS
    }
    missing_fold = [p for p, i in phrase_index.items() if i is None]
    for phrase in missing_fold:
        rw.misses.append(f"doc: §6 fold row {phrase!r} is gone")
    if not missing_fold:

        def fix_fold(phrase: str, fixer: Any) -> None:
            idx = phrase_index[phrase]
            parts = split_cells(fold_lines[idx])
            fixer(parts)
            fold_lines[idx] = "|".join(parts)

        render_views = sum(1 for o in orphans if o["cls"] == "view" and o["found_by"] == "renderer")
        printer_n = len(printer_views)

        def views_row(parts: list[str]) -> None:
            parts[1] = re.sub(
                r"the \d+ renderer-name views", f"the {render_views} renderer-name views", parts[1]
            )
            parts[1] = re.sub(
                r"the \d+ printer-leg views", f"the {printer_n} printer-leg views", parts[1]
            )
            parts[2] = lead(parts[2], fold["views"]["modules"])
            parts[3] = lead(parts[3], fold["views"]["render"])

        fix_fold(FOLD_ROWS[0], views_row)

        def tax_row(parts: list[str]) -> None:
            parts[3] = lead(parts[3], fold["taxonomy_nonrender"])

        fix_fold(FOLD_ROWS[1], tax_row)
        brief_split = next(r for r in split["modules"] if r["module"] == "scripts/explain_brief.py")
        selftest_split = next(
            r for r in split["modules"] if r["module"] == "harness/core/selftest_page.py"
        )

        def brief_row(parts: list[str]) -> None:
            parts[1], count = re.subn(
                r"whole file \(render \d+ \+ dispatch \d+ \+ overhead \d+\)",
                f"whole file (render {brief_split['render']} + dispatch {brief_split['logic']} "
                f"+ overhead {brief_split['overhead']})",
                parts[1],
            )
            if count == 0:
                rw.misses.append("doc: §6 explain_brief fold row: breakdown is gone")
            parts[2] = " 1 "
            parts[3] = lead(parts[3], fold["explain_brief"])

        fix_fold(FOLD_ROWS[2], brief_row)

        def selftest_row(parts: list[str]) -> None:
            report_span = selftest_split["logic_spans"].get("Report")
            if report_span is not None:
                parts[1] = re.sub(r"`Report` \d+", f"`Report` {report_span}", parts[1])
            parts[2] = " 1 "
            parts[3] = lead(parts[3], fold["selftest_page_render"])

        fix_fold(FOLD_ROWS[3], selftest_row)

        def tools_row(parts: list[str]) -> None:
            renderers = fold["tool_renderers"]
            for tool, key in (
                ("explain.py", "scripts/explain.py"),
                ("tip_audit.py", "scripts/tip_audit.py"),
                ("scorecard/__init__.py", "harness/scorecard/__init__.py"),
            ):
                parts[1] = re.sub(
                    rf"`{re.escape(tool)}` \d+", f"`{tool}` {renderers[key]}", parts[1]
                )
            parts[2] = lead(parts[2], sum(1 for key in renderers if key != "sum"))
            parts[3] = lead(parts[3], renderers["sum"])

        fix_fold(FOLD_ROWS[4], tools_row)

        def total_row(parts: list[str]) -> None:
            parts[2] = re.sub(r"\d+ distinct", f"{fold['distinct']} distinct", parts[2])
            parts[3] = lead(parts[3], fold["total"])

        fix_fold(FOLD_ROWS[5], total_row)
        rw.text = "\n".join(fold_lines)
    # The not-bought paragraph and §6/§7 sums.
    rw.sub(
        "§6 one-off halves",
        r"\*\*\d+ one-off page halves\*\* \(\d+ lines total; \d+ render lines",
        f"**{fold['one_off_halves']['modules']} one-off page halves** "
        f"({fold['one_off_halves']['total']} lines total; "
        f"{fold['one_off_halves']['render']} render lines",
    )
    rw.sub(
        "§6 different renderers",
        r"\*\*\d+ different-things' renderers\*\* \(\d+ lines\)",
        f"**{fold['different_renderers']['modules']} different-things' renderers** "
        f"({fold['different_renderers']['render']} lines)",
    )
    rw.sub(
        "§6 logic lines",
        r"\*\*\d+ logic lines\*\* inside the",
        f"**{total['logic']} logic lines** inside the",
    )
    rw.sub(
        "§6 page formatting logic",
        r"\(\d+ of them page formatting",
        f"({fold['page_formatting_logic']} of them page formatting",
    )
    rw.sub(
        "§6 ops_page not-bought",
        r"`ops_page`(\s+)\d+ " + E3 + r" of which only \d+ are imported by `scripts/ops\.py:"
        r"\d+`, the other \d+",
        lambda m: (
            f"`ops_page`{m.group(1)}{sum(spans.values())} {E3} of which only {kept} are "
            f"imported by `scripts/ops.py:{import_line}`, the other {rest}"
        ),
    )
    verdict_logic = next(r for r in split["modules"] if r["module"] == "scripts/verdict_answer.py")[
        "logic"
    ]
    rw.sub(
        "§6 verdict_answer logic",
        r"and `verdict_answer` \d+ are measured logic that stays",
        f"and `verdict_answer` {verdict_logic} are measured logic that stays",
    )
    rw.sub(
        "§6 wall-input counts",
        r"(input sets at `[0-9a-f]+`: sabotage )\d+(,\s+parameter-proofs )\d+(, scenarios )\d+"
        r"(, parity )\d+( paths)",
        lambda m: "".join(
            [
                m.group(1),
                str(walls["sabotage"]["paths"]),
                m.group(2),
                str(walls["parameter-proofs"]["paths"]),
                m.group(3),
                str(walls["scenarios"]["paths"]),
                m.group(4),
                str(walls["parity"]["paths"]),
                m.group(5),
            ]
        ),
    )
    rw.text = wall_matrix(data, rw.text, rw.misses)
    rw.text = also_line(data, rw.text, rw.misses)
    # §5 and §7 — the restated counts the doc repeats for a reader who lands mid-page.
    _view_order = ["reds", "reviews", "claims", "lanes", "reachable"]
    _named_views = [stem for stem in _view_order if stem in {Path(n).stem for n in printer_views}]
    _named_views += [Path(n).stem for n in printer_views if Path(n).stem not in _named_views]
    rw.sub(
        "§1 printer-leg sentence",
        r"\d+ views \([^)]*\) are found by the printer leg",
        f"{len(printer_views)} views ({', '.join(f'`{stem}`' for stem in _named_views)}) "
        "are found by the printer leg",
    )
    rw.sub(
        "§5 one-offs",
        r"\*\*\d+ one-offs\*\* keep their own",
        f"**{counts['one_off']} one-offs** keep their own",
    )
    rw.sub(
        "§5 different",
        r"The \*\*\d+ different\*\* modules are untouched",
        f"The **{counts['different']} different** modules are untouched",
    )
    rw.sub(
        "§5 explain today",
        r"explain's today is \d[\d ]* B",
        f"explain's today is {space(base['explain brief'])} B",
    )
    rw.sub(
        "§5 selftest today",
        r"selftest's is \d[\d ]*" + E2 + r"\d[\d ]* B",
        f"selftest's is {range_text(base['selftest brief'])} B",
    )
    rw.sub(
        "§7 json flags",
        r"\d+ `--json` flags, \d+(\s+)`--brief` flag",
        lambda m: f"{flags['json']} `--json` flags, {flags['brief']}{m.group(1)}`--brief` flag",
    )
    rw.sub(
        "§7 line-split heading",
        r"the line split of the \d+ page halves \(\d+\s+render / \d+\s+logic / \d+\s+overhead\)",
        lambda m: (
            f"the line split of the {len(split['modules'])} page halves "
            f"({total['render']} render / {total['logic']} logic / {total['overhead']} overhead)"
        ),
    )
    rw.sub(
        "§7 foldable",
        r"\d[\d ]* foldable lines before byte-identity",
        f"{space(fold['total'])} foldable lines before byte-identity",
    )
    rw.sub(
        "§7 wall membership",
        r"\(\d+ of the \d+ universe modules are in a wall input set",
        f"({walls['universe_in_any']} of the {counts['universe']} universe modules are in a "
        "wall input set",
    )
    rw.sub(
        "§7 grouping",
        r"the \d+-view grouping",
        f"the {data['view_groups']['count']}-view grouping",
    )
    rw.sub(
        "§7 tip-audit bytes",
        r"Only `tip-audit` \d[\d ]* B / \d+ checks reproduces",
        f"Only `tip-audit` {space(base['tip-audit'])} B / {base['tip-audit checks']} checks "
        "reproduces",
    )
    rw.sub(
        "§8 census view",
        r"`census` \(explain brief \d[\d ]* B \+ `--map` \d[\d ]* B\)",
        f"`census` (explain brief {space(base['explain brief'])} B + "
        f"`--map` {space(base['explain map'])} B)",
    )
    rw.sub(
        "§8 walls view",
        r"`walls` \(tip-audit \d[\d ]* B\)",
        f"`walls` (tip-audit {space(base['tip-audit'])} B)",
    )
    rw.sub(
        "§7 population",
        r"population \d+ = \d+ tool modules \+ \d+ orphans \(\d+ renderer \+ \d+ printer\);"
        r"\s+classes \d+ view / \d+ one-off / \d+ different",
        f"population {counts['universe']} = {counts['tool_modules']} tool modules + "
        f"{counts['orphans']} orphans ({counts['found_by']['renderer']} renderer + "
        f"{counts['found_by']['printer']} printer);\n  classes {counts['views']} view / "
        f"{counts['one_off']} one-off / {counts['different']} different",
    )


def rewrite_doc(text: str, data: dict[str, Any], root: Path) -> tuple[str, list[str]]:
    """The rewritten document and the labels it could not parse (empty means clean)."""
    rw = Rewrite(text)
    _doc_rewrites(rw, data, root)
    return rw.text, rw.misses


def run(root: Path, write: bool) -> int:
    """Check or rewrite the doc and the view pins; return 0 green/unchanged, 1 drift, 2 refused."""
    data = load_census(root, CENSUS)
    if data is None:
        return 2
    changes: dict[str, tuple[str, str, list[str]]] = {}
    for rel, make in (
        (DOC, lambda text: rewrite_doc(text, data, root)),
        (VIEW, lambda text: rewrite_view(text, data["byte_baselines"])),
    ):
        path = root / rel
        try:
            before = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"projection-quotes: REFUSED — cannot read {rel}: {exc}", file=sys.stderr)
            return 2
        after, misses = make(before)
        changes[rel] = (before, after, misses)
    misses = [miss for _, _, found in changes.values() for miss in found]
    if misses:
        for miss in misses:
            print(f"projection-quotes: REFUSED — {miss}", file=sys.stderr)
        return 2
    drifted = [rel for rel, (before, after, _) in changes.items() if before != after]
    if not drifted:
        print(f"projection-quotes: {DOC} and {VIEW} pins match {CENSUS}")
        return 0
    if not write:
        for rel in drifted:
            print(f"projection-quotes: {rel} drifted from {CENSUS} — run --write")
        return 1
    for rel in drifted:
        (root / rel).write_text(changes[rel][1], encoding="utf-8")
    print(f"projection-quotes: rewrote {', '.join(drifted)} from {CENSUS}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="exit 1 and name what drifted")
    mode.add_argument("--write", action="store_true", help="rewrite the doc and the view pins")
    args = parser.parse_args(argv)
    return run(ROOT, write=args.write)


if __name__ == "__main__":
    raise SystemExit(main())
