"""Attribution must measure the tree it names, not the tree it is standing in.

Three defects hid here because the tests mocked `run` and never read a real tool's output:

* `sizes` ran *this* tree's `check_sizes.py` for both sides, so a size red could never be
  introduced.
* `format` parsed `Would reformat: <path>`, which ruff 0.16 stopped printing. The set came back
  empty, so the check reported `0 failing` while `ruff format --check` exited 1 on six files.
* `ruff` relpath'd a tool path against a cwd spelled differently (`/var/…` for `/private/var/…`),
  so the base side's key was `../../..` noise and one untouched file was both introduced and fixed.

A parser is a fact about another program's output, so each one is pinned to a recorded sample of
that output (verbatim shapes from ruff 0.16.10 / pyrefly / check_sizes, 14 Dec), and the counting
rules are pinned to real `ruff` runs in real directories.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import static_delta  # noqa: E402  # pyrefly: ignore[missing-import]

SAMPLE_CWD = Path("/r")

# Verbatim shapes, one path templated so the key can be asserted.
RUFF_JSON = (
    '[{"code": "E501", "filename": "/r/harness/tests/x.py",'
    ' "message": "Line too long (101 > 100)"}]'
)
RUFF_CONCISE = "harness/tests/x.py:4:101: E501 Line too long (101 > 100)\n"
RUFF_FORMAT_NEW = (
    "unformatted: File would be reformatted\n   --> harness/tests/x.py:66:1\n    |\n66  +\n"
)
RUFF_FORMAT_OLD = "Would reformat: harness/tests/x.py\n"
PYREFLY = (
    "ERROR Cannot find module `mutation_probe` [missing-import]\n   --> scripts/kill_map.py:12:5\n"
)
SIZES = "size: harness/tests/seedutil.py: 84 lines, budget 83\n"
# The delta form: `--base` appends where the floor came from, and a parser anchored with `$`
# matched nothing it printed — the sizes row went to 0 introduced with the tool exiting 1.
SIZES_DELTA = "size: harness/tests/seedutil.py: 84 lines, budget 83, was 80 at origin/main\n"


#: Every sample line with one more true thing on it. A line format belongs to the tool that
#: prints it, so a parser anchored at the line's end yields nothing the day that tool gains a
#: column — measured on this tree: `check_sizes --base` appended `, was N at REF` to its breach
#: line and the sizes row read 0 introduced beside the tool exiting 1.
def with_suffix(text: str, suffix: str = " (14 Dec)") -> str:
    """The tool's own output with one more clause appended to every line of it."""
    return "".join(f"{line}{suffix}\n" for line in text.splitlines())


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run(args: list[str], cwd: Path) -> tuple[int, str]:
        calls.append(list(args))
        return 0, ""

    monkeypatch.setattr(static_delta, "run", fake_run)
    return calls


@pytest.fixture
def sizes_tree(tmp_path: Path) -> Path:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check_sizes.py").write_text("", encoding="utf-8")
    return tmp_path


def sample_run(code: int, text: str):
    def fake_run(_args: list[str], _cwd: Path) -> tuple[int, str]:
        return code, text

    return fake_run


