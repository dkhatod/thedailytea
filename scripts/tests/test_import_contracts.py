"""The static stage's import-contract row: what selects it, and what it calls a break.

The defect this closes is measured, not imagined: at `8c4d8e04f` the tree's contracts were red
(`app.curated.flow.pages.page_air -> app.curated.styles`, l.72) and `verify-changed BASE=<sha>` was
green on a diff that broke one, because the scoped static stage ran ruff, format, pyrefly and the
size gate and no lane gate ran `uv run lint-imports`. Two properties, two owners, one test file:
*the selection* (a changed file under a module a contract names, or `pyproject.toml`'s own contract
block, runs it; a docs-only diff skips it) and *the verdict* (a break the base already has is
stated, not fatal — a gate that is red for everything is a gate no lane reads).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import import_contracts  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling
import static_changed  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling

MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

#: The one break at `8c4d8e04f`, as `<contract>|<forbidden target module>`.
FLOW_STYLES = "The curated flow pours with the typesetter only|app.curated.styles"
#: The new edge `backend/app/curated/flow/zz_probe.py` adds: `zz_probe -> critic`.
FLOW_CRITIC = "The curated flow pours with the typesetter only|app.curated.critic"

#: The three broken contracts at floor `08386e4eb` (before the fanout ignore entries were
#: restored), captured with `NO_COLOR=1 uv run lint-imports --no-logo`: two verdicts carry the
#: `(N ignored imports)` suffix floor contracts' `ignore_imports` produce.
FLOOR_ENGINE_CONFIG = "The curated engine imports no app layer|app.config"
FLOOR_EDITOR_CONFIG = "The curated editor imports facts and contracts only|app.config"
FLOOR_FLOW_CONFIG = "The curated flow pours with the typesetter only|app.config"

#: Captured from `NO_COLOR=1 TTY_COMPATIBLE=1 uv run lint-imports --no-logo` at `668b55ca0`
#: (one edge, and the same tree with `zz_probe.py` importing `app.curated.critic`). Rich bolds the
#: broken-contract heading even under `NO_COLOR=1`, so a real tty run is not the plain text a
#: fabricated fixture guessed at.
REAL_ONE_EDGE = (FIXTURES / "lint_imports_real_broken_one_edge.ansi.txt").read_text(
    encoding="utf-8"
)
REAL_TWO_EDGES = (FIXTURES / "lint_imports_real_broken_two_edges.ansi.txt").read_text(
    encoding="utf-8"
)
#: Captured real output at floor `08386e4eb`: 3 broken contracts, two with `(3 ignored imports)`.
FLOOR_BROKEN = (FIXTURES / "lint_imports_real_floor_broken.txt").read_text(encoding="utf-8")
#: The same floor with `backend/app/curated/flow/zz_probe.py` importing `app.curated.critic`.
FLOOR_WITH_PROBE = (FIXTURES / "lint_imports_real_floor_with_probe.txt").read_text(encoding="utf-8")


def fixture_tree(
    tmp_path: Path,
    root_module: str = "app.curated.flow",
    present: bool = True,
    as_file: bool = False,
) -> Path:
    """A tree with one contract, its path roots, and (optionally) the module it names."""
    (tmp_path / "harness").mkdir()
    (tmp_path / "harness" / "harness.toml").write_text(
        '[visibility]\npath_roots = ["backend/", ""]\n', encoding="utf-8"
    )
    (tmp_path / "backend" / "app").mkdir(parents=True)
    if present:
        target = tmp_path / "backend" / Path(root_module.replace(".", "/"))
        if as_file:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.with_suffix(".py").write_text("", encoding="utf-8")
        else:
            target.mkdir(parents=True, exist_ok=True)
            (target / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        "[tool.importlinter]\n"
        'root_packages = ["app"]\n'
        "[[tool.importlinter.contracts]]\n"
        'name = "The curated flow pours with the typesetter only"\n'
        'type = "forbidden"\n'
        f'source_modules = ["{root_module}"]\n'
        'forbidden_modules = ["app.curated.styles"]\n',
        encoding="utf-8",
    )
    return tmp_path


# --------------------------------------------------------------- what counts as a break
def test_a_broken_contract_is_its_name_and_the_target_it_reaches() -> None:
    """The signature is the contract and the forbidden target, never the moving chain or line.

    The fixture is captured real tty output (`NO_COLOR=1` keeps the bold escapes), not plain
    text no invocation prints: the ANSI-blind parser saw `<contract>|` and lost the target.
    """
    assert import_contracts.signatures(REAL_ONE_EDGE) == {FLOW_STYLES}


def test_a_new_edge_under_the_already_broken_contract_is_a_new_signature() -> None:
    """The case the review measured: two edges under one broken contract, only one new.

    When ANSI is not stripped every broken contract collapses to `<contract>|`, so this diff
    read as `0 introduced, 1 pre-existing`; the set difference must name `FLOW_CRITIC`.
    """
    assert import_contracts.signatures(REAL_TWO_EDGES) - import_contracts.signatures(
        REAL_ONE_EDGE
    ) == {FLOW_CRITIC}


def test_the_ignored_imports_suffix_is_not_part_of_the_contract_name() -> None:
    """Floor contracts use `ignore_imports`, so a BROKEN verdict can carry `(N ignored imports)`.

    A parser that anchored the verdict line at `BROKEN$` dropped those contracts from the broken
    set, and misattributed the next contract's bullets to the preceding heading.
    """
    assert import_contracts.signatures(FLOOR_BROKEN) == {
        FLOOR_ENGINE_CONFIG,
        FLOOR_EDITOR_CONFIG,
        FLOOR_FLOW_CONFIG,
    }


def test_the_floor_probe_adds_only_its_new_forbidden_target() -> None:
    """Real floor output plus `zz_probe -> app.curated.critic` names the one introduced target."""
    assert import_contracts.signatures(FLOOR_WITH_PROBE) - import_contracts.signatures(
        FLOOR_BROKEN
    ) == {FLOW_CRITIC}


def test_a_different_representative_chain_to_the_same_target_keeps_the_signature() -> None:
    """lint-imports reports the same pre-existing break as `flow.book` or `flow.fill_ladder`.

    A chain-level signature flips between runs; the target module is what stays stable.
    """
    book = FLOOR_BROKEN.replace("app.curated.flow.fill_ladder", "app.curated.flow.book")
    singular = FLOOR_BROKEN.replace("(3 ignored imports)", "(1 ignored import)")
    assert import_contracts.signatures(book) == import_contracts.signatures(FLOOR_BROKEN)
    assert import_contracts.signatures(singular) == import_contracts.signatures(FLOOR_BROKEN)


def test_a_wrapped_line_reference_does_not_become_part_of_the_target() -> None:
    """A narrow terminal wraps the line list onto a second line; the target module stays clean."""
    output = (
        "Probe broken contract BROKEN\n"
        "Contracts: 15 kept, 1 broken.\n"
        "Probe broken contract\n"
        "---------------------\n"
        "-   app.curated.facts.breaks -> app.curated.contracts.breaks (l.8, l.11, l.14, \n"
        "l.17, l.20)\n"
    )
    assert import_contracts.signatures(output) == {
        "Probe broken contract|app.curated.contracts.breaks"
    }


def test_a_clean_run_has_no_break() -> None:
    kept = (
        "The curated engine imports no app layer KEPT (4 ignored imports)\n"
        "The curated flow pours with the typesetter only KEPT (4 ignored imports)\n"
        "\nContracts: 15 kept, 0 broken.\n"
    )
    assert import_contracts.signatures(kept) == set()


def test_a_broken_contract_with_no_edge_printed_still_names_a_row() -> None:
    """A contract type this reader has not met is a red, never the empty set that reads `0 new`."""
    bare = "Core does not import features BROKEN\n\nContracts: 12 kept, 1 broken.\n"
    assert import_contracts.signatures(bare) == {"Core does not import features|"}


# ------------------------------------------------------------------- what selects the row
def test_a_changed_file_under_a_contracted_module_runs_it(tmp_path: Path) -> None:
    root = fixture_tree(tmp_path)
    runs, why = import_contracts.selected(["backend/app/curated/flow/pages/page_air.py"], root)
    assert runs, why
    assert "backend/app/curated/flow/pages/page_air.py" in why


def test_a_docs_only_diff_skips_it(tmp_path: Path) -> None:
    root = fixture_tree(tmp_path)
    runs, why = import_contracts.selected(["docs/decisions.md", "scripts/vocab.py"], root)
    assert not runs, why
    assert "no contracted module" in why


def test_pyproject_runs_it_because_the_contract_set_lives_there(tmp_path: Path) -> None:
    root = fixture_tree(tmp_path)
    runs, why = import_contracts.selected(["pyproject.toml"], root)
    assert runs, why
    assert "pyproject.toml" in why


def test_a_single_module_contract_is_its_file_and_its_package_not_a_stem_prefix(
    tmp_path: Path,
) -> None:
    """`app.main` is `backend/app/main.py`, and the `app` package is not a stem prefix match."""
    root = fixture_tree(tmp_path, root_module="app.main", as_file=True)
    (root / "backend" / "app").mkdir(parents=True, exist_ok=True)
    (root / "backend" / "app" / "maintenance.py").write_text("", encoding="utf-8")
    (root / "backend" / "app_extra").mkdir(parents=True, exist_ok=True)
    (root / "backend" / "app_extra" / "maintenance.py").write_text("", encoding="utf-8")
    runs, _why = import_contracts.selected(["backend/app/main.py"], root)
    assert runs
    runs, why = import_contracts.selected(["backend/app/maintenance.py"], root)
    assert runs, "same package: a transitive chain can pass through it"
    assert "package holding contracted modules" in why
    runs, why = import_contracts.selected(["backend/app_extra/maintenance.py"], root)
    assert not runs, why


def test_a_change_through_a_non_contracted_module_runs_it(tmp_path: Path) -> None:
    """`config.py` is outside the contracted modules but a chain from them can pass through it."""
    root = fixture_tree(tmp_path)
    (root / "backend" / "app" / "config.py").write_text("", encoding="utf-8")
    runs, why = import_contracts.selected(["backend/app/config.py"], root)
    assert runs, why
    assert "backend/app/config.py" in why


def test_a_module_the_contract_names_but_the_tree_lacks_widens_the_selection(
    tmp_path: Path,
) -> None:
    """A rename that leaves a contract guarding nothing must not turn this row into a skip."""
    root = fixture_tree(tmp_path, present=False)
    runs, why = import_contracts.selected(["backend/app/curated.py"], root)
    assert runs, why
    assert "not in this tree" in why


def test_an_unreadable_contract_shape_widens_the_selection(tmp_path: Path) -> None:
    root = fixture_tree(tmp_path)
    (root / "pyproject.toml").write_text(
        "[tool.importlinter]\n"
        "[[tool.importlinter.contracts]]\n"
        'name = "A shape this reader does not know"\n'
        'type = "forbidden"\n'
        'forbidden_modules = ["app.curated.styles"]\n',
        encoding="utf-8",
    )
    runs, why = import_contracts.selected(["scripts/vocab.py"], root)
    assert runs, why
    assert "not in this tree" in why


# -------------------------------------------------------- the verdict: mine reds, inherited states
class Gate:
    """`main` with the two children a real run cannot choose: the tool and the base checkout."""

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, here: set[str], theirs: set[str] | None
    ) -> None:
        monkeypatch.setattr(
            static_changed, "base_for", lambda _explicit: ("8c4d8e04f", "test", "arg")
        )
        monkeypatch.setattr(
            import_contracts, "selected", lambda _changed, _root=None: (True, "test selected it")
        )
        monkeypatch.setattr(import_contracts, "measure", lambda _cwd, _root=None: (here, 1, ""))
        monkeypatch.setattr(
            import_contracts,
            "at_base",
            lambda _base, _root=None: None if theirs is None else (theirs, 1),
        )
        monkeypatch.setattr(import_contracts, "ROOT", Path("/nonexistent-not-measured"))
        monkeypatch.setattr(
            import_contracts, "changed", lambda _ref: ["backend/app/curated/flow/a.py"]
        )

    @staticmethod
    def run(capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
        code = import_contracts.main(["--base", "8c4d8e04f"])
        return code, capsys.readouterr().out


def test_a_break_the_base_already_has_is_stated_not_fatal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    Gate(monkeypatch, {FLOW_STYLES}, {FLOW_STYLES})
    code, out = Gate.run(capsys)
    assert code == 0, out
    assert "0 introduced, 1 pre-existing" in out
    assert "every broken contract predates" in out


def test_a_break_the_base_keeps_reds_the_row(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    one = "Core does not import features|app.core.errors -> app.features"
    Gate(monkeypatch, {one}, set())
    code, out = Gate.run(capsys)
    assert code == 1, out
    assert "1 introduced" in out
    assert "FAIL" in out


def test_a_new_edge_under_the_broken_contract_reds_the_row(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The review's probe as a gate test: real two-edge output against the one-edge base."""
    Gate(
        monkeypatch,
        import_contracts.signatures(REAL_TWO_EDGES),
        import_contracts.signatures(REAL_ONE_EDGE),
    )
    code, out = Gate.run(capsys)
    assert code == 1, out
    assert "1 introduced, 1 pre-existing" in out
    assert FLOW_CRITIC in out


