"""The page-composition baseline's read-only keyed diff: what moved, where, and what is excluded.

The oracle compares A4 pages of the two refetched nights keyed by desk#ordinal (never by page
number); the composed desks and the colophon are excluded on purpose because their pages move with
the lane under test. This diff names every moved key, added/removed key and first changed primitive
path without writing the baseline; `--write` is still the one full regeneration a steward runs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests import page_compositions_baseline as baseline


def _prim(text: str) -> dict[str, Any]:
    return {"type": "text", "lines": [{"text": text}]}


def _move(move: baseline.Move) -> tuple[str, str, str]:
    return (move.key, move.kind, move.path)


def test_the_keyed_diff_names_changed_added_and_removed_pages_with_the_first_path() -> None:
    """A changed page names its first moved primitive path; additions and removals say which."""
    want = {"news#1": [_prim("old")], "body#1": [_prim("same")], "local#1": [_prim("gone")]}
    got = {
        "news#1": [_prim("new")],
        "body#1": [_prim("same")],
        "local#1": [_prim("gone")],
        "local#2": [_prim("added")],
    }

    moved = baseline.diff_keyed("night", want, got)

    assert [_move(one) for one in moved] == [
        ("news#1", "changed", "primitives[0].lines[0].text"),
        ("local#2", "added", ""),
    ], moved
    removed = baseline.diff_keyed("night", {"news#1": [_prim("old")]}, {})
    assert [_move(one) for one in removed] == [("news#1", "removed", "")], removed


def test_a_new_page_does_not_accuse_the_unchanged_pages_after_it() -> None:
    """Desk#ordinal keys mean one desk's new page is added, not every later page moved."""
    want = {"cover#1": [_prim("c")], "news#1": [_prim("n")], "body#1": [_prim("b")]}
    got = {
        "cover#1": [_prim("c")],
        "news#1": [_prim("n")],
        "local#1": [_prim("l")],
        "body#1": [_prim("b")],
    }

    moved = baseline.diff_keyed("night", want, got)

    assert [_move(one) for one in moved] == [("local#1", "added", "")], moved


def test_intentional_exclusions_are_named_and_never_compared() -> None:
    """Composed desks and the colophon are excluded on purpose, not silently dropped."""
    keyed = {
        "cover#1": [_prim("c")],
        "anime#1": [_prim("a")],
        "youtube#2": [_prim("y")],
        "colophon#1": [_prim("k")],
        "news#1": [_prim("n")],
    }

    assert baseline.pinned_keys(keyed) == ("cover#1", "news#1")
    assert baseline.excluded_keys(keyed) == ("anime#1", "youtube#2", "colophon#1")


def test_the_diff_report_names_every_move_and_the_exclusions() -> None:
    """The output says the night, the desk#ordinal key, the first path and the exclusions."""
    report = baseline.NightDiff(
        night="night-one",
        compared=2,
        moves=(baseline.Move("night-one", "body#1", "changed", "primitives[2].text"),),
        excluded=("anime#1", "colophon#1", "youtube#1"),
    )

    said = baseline.describe((report,))

    assert "night-one" in said and "1 of 2 pinned pages moved" in said, said
    assert "body#1: changed at primitives[2].text" in said, said
    assert "excluded: anime#1, colophon#1, youtube#1" in said, said


def test_a_diff_with_a_missing_baseline_exits_two_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "absent.json"

    code = baseline.main(["--baseline", str(path)])

    said = capsys.readouterr()
    assert code == 2, code
    assert "--write" in said.err and "baseline" in said.err, said.err
    assert not path.exists()


def test_a_diff_refuses_a_baseline_missing_a_night_before_composing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "partial.json"
    path.write_text(json.dumps({baseline.NIGHTS[0]: {"news#1": []}}))
    before = path.read_text()
    called: list[str] = []
    monkeypatch.setattr(baseline, "night_plan", lambda name: called.append(name))

    code = baseline.main(["--baseline", str(path)])

    said = capsys.readouterr()
    assert code == 2, code
    assert baseline.NIGHTS[1] in said.err, said.err
    assert not called, "it composed before refusing a baseline missing a night"
    assert path.read_text() == before


def test_a_diff_refuses_a_malformed_baseline_without_rewriting_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    before = path.read_text()

    code = baseline.main(["--baseline", str(path)])

    said = capsys.readouterr()
    assert code == 2, code
    assert "not JSON" in said.err, said.err
    assert path.read_text() == before


def test_a_diff_refuses_a_non_object_night_before_composing_any(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bad-night.json"
    path.write_text(json.dumps({baseline.NIGHTS[0]: {"news#1": []}, baseline.NIGHTS[1]: []}))
    before = path.read_text()
    called: list[str] = []
    monkeypatch.setattr(baseline, "night_plan", lambda name: called.append(name))

    code = baseline.main(["--baseline", str(path)])

    said = capsys.readouterr()
    assert code == 2, code
    assert baseline.NIGHTS[1] in said.err and "not an object" in said.err, said.err
    assert not called, "it composed a night before refusing a non-object night"
    assert path.read_text() == before


def test_a_write_refuses_corrupt_json_without_composing_or_rewriting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    before = path.read_text()
    called: list[str] = []
    monkeypatch.setattr(baseline, "night_plan", lambda name: called.append(name))

    code = baseline.main(["--write", "--baseline", str(path)])

    said = capsys.readouterr()
    assert code == 2, code
    assert "not JSON" in said.err and "--write" in said.err, said.err
    assert not called, "it composed before refusing a corrupt baseline to overwrite"
    assert path.read_text() == before


def test_a_write_preserves_untouched_nights(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Writing one night never drops another night already in the baseline."""
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"kept-night": {"news#1": [_prim("kept")]}}))
    monkeypatch.setattr(baseline, "night_plan", lambda name: name)
    monkeypatch.setattr(
        baseline, "pinned_pages", lambda plan: {"news#1": [_prim(f"written {plan}")]}
    )

    baseline.write(names=(baseline.NIGHTS[0],), baseline=path)

    payload = json.loads(path.read_text())
    assert payload["kept-night"] == {"news#1": [_prim("kept")]}
    assert payload[baseline.NIGHTS[0]] == {"news#1": [_prim(f"written {baseline.NIGHTS[0]}")]}
