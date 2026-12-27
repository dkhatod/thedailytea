"""The concept index answers one question in one call: does a thing for this already exist?

ADR-0190 stage 0. The detector may land and report; it may not move a file or block a merge. So
every claim here is measured on a scratch tree (real files, real AST, no git) except the two that
must be measured on this checkout: the committed `docs/concepts.md` is not stale, and a cold build
parses only the files that can define a concept.

`ROOT` and `tracked_files` are module globals, the same seam `scripts/tests/test_check_sizes.py`
uses, so pointing them at a scratch tree makes each claim end-to-end without a git repository.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import concepts  # noqa: E402  # pyrefly: ignore[missing-import]
import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

#: One module with four kinds of top-level name: an imported class, an imported function, a
#: function nobody imports, and a private one. The docstrings carry a second sentence on purpose:
#: the purpose line is the first sentence only.
CARD = '''"""The core vocabulary."""


class Card:
    """A bordered surface holding one unit. It carries no state of its own."""

    pass


def describe(width: int) -> str:
    """Say what a card is. The second sentence is never the purpose."""
    return str(width)


def _helper() -> None:
    """Private, and imported by nobody."""


def orphan() -> None:
    """Public, exported by nobody, so not a concept yet."""
'''


def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]) -> Path:
    """Write `files` into a scratch tree and point the detector at it. No git, no cache."""
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(concepts, "ROOT", tmp_path)
    monkeypatch.setattr(concepts, "tracked_files", lambda: sorted(files))
    monkeypatch.setattr(concepts, "CACHE", tmp_path / ".cache" / "concepts.json")
    monkeypatch.setattr(concepts, "CONCEPTS_MD", tmp_path / "docs" / "concepts.md")
    monkeypatch.setattr(concepts, "CONCEPTS_JSON", tmp_path / "scripts" / "concepts.json")
    return tmp_path


def git(repo: Path, *args: str) -> None:
    """A fixture's own git call: loud on failure, because a broken fixture measures nothing."""
    done = proc.run(("git", "-c", "user.email=t@t", "-c", "user.name=t", *args), cwd=repo)
    assert done.ok, f"git {' '.join(args)} failed: {done.output}"


def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]) -> Path:
    """A real git repository pointed at as the detector's root, with `files` committed.

    Same wiring as `scratch`, minus the monkeypatched file list: the whole point of the ledger
    tests below is which list the script asks git for.
    """
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(concepts, "ROOT", tmp_path)
    monkeypatch.setattr(concepts, "CACHE", tmp_path / ".cache" / "concepts.json")
    monkeypatch.setattr(concepts, "CONCEPTS_MD", tmp_path / "docs" / "concepts.md")
    monkeypatch.setattr(concepts, "CONCEPTS_JSON", tmp_path / "scripts" / "concepts.json")
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "seed")
    return tmp_path


def by_name(found: list[concepts.Concept]) -> dict[str, concepts.Concept]:
    return {one.name: one for one in found}


# --- the python import graph -------------------------------------------------


def test_two_importers_give_two_consumers(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/card.py": CARD,
            "backend/app/one.py": "from app.core.card import Card\n",
            "backend/app/two.py": "from app.core.card import Card as C\n",
        },
    )
    found = by_name(concepts.python_concepts(concepts.survey()))

    assert found["Card"].consumers == 2, "the aliased import is a consumer too"
    assert found["Card"].path == "backend/app/core/card.py"
    assert found["Card"].symbol == "Card"
    assert found["Card"].kind == "class"


def test_a_row_names_the_consumers_it_counts(tmp_path, monkeypatch):
    """A count a reader cannot expand is why lanes still grep: the names ship with the number."""
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/card.py": CARD,
            "backend/app/one.py": "from app.core.card import Card\n",
            "backend/app/two.py": "from app.core.card import Card as C\n",
        },
    )
    row = {one.name: one for one in concepts.cached_index()}["Card"]

    assert row.consumers == 2
    assert sorted(row.consumer_files) == ["backend/app/one.py", "backend/app/two.py"]


