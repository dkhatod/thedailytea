"""`projection_quotes.py`: the census re-quoter rewrites the doc and view pins, or refuses.

Every claim is tested on the same census-move input: a moved census rewrites every row/sum/phrase
the census quote test reads; the rewritten doc passes `test_projection_census`'s own assertions
with `CENSUS`/`DOC`/`ROOT` pointed at the scratch tree; a row or pin the writer cannot parse exits
2 and writes nothing; a second `--write` is byte-identical.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import projection_quotes as pq  # noqa: E402  # pyrefly: ignore[missing-import]

CENSUS = "evidence/projection/census.json"
DOC = "docs/projection-layer-design.md"
VIEW = "scripts/view.py"
SUPPORT = (
    "scripts/ops.py",
    "scripts/ops_page.py",
    "harness/tests/test_ops.py",
    "harness/selftest.toml",
)


def _copy(tmp_path: Path) -> Path:
    """A scratch tree with the real census, doc, view table and the files the quote test reads."""
    root = tmp_path / "root"
    for rel in (DOC, VIEW, CENSUS, *SUPPORT):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, target)
    return root


def _moved(data: dict[str, Any]) -> dict[str, Any]:
    """A self-consistent census that moved in every family the doc quotes."""
    for orphan in data["orphans"]:
        if orphan["module"] == "scripts/adoption.py":
            orphan["lines"] += 7
    base = data["byte_baselines"]
    base["explain brief"] += 2
    base["explain map"] += 138
    base["explain one gate"] += 63
    base["tip-audit"] += 5
    base["tip-audit checks"] += 1
    for key in ("selftest brief", "selftest full", "scorecard json", "quick"):
        base[key]["min"] += 1
        base[key]["max"] += 1
    base["test-taxonomy report"]["fixed"] += 4
    base["value-report refusal"]["fixed"] += 3
    data["explain_catalogue"]["gates"] += 1
    data["flags"]["json"] += 1
    consumers = data["consumers"]
    consumers["explain"]["total"] += 1
    consumers["explain"]["code"] += 1
    consumers["tip-audit"]["total"] += 1
    consumers["tip-audit"]["tests"] += 1
    consumers["tip-audit"]["test_files"].append("scripts/tests/test_probe.py")
    consumers["scorecard"]["total"] += 1
    consumers["scorecard"]["tests"] += 1
    consumers["scorecard"]["test_files"].append("scripts/tests/test_probe2.py")
    split = data["line_split"]
    brief = next(r for r in split["modules"] if r["module"] == "scripts/explain_brief.py")
    brief["total"] += 1
    brief["logic"] += 1
    split["sum"]["total"] += 1
    split["sum"]["logic"] += 1
    fold = split["fold"]
    fold["explain_brief"] += 1
    fold["total"] += 1
    fold["page_formatting_logic"] += 1
    fold["one_off_halves"]["total"] += 1
    fold["different_renderers"]["render"] += 1
    walls = data["wall_inputs"]
    walls["sabotage"]["paths"] += 2
    walls["sabotage"]["path_list"].append("scripts/new_probe.py")
    walls["universe_in_any"] += 1
    return data


def test_the_writer_is_green_on_the_committed_tree() -> None:
    assert pq.run(REPO, write=False) == 0


def test_a_moved_census_rewrites_every_family_and_a_second_write_is_identical(
    tmp_path: Path,
) -> None:
    root = _copy(tmp_path)
    data = _moved(json.loads((root / CENSUS).read_text(encoding="utf-8")))
    (root / CENSUS).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    assert pq.run(root, write=False) == 1

    assert pq.run(root, write=True) == 0
    doc = (root / DOC).read_text(encoding="utf-8")
    view = (root / VIEW).read_text(encoding="utf-8")
    counts = data["counts"]
    base = data["byte_baselines"]
    split = data["line_split"]
    fold = split["fold"]
    walls = data["wall_inputs"]
    cons = data["consumers"]
    adoption = next(o for o in data["orphans"] if o["module"] == "scripts/adoption.py")

    def space(n: int) -> str:
        return f"{n:,}".replace(",", " ")

    def rng(pair: dict[str, int]) -> str:
        return f"{space(pair['min'])}\u2013{space(pair['max'])}"

    totals = [cons[t]["total"] for t in ("explain", "selftest", "tip-audit", "scorecard")]
    needles = (
        f"| `scripts/adoption.py` | {adoption['lines']} |",
        f"{space(base['explain brief'])} B default / {space(base['explain map'])} B map / "
        f"{space(base['explain one gate'])} B one gate",
        f"catalogue: {data['explain_catalogue']['gates']} gates",
        f"brief {rng(base['selftest brief'])} B / `--full` {rng(base['selftest full'])} B",
        f"{space(base['tip-audit'])} B (measured)",
        f"{base['tip-audit checks']} checks",
        f"`--json` {rng(base['scorecard json'])} B",
        f"{space(base['explain brief'])} B / {space(base['explain map'])} B",
        f"{space(base['test-taxonomy report']['fixed'])} B + 2 \u00d7 repo path",
        f"{space(base['test-taxonomy report']['fixed'] + 2 * 19)} B at a 19-char path, "
        f"{space(base['test-taxonomy report']['fixed'] + 2 * 23)} B at 23 chars",
        f"{space(base['value-report refusal']['fixed'])} B + 1 \u00d7 repo path",
        f"{space(base['value-report refusal']['fixed'] + 19)} B at a 19-char path, "
        f"{space(base['value-report refusal']['fixed'] + 23)} B at 23 chars",
        f"{' + '.join(str(t) for t in totals)} = {sum(totals)} file mentions",
        f"| **sum of the 8** | {split['sum']['total']} | {split['sum']['render']} | "
        f"{split['sum']['logic']} | {split['sum']['overhead']} |",
        f"{space(fold['total'])} foldable lines before byte-identity",
        f"**{space(fold['total'])}**",
        f"({fold['page_formatting_logic']} of them page formatting",
        f"({fold['one_off_halves']['total']} lines total; "
        f"{fold['one_off_halves']['render']} render lines",
        f"the **{fold['different_renderers']['modules']} different-things' renderers** "
        f"({fold['different_renderers']['render']} lines)",
        f"sabotage {walls['sabotage']['paths']}",
        f"({walls['universe_in_any']} of the {counts['universe']} universe modules are in a "
        "wall input set",
    )
    for needle in needles:
        assert needle in doc, f"rewritten doc lost {needle!r}"
    assert re.search(rf"\*\*{data['flags']['json']}\*\*\s+scripts/harness modules", doc), (
        "the --json flag count did not move"
    )
    assert f"full_budget_bytes={base['explain map']}," in view
    assert f"full_budget_bytes={base['tip-audit']}," in view
    assert "full_budget_bytes=7051," in view, "a non-census budget must not move"
    assert "full_budget_bytes=504," in view

    settled = (root / DOC).read_bytes(), (root / VIEW).read_bytes()
    assert pq.run(root, write=False) == 0
    assert pq.run(root, write=True) == 0
    assert ((root / DOC).read_bytes(), (root / VIEW).read_bytes()) == settled


def test_the_rewritten_doc_passes_the_census_quote_test_on_a_moved_census(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real quote test's own assertions, pointed at the rewritten scratch tree."""
    import test_projection_census as tpc  # pyrefly: ignore[missing-import]

    root = _copy(tmp_path)
    data = _moved(json.loads((root / CENSUS).read_text(encoding="utf-8")))
    (root / CENSUS).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    assert pq.run(root, write=True) == 0
    monkeypatch.setattr(tpc, "ROOT", root)
    monkeypatch.setattr(tpc, "CENSUS", root / CENSUS)
    monkeypatch.setattr(tpc, "DOC", root / DOC)
    for check in (
        tpc.test_the_doc_quotes_the_counts_the_census_holds,
        tpc.test_the_doc_enumerates_the_orphans_the_census_holds,
        tpc.test_the_doc_groups_the_views_the_census_groups,
        tpc.test_the_doc_quotes_the_page_tools_and_baselines_the_census_holds,
        tpc.test_the_doc_quotes_the_consumer_counts_the_census_holds,
        tpc.test_the_doc_quotes_the_line_split_and_fold_the_census_holds,
        tpc.test_the_doc_quotes_the_wall_input_counts_and_matrix_the_census_holds,
        tpc.test_the_doc_restates_the_counts_it_pins,
    ):
        check()


