"""Attribution must measure the tree it names, not the tree it is standing in.

`sizes` compares the base ref's over-budget set with this tree's. Running *this* tree's
`check_sizes.py` twice makes both sides the same set, so a size red can never be attributed
and the gate silently answers "sizes: 0 introduced" forever.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import static_delta  # noqa: E402  # pyrefly: ignore[missing-import]


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls: list[list[str]] = []

    def fake_run(args: list[str], cwd: Path) -> tuple[int, str]:
        calls.append(list(args))
        return 0, ""

    monkeypatch.setattr(static_delta, "run", fake_run)
    return calls


def test_size_signatures_runs_the_script_of_the_tree_it_is_given(
    tmp_path: Path, captured: list[list[str]]
) -> None:
    base = tmp_path / "base"
    (base / "scripts").mkdir(parents=True)
    (base / "scripts" / "check_sizes.py").write_text("", encoding="utf-8")

    assert static_delta.size_signatures(base) == set()
    assert captured[0][-1] == str(base / "scripts" / "check_sizes.py")
    assert captured[0][-1] != str(static_delta.ROOT / "scripts" / "check_sizes.py")


def test_size_signatures_have_nothing_to_say_for_a_base_without_the_gate(
    tmp_path: Path, captured: list[list[str]]
) -> None:
    """A base ref that predates the size gate has no size failures to attribute."""
    assert static_delta.size_signatures(tmp_path) == set()
    assert captured == []