def test_a_cache_that_counts_consumers_it_cannot_name_rebuilds(tmp_path, monkeypatch):
    """A count with no names is the defect this change fixes: an old cache must not serve one."""
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/card.py": CARD,
            "backend/app/one.py": "from app.core.card import Card\n",
        },
    )
    row = {
        "name": "Stale",
        "path": "backend/app/core/stale.py",
        "symbol": "Stale",
        "kind": "function",
        "purpose": "",
        "consumers": 3,
        "lines": 1,
        "area": "backend",
    }
    concepts.CACHE.parent.mkdir(parents=True, exist_ok=True)
    concepts.CACHE.write_text(
        json.dumps({"signature": concepts._signature(), "concepts": [row]}), encoding="utf-8"
    )

    assert [one.name for one in concepts.cached_index()] == ["Card"]


def test_an_unimported_name_is_not_a_concept(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/card.py": CARD,
            "backend/app/one.py": "from app.core.card import Card\n",
        },
    )
    names = {one.name for one in concepts.python_concepts(concepts.survey())}

    assert names == {"Card"}, "a name nobody imports is not a concept yet"


def test_purpose_is_the_first_sentence_of_the_docstring(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/card.py": CARD,
            "backend/app/one.py": "from app.core.card import Card, describe\n",
        },
    )
    found = by_name(concepts.python_concepts(concepts.survey()))

    assert found["Card"].purpose == "A bordered surface holding one unit."
    assert found["describe"].purpose == "Say what a card is."
    assert found["describe"].kind == "function"


def test_qualified_use_through_a_module_alias_is_a_consumer(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/card.py": CARD,
            "backend/app/one.py": (
                "from app.core.card import Card\n"
                "import app.core.card as card\n"
                "print(card.describe(3))\n"
            ),
        },
    )
    found = by_name(concepts.python_concepts(concepts.survey()))

    assert found["Card"].consumers == 1
    assert found["describe"].consumers == 1, "a qualified use is a consumer, not a text match"


# --- the other three kinds ------------------------------------------------------

CARD_SVELTE = """<script lang="ts">
\t/**
\t * A bordered surface holding one unit. It draws nothing else.
\t */
\tlet { tone = 'plain' } = $props();
</script>

<div class="card {tone}"><slot /></div>
"""


def test_a_component_is_named_by_its_file_and_purposed_by_its_comment(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "frontend/src/lib/ui/Card.svelte": CARD_SVELTE,
            "frontend/src/lib/settings/SourceSettingsCard.svelte": (
                "<script>\n\timport Card from '$lib/ui/Card.svelte';\n</script>\n"
            ),
            "frontend/src/lib/ui/Field.svelte": (
                '<script>\n\timport Card from "./Card.svelte";\n</script>\n'
            ),
        },
    )
    found = by_name(concepts.component_concepts(concepts.survey()))

    assert found["Card"].kind == "component"
    assert found["Card"].purpose == "A bordered surface holding one unit."
    assert found["Card"].consumers == 2, "$lib and relative imports both name the same file"
    assert found["Card"].area == "frontend/ui"
    assert found["Card"].lines > 0


def test_a_component_without_a_comment_is_still_indexed(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {"frontend/src/lib/ui/Pill.svelte": "<span><slot /></span>\n"},
    )
    found = by_name(concepts.component_concepts(concepts.survey()))

    assert found["Pill"].purpose == "", "an empty purpose is the finding, not a reason to hide it"


SQL_MODULE = '''"""Canned SQL over the lake."""

#: Every run that finished, with its size.
COMPLETE = """SELECT run_id FROM runs"""

#: One row per covered line: the expansion of a (start, end) pair.
PAIR_LINES = "pairs p, generate_series(p.line_start, p.line_end) AS g(line)"
'''


def test_a_sql_fragment_is_indexed_with_the_constant_as_its_symbol(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "tools/test_visibility/reports_sql/core.py": SQL_MODULE,
            "tools/test_visibility/reports_sql/usage.py": (
                "from .core import PAIR_LINES\n\nprint(PAIR_LINES)\n"
            ),
        },
    )
    found = by_name(concepts.sql_concepts(concepts.survey()))

    assert set(found) == {"COMPLETE", "PAIR_LINES"}
    assert found["PAIR_LINES"].kind == "sql"
    assert found["PAIR_LINES"].symbol == "PAIR_LINES"
    assert (
        found["PAIR_LINES"].purpose
        == "One row per covered line: the expansion of a (start, end) pair."
    )
    assert found["PAIR_LINES"].consumers == 1