def _without_line(text: str, pattern: str) -> str:
    kept = [line for line in text.split("\n") if not re.match(pattern, line)]
    assert len(kept) < len(text.split("\n")), f"fixture had no line matching {pattern!r}"
    return "\n".join(kept)


def _explain_map_bytes() -> int:
    data = json.loads((REPO / CENSUS).read_text(encoding="utf-8"))
    return int(data["byte_baselines"]["explain map"])


@pytest.mark.parametrize(
    ("rel", "pattern", "named"),
    [
        (DOC, r"^\| explain \| \d+ \| \d+ \| \d+ \| \d+ \| \d+ \|", "§6 explain consumer row"),
        (
            VIEW,
            rf"^\s*full_budget_bytes={_explain_map_bytes()},$",
            "no full_budget_bytes row for view 'census'",
        ),
        (DOC, r"^### named views", "§3"),
    ],
)
def test_a_row_or_pin_it_cannot_parse_is_named_and_nothing_is_written(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    rel: str,
    pattern: str,
    named: str,
) -> None:
    root = _copy(tmp_path)
    path = root / rel
    path.write_text(_without_line(path.read_text(encoding="utf-8"), pattern), encoding="utf-8")
    before = {name: (root / name).read_bytes() for name in (DOC, VIEW)}

    assert pq.run(root, write=True) == 2
    out = capsys.readouterr()
    assert named in out.err or named in out.out
    assert {name: (root / name).read_bytes() for name in (DOC, VIEW)} == before, (
        "a refused run must not blank or partially rewrite either file"
    )


def test_a_missing_or_unreadable_census_refuses_without_touching_the_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _copy(tmp_path)
    (root / CENSUS).unlink()
    before = (root / DOC).read_bytes()
    assert pq.run(root, write=True) == 2
    assert "cannot read" in capsys.readouterr().err
    assert (root / DOC).read_bytes() == before