@pytest.mark.parametrize(
    ("check", "sample", "expected"),
    [
        (static_delta.ruff_signatures, RUFF_JSON, {"harness/tests/x.py|E501"}),
        (static_delta.ruff_signatures, RUFF_CONCISE, {"harness/tests/x.py|E501"}),
        (static_delta.format_signatures, RUFF_FORMAT_NEW, {"harness/tests/x.py"}),
        (static_delta.format_signatures, RUFF_FORMAT_OLD, {"harness/tests/x.py"}),
        (static_delta.pyrefly_signatures, PYREFLY, {"scripts/kill_map.py|missing-import"}),
        (static_delta.size_signatures, SIZES, {"harness/tests/seedutil.py"}),
        (static_delta.size_signatures, SIZES_DELTA, {"harness/tests/seedutil.py"}),
    ],
    ids=[
        "ruff-json",
        "ruff-concise",
        "format-0.16",
        "format-old",
        "pyrefly",
        "sizes",
        "sizes-delta",
    ],
)
def test_every_parser_reads_the_output_its_tool_prints(
    check, sample: str, expected: set[str], sizes_tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A parser that silently stops matching is a check that passes without measuring."""
    monkeypatch.setattr(static_delta, "run", sample_run(1, sample))
    cwd = sizes_tree if check is static_delta.size_signatures else SAMPLE_CWD
    found, code = check(cwd, "origin/main")
    assert found == expected
    assert code == 1  # the tool's own verdict travels with the signatures


@pytest.mark.parametrize(
    ("check", "sample", "expected"),
    [
        (static_delta.format_signatures, with_suffix(RUFF_FORMAT_NEW), {"harness/tests/x.py"}),
        (
            static_delta.pyrefly_signatures,
            with_suffix(PYREFLY),
            {"scripts/kill_map.py|missing-import"},
        ),
        (static_delta.size_signatures, with_suffix(SIZES), {"harness/tests/seedutil.py"}),
    ],
    ids=["format-0.16", "pyrefly", "sizes"],
)
def test_a_new_column_on_the_line_does_not_blind_the_parser(
    check, sample: str, expected: set[str], sizes_tree: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One more true thing on the line is the tool's business; the field is what is read here."""
    monkeypatch.setattr(static_delta, "run", sample_run(1, sample))
    cwd = sizes_tree if check is static_delta.size_signatures else SAMPLE_CWD
    found, code = check(cwd, "origin/main")
    assert found == expected
    assert code == 1


def test_the_legacy_reformat_shape_names_its_payload_rather_than_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The one parser deliberately left anchored to the line's end, and why it is not silent.

    `Would reformat: <path>` (ruff <= 0.15) puts the payload last with no delimiter before it, and
    a path may contain spaces, so nothing can separate a path from a clause appended to that line:
    the clause lands *in* the path. That is a key no tree matches — printed by name in the listing,
    never the empty set a reader takes for `nothing to attribute`. The rule against anchoring buys
    nothing here, and the shape died in ruff 0.16, so it stays as the tool printed it.
    """
    monkeypatch.setattr(static_delta, "run", sample_run(1, with_suffix(RUFF_FORMAT_OLD)))
    found, _code = static_delta.format_signatures(SAMPLE_CWD, "origin/main")
    assert found == {"harness/tests/x.py (14 Dec)"}


def test_tree_key_is_the_identity_for_a_path_that_is_already_relative(tmp_path: Path) -> None:
    """The brief's case: a project-relative path must keep the key it has today."""
    assert static_delta.tree_key("harness/tests/x.py", tmp_path) == "harness/tests/x.py"


def _violating_tree(root: Path, body: str) -> tuple[Path, Path]:
    """A tree holding `a.py`, plus a second spelling of it one level shallower."""
    tree = root / "real" / "tree"
    tree.mkdir(parents=True)
    (tree / "a.py").write_text(body, encoding="utf-8")
    alias = root / "alias"
    alias.symlink_to(tree, target_is_directory=True)
    return tree, alias


def test_one_unchanged_file_is_never_both_introduced_and_fixed(tmp_path: Path) -> None:
    """The real bug: the base checkout is reached as a path the tool spells differently.

    Nothing here is edited. Today the two keys differ only by the `..` noise of two spellings of one
    directory, so the gate reports one introduced and one fixed for the same untouched file.
    """
    tree, alias = _violating_tree(tmp_path, "import os\n")  # F401, untouched on both sides
    via_real, _ = static_delta.ruff_signatures(tree, "origin/main")
    via_alias, _ = static_delta.ruff_signatures(alias, "origin/main")
    assert (via_alias - via_real, via_real - via_alias) == (set(), set())


def test_a_new_violation_is_still_introduced(tmp_path: Path) -> None:
    """The case that must keep working after the keys are canonicalized."""
    base = tmp_path / "base"
    current = tmp_path / "current"
    for tree, body in ((base, "x = 1\n"), (current, "import os\n")):
        tree.mkdir()
        (tree / "a.py").write_text(body, encoding="utf-8")
    base_keys, _ = static_delta.ruff_signatures(base, "origin/main")
    current_keys, _ = static_delta.ruff_signatures(current, "origin/main")
    assert current_keys - base_keys == {"a.py|F401"}
    assert base_keys - current_keys == set()


def test_size_signatures_runs_the_script_of_the_tree_it_is_given(
    sizes_tree: Path, captured: list[list[str]]
) -> None:
    assert static_delta.size_signatures(sizes_tree, "origin/main") == (set(), 0)
    script = captured[0][captured[0].index("python") + 1]
    assert script == str(sizes_tree / "scripts" / "check_sizes.py")
    assert script != str(static_delta.ROOT / "scripts" / "check_sizes.py")
    # The delta form, not the whole tree: the gate is asked which files GREW past budget.
    assert captured[0][-4:] == ["--changed", "origin/main", "--base", "origin/main"]


def test_size_signatures_have_nothing_to_say_for_a_base_without_the_gate(
    tmp_path: Path, captured: list[list[str]]
) -> None:
    """A base ref that predates the size gate has no size failures to attribute — and says so."""
    assert static_delta.size_signatures(tmp_path, "origin/main") == (set(), None)
    assert captured == []


def test_the_whole_tree_is_still_asked_when_there_is_no_base_to_attribute_against(
    sizes_tree: Path, captured: list[list[str]]
) -> None:
    """Without `--base` static_delta reports the tree, so sizes must run the whole-tree gate."""
    assert static_delta.size_signatures(sizes_tree, None) == (set(), 0)
    assert captured[0][captured[0].index("python") + 1] == str(
        sizes_tree / "scripts" / "check_sizes.py"
    )


def test_a_one_sided_check_never_reports_a_vacuous_base_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`base check_sizes exit 0` is what a vacuous green looks like: sizes must not print it.

    The sizes probe compares against the base inside the tool, so the base checkout is never
    asked — and a reader must not be told it answered.
    """
    two_sided = static_delta.note_for("ruff", "ruff check", 1, (set(), 1), "origin/main")
    assert two_sided == "ruff check exit 1, base ruff check exit 1", two_sided
    one_sided = static_delta.note_for("sizes", "check_sizes", 1, None, "origin/main")
    assert one_sided == "check_sizes exit 1, delta vs origin/main measured in the probe", one_sided
    assert "base" not in one_sided, one_sided


def test_the_summary_names_the_tool_and_its_exit_code(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`format: 0 failing` hid a parser that matched nothing. `(ruff format exit 1)` cannot."""
    monkeypatch.setattr(
        static_delta, "CHECKS", {"fake": ("fake tool", lambda _cwd, _base: (set(), 1))}
    )
    assert static_delta.main([]) == 0
    assert "fake tool exit 1" in capsys.readouterr().out


def test_checks_run_concurrently_and_keep_insertion_order(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    barrier = threading.Barrier(2, timeout=2.0)

    def check(_cwd: Path, _base: str | None) -> tuple[set[str], int]:
        barrier.wait()
        return set(), 0

    monkeypatch.setattr(static_delta, "CHECKS", {"a": ("tool a", check), "b": ("tool b", check)})
    assert static_delta.main([]) == 0
    out = capsys.readouterr().out
    assert out.index("a:") < out.index("b:")