SPEC_MODULE = '''"""Canned reports."""

from ._spec import ReportSpec

REPORTS: dict[str, ReportSpec] = {
    "slow": ReportSpec(
        "Slowest tests (p95)",
        "p95 total_ms per test over the last N runs. Worst first.",
        "SELECT 1",
        ("test", "p95"),
    ),
    "flakes": ReportSpec(
        "Flaky tests", "Tests that both passed and failed.", "SELECT 2", ("test",)
    ),
}
'''


def test_a_named_report_spec_is_indexed_by_its_name_and_its_own_description(tmp_path, monkeypatch):
    scratch(
        tmp_path,
        monkeypatch,
        {
            "tools/test_visibility/reports_sql/core.py": SPEC_MODULE,
            "tools/test_visibility/reports_sql/routes.py": 'print("slow")\n',
        },
    )
    found = by_name(concepts.spec_concepts(concepts.survey()))

    assert set(found) == {"slow", "flakes"}
    assert found["slow"].kind == "spec"
    assert found["slow"].symbol == "REPORTS", "the dict is what a citation can check, not the key"
    assert found["slow"].purpose == "p95 total_ms per test over the last N runs."
    assert found["slow"].consumers == 1, "a spec is looked up by name, so the name is the edge"


# --- the ledger ----------------------------------------------------------------

LEDGER = {
    "backend/app/core/card.py": (
        '"""Cards."""\n\n\nclass Card:\n    """A bordered surface holding one unit."""\n\n'
        '    pass\n\n\nclass Style:\n    """The style contract. Many fields."""\n\n    pass\n'
    ),
    "backend/app/core/one.py": "from app.core.card import Card, Style\n",
    "backend/app/core/two.py": "from app.core.card import Card, Style\n",
    "backend/app/core/three.py": "from app.core.card import Style\n",
    "frontend/src/lib/ui/Pill.svelte": (
        "<script>\n\t/**\n\t * A small status word. Presentational only.\n\t */\n</script>\n"
    ),
    "frontend/src/lib/reader/A.svelte": (
        '<script>\n\timport Pill from "$lib/ui/Pill.svelte";\n</script>\n'
    ),
    "frontend/src/lib/reader/B.svelte": (
        '<script>\n\timport Pill from "$lib/ui/Pill.svelte";\n</script>\n'
    ),
    "frontend/src/lib/reader/Widget.svelte": (
        '<script>\n\timport Pill from "$lib/ui/Pill.svelte";\n</script>\n'
    ),
}

#: One more importer of `Card`, for the test that makes a written ledger stale by measuring one
#: consumer further: a count moving is a render moving, without touching a file the first pass read.
LEDGER_IMPORTER = "from app.core.card import Card\n"


def test_the_ledger_holds_only_shared_concepts_grouped_by_area_and_ordered_by_use(
    tmp_path, monkeypatch
):
    scratch(tmp_path, monkeypatch, LEDGER)
    data = json.loads(concepts.render_data(concepts.index()))
    names = [row["name"] for row in data["concepts"]]
    assert {"Card", "Style", "Pill"} <= set(names), "shared concepts are rows"
    assert "Widget" not in names, "one consumer stays inline; the ledger does not promote it"
    areas = [row["area"] for row in data["concepts"]]
    assert areas == sorted(areas), "areas are alphabetical"
    backend = [row["name"] for row in data["concepts"] if row["area"] == "backend/core"]
    assert backend.index("Style") < backend.index("Card"), "most-used first inside an area"
    assert data["counts"] == {"shared": 3, "inline": 3, "total": 6}


def _ledger_freshness(code: int, detail: str, *, integration: bool) -> tuple[str, str]:
    """Integration/wave grades exact ledger bytes; source defers the stale owned ledger."""
    if code == 0:
        return "fresh", detail
    if code == 1:
        if integration:
            return "stale", detail
        deferred = (
            "DEFERRED/UNKNOWN: concepts ledger is integration/wave-owned; integration/wave must run"
            " `make concepts ARGS=--write` at the clean tip"
        )
        return "deferred", f"{deferred}: {detail}"
    return "blocked", detail