def test_a_base_that_could_not_be_measured_is_a_refusal_never_a_pass(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    one = "Core does not import features|app.core.errors -> app.features"
    Gate(monkeypatch, {one}, None)
    code, out = Gate.run(capsys)
    assert code == 2, out
    assert "NOT MEASURED" in out


# ------------------------------------------------------------------ the wiring in the stage
def _rule_at(text: str, name: str) -> int:
    """The offset of the exact `<name>:` rule line, never a comment that mentions it."""
    found = re.search(rf"^{re.escape(name)}:\s*$", text, re.M)
    assert found, f"no `{name}:` rule in the Makefile"
    return found.start()


def test_the_static_stage_runs_the_contract_row_in_every_arm() -> None:
    """One owner for the command: scoped, changed both arms, and quick's no-python target."""
    text = MAKEFILE.read_text(encoding="utf-8")
    assert "CONTRACT_CHECK = uv run python scripts/import_contracts.py" in text
    calls = [line for line in text.splitlines() if "$(CONTRACT_CHECK)" in line]
    assert len(calls) == 4, calls
    anchor = _rule_at(text, "verify-static-changed")
    changed = text[anchor:]
    zero = changed[changed.index("if [ $$# -eq 0 ]") : changed.index("exit 0;")]
    assert "$(CONTRACT_CHECK) --base" in zero, zero
    assert zero.index("$(CONTRACT_CHECK) --base") < zero.index("doc sweeps green"), zero
    nonzero = changed[changed.index('echo "verify-static-changed: checking') :]
    assert "$(CONTRACT_CHECK) --base" in nonzero, nonzero
    assert nonzero.index("check_sizes.py --changed") < nonzero.index("$(CONTRACT_CHECK) --base")
    contracts = text[_rule_at(text, "verify-contracts") : anchor]
    assert "$(CONTRACT_CHECK)" in contracts, contracts
    whole_static = text[_rule_at(text, "verify-static") : _rule_at(text, "verify-static-delta")]
    assert "$(CONTRACT_CHECK)" in whole_static[whole_static.index("verify-static (scoped)") :], (
        whole_static
    )


if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))
