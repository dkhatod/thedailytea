"""Falsifiers for the one corpus day selection operation and its consumers."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

REEL = Path(__file__).resolve().parents[1]
SCRIPTS = REEL.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import page_png  # noqa: E402  # pyrefly: ignore[missing-import]
import reel  # noqa: E402  # pyrefly: ignore[missing-import]
from day_input import (  # noqa: E402  # pyrefly: ignore[missing-import]
    DayAmbiguous,
    DayNotFound,
    day_stems,
    resolve_day_input,
    select_day,
)


def _day(directory: Path, name: str, document: dict | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    day_shape = document if document is not None else {"name": name, "items": []}
    path.write_text(json.dumps(day_shape), encoding="utf-8")
    return path


def _snapshot(root: Path) -> dict[str, tuple[bytes | None, int]]:
    return {
        str(path.relative_to(root)): (
            path.read_bytes() if path.is_file() else None,
            path.stat().st_mtime_ns,
        )
        for path in sorted(root.rglob("*"))
    }


def test_exact_hashed_stem_wins_and_reports_the_match(tmp_path: Path) -> None:
    measured = tmp_path / "measured"
    _day(measured, "day-2026-12-02")
    hashed = _day(measured, "day-2026-12-02@9d0c627befb1")
    found = select_day("day-2026-12-02@9d0c627befb1", roots=(measured,))
    assert (found.stem, found.corpus_root, found.matched) == (
        "day-2026-12-02@9d0c627befb1",
        measured,
        "exact",
    )
    assert found.measured_partner == measured
    day = page_png.resolve_day("day-2026-12-02@9d0c627befb1", roots=(measured,))
    assert (day.name, day.corpus_dir, day.measured_dir) == (
        "day-2026-12-02@9d0c627befb1",
        measured,
        measured,
    )
    assert hashed.is_file()


def test_two_variants_same_date_are_ambiguous_for_a_bare_date(tmp_path: Path) -> None:
    measured = tmp_path / "measured"
    _day(measured, "day-2026-12-02@aaaaaaaaaaaa")
    _day(measured, "day-2026-12-02@bbbbbbbbbbbb")
    with pytest.raises(DayAmbiguous) as many:
        select_day("2026-12-02", roots=(measured,))
    names = {choice.stem for choice in many.value.choices}
    assert names == {"day-2026-12-02@aaaaaaaaaaaa", "day-2026-12-02@bbbbbbbbbbbb"}
    with pytest.raises(SystemExit) as exited:
        page_png.resolve_day("2026-12-02", roots=(measured,))
    message = str(exited.value)
    assert "names 2 days" in message
    assert "day-2026-12-02@aaaaaaaaaaaa" in message
    assert "day-2026-12-02@bbbbbbbbbbbb" in message
    with pytest.raises(FileNotFoundError) as refused:
        reel.corpus_days(measured, ["2026-12-02"])
    assert "day-2026-12-02@aaaaaaaaaaaa" in str(refused.value)
    assert "day-2026-12-02@bbbbbbbbbbbb" in str(refused.value)
    exact = reel.corpus_days(measured, ["day-2026-12-02@aaaaaaaaaaaa"])
    assert exact == ["day-2026-12-02@aaaaaaaaaaaa"]


def test_existing_unambiguous_shorthand_is_accepted(tmp_path: Path) -> None:
    measured = tmp_path / "measured"
    _day(measured, "day-live-2026-11-16")
    found = select_day("live-2026-11-16", roots=(measured,), day_prefix_only=True)
    assert (found.stem, found.matched) == ("day-live-2026-11-16", "day-prefix")
    assert reel.corpus_days(measured, ["live-2026-11-16"]) == ["day-live-2026-11-16"]
    real = tmp_path / "real"
    _day(real, "live-2026-11-16")
    exact = select_day("live-2026-11-16", roots=(real,))
    assert (exact.stem, exact.matched) == ("live-2026-11-16", "exact")


def test_multiple_corpus_roots_report_the_root_and_ambiguity(tmp_path: Path) -> None:
    corpus = tmp_path / "corpus"
    real, measured = corpus / "real", corpus / "measured"
    _day(real, "live-2026-11-16")
    _day(measured, "day-2026-11-17")
    found = select_day("live-2026-11-16", roots=(real, measured))
    assert (found.stem, found.corpus_root, found.measured_partner) == (
        "live-2026-11-16",
        real,
        measured,
    )
    dated = select_day("2026-11-17", roots=(real, measured))
    assert (dated.stem, dated.corpus_root, dated.matched) == (
        "day-2026-11-17",
        measured,
        "date",
    )
    _day(real, "day-2026-11-17")
    with pytest.raises(DayAmbiguous) as many:
        select_day("2026-11-17", roots=(real, measured))
    assert [choice.corpus_root for choice in many.value.choices] == [real, measured]
    assert "real" in str(many.value) and "measured" in str(many.value)


def test_missing_and_unmeasured_days_keep_the_expected_partner(tmp_path: Path) -> None:
    root = tmp_path / "lonely" / "real"
    _day(root, "day-2026-12-01")
    found = select_day("day-2026-12-01", roots=(root,))
    assert found.measured_partner == root / "measured"
    assert not found.measured_partner.exists()
    entry = resolve_day_input(found.stem, found.corpus_root, found.measured_partner)
    assert (entry.selected_role, entry.overlay_sha256, entry.selected) == (
        "capture",
        None,
        root / "day-2026-12-01.json",
    )
    with pytest.raises(DayNotFound) as missing:
        select_day("2026-10-01", roots=(root,))
    assert "no day named" in str(missing.value)
    assert "e.g." in str(missing.value)
    with pytest.raises(SystemExit) as exited:
        page_png.resolve_day("2026-10-01", roots=(root,))
    assert "no day named" in str(exited.value)
    with pytest.raises(FileNotFoundError) as refused:
        reel.corpus_days(root, ["2026-10-01"])
    assert "2026-10-01" in str(refused.value) and "e.g." in str(refused.value)


def test_unrelated_json_is_not_a_day_or_an_enumeration(tmp_path: Path) -> None:
    measured = tmp_path / "measured"
    _day(measured, "day-2026-12-01")
    _day(measured, "day-2026-12-01@9d0c627befb1")
    _day(measured, "export-status")
    _day(measured, "corpus-numbers")
    _day(measured, "day-notes")
    _day(measured, "export-status-2026-12-01", {})
    assert day_stems(measured) == ("day-2026-12-01", "day-2026-12-01@9d0c627befb1")
    assert reel.corpus_days(measured, None) == [
        "day-2026-12-01@9d0c627befb1",
        "day-2026-12-01",
    ]
    with pytest.raises(DayNotFound):
        select_day("export-status", roots=(measured,))
    with pytest.raises(DayNotFound):
        select_day("export-status-2026-12-01", roots=(measured,))
    with pytest.raises(SystemExit) as exited:
        page_png.resolve_day("export-status", roots=(measured,))
    assert "no day named" in str(exited.value)


def test_explicit_donor_day_resolves_and_leaves_the_corpus_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = tmp_path / "corpus"
    real, measured = corpus / "real", corpus / "measured"
    target_doc = {
        "name": "room-wire-2026-12-02",
        "items": [
            {"item_id": "a", "facts": {}, "payload": {}},
            {"item_id": "c", "facts": {}, "payload": {}},
        ],
    }
    donor_doc = {
        "name": "day-2026-12-03@abc123def456",
        "items": [
            {
                "item_id": "b",
                "facts": {"picture_url": "https://example.invalid/donor.jpg"},
                "payload": {"image": "donor.jpg"},
            }
        ],
    }
    _day(real, "room-wire-2026-12-02", target_doc)
    _day(measured, "day-2026-12-03@abc123def456", donor_doc)
    monkeypatch.setattr(page_png, "CORPUS", corpus)
    before = _snapshot(corpus)
    day = page_png.Day("room-wire-2026-12-02", real, measured)
    lent = page_png.lend_pictures(day, ["a=b@day-2026-12-03@abc123def456"])
    try:
        written = json.loads((lent.corpus_dir / f"{lent.name}.json").read_text())
        by_id = {item["item_id"]: item for item in written["items"]}
        assert by_id["a"]["facts"]["picture_url"] == "https://example.invalid/donor.jpg"
        assert by_id["a"]["payload"]["image"] == "donor.jpg"
        assert by_id["c"]["facts"] == {}
    finally:
        shutil.rmtree(lent.corpus_dir)
    assert _snapshot(corpus) == before
    assert select_day("2026-12-03", roots=(measured,)).stem == "day-2026-12-03@abc123def456"


def test_ordering_is_deterministic_and_resolution_mutates_nothing(tmp_path: Path) -> None:
    measured = tmp_path / "measured"
    for name in (
        "day-2026-12-02@bbbbbbbbbbbb",
        "day-2026-12-01",
        "day-2026-12-02@aaaaaaaaaaaa",
        "day-2026-12-01@cccccccccccc",
    ):
        _day(measured, name)
    before = _snapshot(measured)
    first = day_stems(measured)
    assert first == (
        "day-2026-12-01",
        "day-2026-12-01@cccccccccccc",
        "day-2026-12-02@aaaaaaaaaaaa",
        "day-2026-12-02@bbbbbbbbbbbb",
    )
    assert reel.corpus_days(measured, None) == list(reversed(first))
    choices = []
    for _ in range(2):
        with pytest.raises(DayAmbiguous) as many:
            select_day("2026-12-02", roots=(measured,))
        choices.append([choice.stem for choice in many.value.choices])
    assert (
        choices[0]
        == choices[1]
        == [
            "day-2026-12-02@aaaaaaaaaaaa",
            "day-2026-12-02@bbbbbbbbbbbb",
        ]
    )
    assert page_png.resolve_day("day-2026-12-01@cccccccccccc", roots=(measured,)).name == (
        "day-2026-12-01@cccccccccccc"
    )
    assert _snapshot(measured) == before


def test_cached_day_and_recovery_command_name_the_same_material(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus = tmp_path / "corpus"
    measured = corpus / "measured"
    stem = "day-2026-12-02@9d0c627befb1"
    _day(measured, stem)
    monkeypatch.setattr(page_png, "CORPUS", corpus)
    plan = {"pages": [{"n": 1, "section": "lead", "primitives": []}]}
    bundle = {"frames": [{"frame": {"frame_id": "a4"}, "plan": plan}]}
    fake = {
        "day": stem,
        "bundle": bundle,
        "cache_hit": False,
        "input_key": "a" * 64,
    }
    monkeypatch.setattr(page_png, "cached_compose", lambda *args, **kwargs: fake)
    monkeypatch.setattr(page_png, "engine_key", lambda: "e" * 64)
    monkeypatch.setattr(page_png, "style_sha256", lambda: "s" * 64)
    monkeypatch.setattr(page_png, "engine_sha", lambda: "sha")
    monkeypatch.setattr(page_png, "miss_reason", lambda *args, **kwargs: "no entry")
    report = {
        "pages": [
            {
                "n": 1,
                "path": "page-01.png",
                "printed": 0,
                "pictures": 0,
                "broken": 1,
                "missing": [],
            }
        ]
    }
    monkeypatch.setattr(page_png, "shoot", lambda **kwargs: report)
    before = _snapshot(corpus)
    code = page_png.main(
        [
            "--day",
            "2026-12-02",
            "--pages",
            "1",
            "--frames",
            "a4",
            "--no-cache",
            "--out",
            str(tmp_path / "out"),
            "--port",
            "4199",
        ]
    )
    printed = capsys.readouterr().out
    assert code == 1
    assert f"day     {stem} (measured/{stem}.json)" in printed
    expected = page_png.warm_command(page_png.Day(stem, measured, page_png.CORPUS / "measured"))
    assert expected in printed
    assert f"--days {stem}" in expected
    assert reel.corpus_days(measured, [stem]) == [stem]
    assert _snapshot(corpus) == before


def test_exact_real_stem_is_accepted_for_reel_warm_and_names_the_recovery_command(
    tmp_path: Path,
) -> None:
    corpus = tmp_path / "corpus"
    real = corpus / "real"
    _day(real, "live-2026-11-16")
    found = select_day("live-2026-11-16", roots=(real,), day_prefix_only=True)
    assert (found.stem, found.corpus_root, found.matched) == (
        "live-2026-11-16",
        real,
        "exact",
    )
    assert reel.corpus_days(real, ["live-2026-11-16"]) == ["live-2026-11-16"]
    day = page_png.resolve_day("live-2026-11-16", roots=(real,))
    command = page_png.warm_command(day)
    assert f"--corpus {real}" in command
    assert f"--measured {day.measured_dir}" in command
    assert "--days live-2026-11-16" in command


def test_loop_fallback_reads_the_cached_bundle_by_resolved_stem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import loop

    corpus = tmp_path / "corpus" / "real"
    _day(corpus, "day-2026-12-02")
    out = tmp_path / "out"
    out.mkdir()
    cached = {"frames": [{"frame": {"frame_id": "a4"}, "plan": None}], "editorial": {}}
    (out / "day-2026-12-02.json").write_text(json.dumps(cached), encoding="utf-8")
    monkeypatch.setattr(loop, "style_sha256", lambda: (_ for _ in ()).throw(ValueError("bad")))
    monkeypatch.setattr(loop, "load_style", lambda: (_ for _ in ()).throw(ValueError("bad")))
    seen: dict[str, dict] = {}
    monkeypatch.setattr(
        loop, "render_page", lambda _out, bundles, *a, **k: seen.update(bundles) or "<html>"
    )
    args = type(
        "Args",
        (),
        {
            "days": ["2026-12-02"],
            "out": str(out),
            "corpus": [str(corpus)],
            "cache": str(tmp_path / "cache"),
            "frames": ("a4",),
            "workers": 1,
            "port": "4399",
            "no_shoot": True,
        },
    )()
    loop.build(args)
    assert list(seen) == ["day-2026-12-02"]