def test_the_committed_ledger_is_not_stale(record_property, capsys):
    assert concepts.CONCEPTS_JSON.is_file(), "scripts/concepts.json missing: run `make concepts`"
    assert concepts.CONCEPTS_MD.is_file(), "docs/concepts.md missing: run `make concepts`"
    data = json.loads(concepts.CONCEPTS_JSON.read_text(encoding="utf-8"))
    assert any(row["name"] == "ItemFacts" for row in data["concepts"]), "most-used class absent"
    doc = concepts.CONCEPTS_MD.read_text(encoding="utf-8")
    assert len(doc.encode("utf-8")) <= 2048, "docs/concepts.md is a <= 2 KB index, not the ledger"
    assert "scripts/concepts.json" in doc and "ARGS=--write" in doc and "barrel" in doc
    code = concepts.main(["--check"])
    detail = capsys.readouterr().out.strip()
    state, rendered = _ledger_freshness(code, detail, integration=derive_gate.integration_mode())
    if state == "deferred":
        record_property(
            "concepts_ledger_freshness", "DEFERRED/UNKNOWN:deferred_to_integration_wave"
        )
        print(rendered)
        assert code == 1, detail
        return
    assert code == 0, f"concepts ledger is stale: {detail}"


def test_source_mode_defers_stale_concepts_ledger_as_unknown() -> None:
    stale = (
        "scripts/concepts.json is stale — run `make concepts ARGS=--write` and commit the result"
    )
    state, detail = _ledger_freshness(1, stale, integration=False)
    assert state == "deferred"
    assert "DEFERRED/UNKNOWN" in detail and "integration/wave" in detail
    assert "is stale" in detail and "matches the tree" not in detail
    fresh = _ledger_freshness(0, "the ledger matches the tree", integration=False)
    assert fresh == ("fresh", "the ledger matches the tree")
    assert _ledger_freshness(2, "refused", integration=False)[0] == "blocked"


def test_integration_mode_keeps_exact_concepts_ledger_freshness() -> None:
    stale = (
        "scripts/concepts.json is stale — run `make concepts ARGS=--write` and commit the result"
    )
    assert _ledger_freshness(1, stale, integration=True) == ("stale", stale)
    assert _ledger_freshness(0, "matches", integration=True) == ("fresh", "matches")
    assert _ledger_freshness(2, "refused", integration=True) == ("blocked", "refused")


def test_check_reports_stale_when_a_concept_is_added(tmp_path, monkeypatch):
    scratch(tmp_path, monkeypatch, LEDGER)
    # The contract changed on 14 Dec: the bare command CHECKS and never writes, because the old
    # default regenerated a tracked file and destroyed another lane's uncommitted ledger -- twice.
    assert concepts.main([]) == 1, "a missing ledger is stale, and the bare form must not write one"
    assert concepts.main(["--write"]) == 0, "the explicit write creates the ledger"

    stranger = "frontend/src/lib/ui/Stray.svelte"
    (tmp_path / stranger).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / stranger).write_text(
        "<script>\n\t/**\n\t * An unrecorded component.\n\t */\n</script>\n"
    )
    for importer in ("frontend/src/lib/reader/A.svelte", "frontend/src/lib/reader/B.svelte"):
        path = tmp_path / importer
        path.write_text(
            '<script>\n\timport Pill from "$lib/ui/Pill.svelte";\n'
            '\timport Stray from "$lib/ui/Stray.svelte";\n</script>\n'
        )
    monkeypatch.setattr(concepts, "tracked_files", lambda: sorted({*LEDGER, stranger}))

    assert concepts.main(["--check"]) == 1, "a file the ledger has not seen makes it stale"


def test_the_way_out_of_a_stale_ledger_names_the_form_that_writes(tmp_path, monkeypatch, capsys):
    """The fix-it line must be a way out, not a loop. `--check` is the default, so advising the
    bare command sends the reader back to the command that just failed: two lanes walked that
    circle because the advice and the catalogue row both said the bare form writes."""
    scratch(tmp_path, monkeypatch, LEDGER)
    assert concepts.main([]) == 1, "no ledger yet, and the bare form only checks"
    missing = capsys.readouterr().out
    assert "ARGS=--write" in missing, (
        f"the missing-ledger line does not say how to write: {missing!r}"
    )

    assert concepts.main(["--write"]) == 0
    capsys.readouterr()
    one_more_consumer = "backend/app/core/four.py"
    scratch(tmp_path, monkeypatch, {**LEDGER, one_more_consumer: LEDGER_IMPORTER})

    assert concepts.main(["--check"]) == 1, "a consumer the ledger has not counted makes it stale"
    stale = capsys.readouterr().out
    assert "stale" in stale and "ARGS=--write" in stale, (
        f"the stale line advises a form that cannot fix it: {stale!r}"
    )


def test_a_neighbours_staged_file_is_not_this_revisions_ledger(tmp_path, monkeypatch):
    """The gate measures the revision, so another lane's staging cannot move it.

    Measured on 14 Dec in the shared checkout: `git ls-files` lists staged-but-uncommitted files,
    so `--check` read a neighbour's five new quote names as this tree's contents and `--write`
    would have put their rows in a commit. Here the foreign concept is staged and never committed:
    the check stays green, and the working index is reachable only through `--worktree`.
    """
    root = repo(tmp_path, monkeypatch, LEDGER)
    assert concepts.main(["--write"]) == 0
    git(root, "add", "docs/concepts.md", "scripts/concepts.json")
    git(root, "commit", "-qm", "ledger")
    committed = (root / "docs" / "concepts.md").read_text(encoding="utf-8")
    committed_data = (root / "scripts" / "concepts.json").read_text(encoding="utf-8")
    assert concepts.main(["--check"]) == 0, "a ledger rendered from HEAD is green at HEAD"

    stranger = "backend/app/core/quote_display.py"
    (root / stranger).write_text(
        '"""Another lane\'s quotation."""\n\n\n'
        'def quote_display() -> None:\n    """Not this lane\'s."""\n',
        encoding="utf-8",
    )
    for importer in ("backend/app/core/one.py", "backend/app/core/two.py"):
        path = root / importer
        path.write_text(
            path.read_text(encoding="utf-8") + "from app.core.quote_display import quote_display\n",
            encoding="utf-8",
        )
    git(root, "add", "-A")

    assert concepts.main(["--check"]) == 0, (
        "a staged file is not in the revision, and the ledger must not go red for it"
    )
    assert concepts.main(["--write"]) == 0
    assert (root / "docs" / "concepts.md").read_text(encoding="utf-8") == committed, (
        "a write from the revision is byte-identical to the committed index"
    )
    assert (root / "scripts" / "concepts.json").read_text(encoding="utf-8") == committed_data, (
        "a write from the revision is byte-identical to the committed ledger"
    )

    assert concepts.main(["--write", "--worktree"]) == 0
    assert "quote_display" in (root / "scripts" / "concepts.json").read_text(encoding="utf-8"), (
        "--worktree is the documented opt-in for a lane about to commit its own staged files"
    )


def test_a_write_names_the_files_head_does_not_have(tmp_path, monkeypatch, capsys):
    """A render from HEAD must say what it left out, in one line, with the command that fixes it.

    Measured on 14 Dec: a lane regenerated the ledger in a detached worktree with its patch still
    untracked, committed the stale render, and met the red after the commit twice in one night.
    The default stays HEAD (see the staged-file test above); the silence was the defect.
    """
    root = repo(tmp_path, monkeypatch, LEDGER)
    assert concepts.main(["--write"]) == 0
    assert capsys.readouterr().err == "", "a tree with nothing outstanding has nothing to name"

    stranger = "backend/app/core/new_module.py"
    (root / stranger).write_text(
        '"""A module the ledger has not seen."""\n\n\ndef new_thing() -> None:\n    """It."""\n',
        encoding="utf-8",
    )
    assert concepts.main(["--write"]) == 0
    said = [line for line in capsys.readouterr().err.splitlines() if line.strip()]
    assert len(said) == 1, f"one line, not a report: {said}"
    assert stranger in said[0] and "--worktree" in said[0], (
        "the line names the file and the command that includes it"
    )

    git(root, "add", stranger)
    assert concepts.main(["--write"]) == 0
    assert stranger in capsys.readouterr().err, (
        "`git add` moves a file into the index, not into HEAD: the note must survive it"
    )


# --- the one-call question ------------------------------------------------------

SEARCH = {
    "backend/app/core/card.py": (
        '"""Cards."""\n\n\nclass Card:\n    """A bordered surface holding one unit."""\n\n'
        "    pass\n\n\n"
        'class CardStack:\n    """Cards, stacked. A different thing."""\n\n    pass\n\n\n'
        'def discard(item: int) -> None:\n    """Throw one away."""\n\n\n'
        'class Surface:\n    """A card-shaped panel, in the plural."""\n'
    ),
    "backend/app/core/a.py": ("from app.core.card import Card, CardStack, discard, Surface\n"),
    "backend/app/core/b.py": "from app.core.card import Card, CardStack, discard, Surface\n",
    "backend/app/core/c.py": "from app.core.card import CardStack, discard, Surface\n",
    "backend/app/core/d.py": "from app.core.card import discard, Surface\n",
    "backend/app/core/e.py": "from app.core.card import discard, Surface\n",
}


def test_rank_orders_exact_then_prefix_then_inside_the_name_then_the_purpose(tmp_path, monkeypatch):
    scratch(tmp_path, monkeypatch, SEARCH)
    hits = concepts.rank("card", concepts.cached_index())

    assert [one.name for one in hits] == ["Card", "CardStack", "discard", "Surface"], (
        "an exact name beats a prefix, a prefix beats a substring, and a purpose match comes last "
        "even when it has more consumers"
    )
    assert concepts.rank("zeppelin", concepts.cached_index()) == []


def test_a_warm_cache_parses_nothing(tmp_path, monkeypatch):
    scratch(tmp_path, monkeypatch, SEARCH)
    parsed: list[str] = []
    real = concepts._parse
    monkeypatch.setattr(
        concepts, "_parse", lambda text, path: (parsed.append(path), real(text, path))[1]
    )

    concepts.cached_index()
    cold = len(parsed)
    concepts.cached_index()

    assert cold > 0, "a cold run parses the files that can define a concept"
    assert len(parsed) == cold, "a warm run reads the cache, not the tree"


def test_a_cold_run_parses_only_the_files_that_define_something_imported(tmp_path, monkeypatch):
    files = dict(SEARCH)
    files["backend/app/core/unrelated.py"] = '"""Nobody imports anything from here."""\n\nX = 1\n'
    files["backend/app/core/alsounused.py"] = '"""Also unreachable."""\n\nY = 2\n'
    scratch(tmp_path, monkeypatch, files)
    parsed: list[str] = []
    real = concepts._parse
    monkeypatch.setattr(
        concepts, "_parse", lambda text, path: (parsed.append(path), real(text, path))[1]
    )

    concepts.cached_index()

    assert "backend/app/core/unrelated.py" not in parsed
    assert "backend/app/core/alsounused.py" not in parsed
    assert parsed == ["backend/app/core/card.py"], "one parse, the file that defines the names"


# --- the UNHOMED signal ---------------------------------------------------------

FAMILIES = {
    "frontend/src/lib/settings/SourceSettingsCard.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/capture/CaptureCard.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/ui/Sheet.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/reader/Sheet.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/reader/Row.svelte": "<div><slot /></div>\n",
    "frontend/src/lib/reader/Header.svelte": "<header><slot /></header>\n",
}


def test_families_lists_every_member_of_every_shared_suffix(tmp_path, monkeypatch, capsys):
    scratch(tmp_path, monkeypatch, FAMILIES)
    assert concepts.main(["--families"]) == 0, "the report never fails a build"
    out = capsys.readouterr().out

    assert "Card 2" in out
    assert "frontend/src/lib/settings/SourceSettingsCard.svelte" in out
    assert "frontend/src/lib/capture/CaptureCard.svelte" in out
    assert "Sheet 2" in out
    assert out.count("Sheet.svelte") == 2, "two files with one name is the defect being reported"
    assert "Header" not in out, "a family of one is not a family"


def test_rank_reads_a_two_word_question_from_the_name_and_the_purpose(tmp_path, monkeypatch):
    """A lane asks "reason kind", not "ReasonKind": both words must land on the same row."""
    scratch(
        tmp_path,
        monkeypatch,
        {
            "backend/app/core/common.py": (
                '"""Shared vocabulary."""\n\n\nclass Reason:\n'
                '    """Why an item is in the edition: kind, code and params."""\n\n    pass\n'
            ),
            "backend/app/core/a.py": "from app.core.common import Reason\n",
            "backend/app/core/b.py": "from app.core.common import Reason\n",
        },
    )
    hits = concepts.rank("reason kind", concepts.cached_index())

    assert [one.name for one in hits] == ["Reason"]
