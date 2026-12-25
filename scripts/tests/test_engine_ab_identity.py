from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import engine_ab  # noqa: E402  # pyrefly: ignore[missing-import]
import engine_ab_compose as machine  # noqa: E402  # pyrefly: ignore[missing-import]
import engine_ab_index as artefact  # noqa: E402  # pyrefly: ignore[missing-import]
import engine_ab_page as view  # noqa: E402  # pyrefly: ignore[missing-import]


def _text(
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    words: str = "line 0",
    role: str = "body",
    item: str = "i-1",
) -> dict[str, Any]:
    return {
        "type": "text",
        "role": role,
        "x_px": x,
        "y_px": y,
        "w_px": w,
        "h_px": h,
        "size_px": 17,
        "line_px": 24,
        "item_id": item,
        "lines": [{"text": words, "width_px": w - 1}],
        "numbers": [],
    }


def _page(
    n: int,
    primitives: list[dict[str, Any]],
    *,
    role: str = "body",
    section: str = "",
    desk: str = "",
    feats: tuple[str, ...] = (),
    blocks: tuple[dict[str, Any], ...] = (),
) -> dict[str, Any]:
    return {
        "n": n,
        "role": role,
        "section": section,
        "desk": desk,
        "feats": list(feats),
        "blocks": list(blocks),
        "rids": [],
        "refs": {},
        "shape": None,
        "slack_px": 0,
        "primitives": primitives,
    }


def _page_body(words: str = "body", *, n: int = 1, **kwargs: Any) -> dict[str, Any]:
    return _page(n, [_text(40, 400, 700, 120, words=words)], **kwargs)


def _engine(
    tmp_path: Path,
    label: str,
    pages: list[dict[str, Any]],
    *,
    pin: float | None = None,
    desks: bool = True,
) -> machine.Engine:
    slug = machine.slug_for(desks, pin)
    out = tmp_path / "shots" / slug
    (out / "a4").mkdir(parents=True, exist_ok=True)
    plan = {"scale_step": pin or 0.0, "pages": pages}
    for page in pages:
        (out / "a4" / f"page-{page['n']:02d}.png").write_bytes(b"png")
    (out / "plan.json").write_text(json.dumps(plan))
    return machine.Engine(
        label=label,
        day="live-2026-11-16",
        desks=desks,
        pin=pin,
        plan=plan,
        composes=1,
        seconds=1.0,
        peak_mb=1.0,
        cache_hit=False,
        fresh=False,
        out=out,
    )


def _pair(a: machine.Engine, b: machine.Engine) -> artefact.Pair:
    return artefact.Pair(title="t", a=a, b=b, changes=artefact.classify_identity(a.pages, b.pages))


def test_identity_match_reports_a_renumbered_page_as_moved_diagnostic() -> None:
    before = [
        _page(
            2,
            [
                _text(40, 400, 700, 120, words="body"),
                _text(0, 0, 20, 20, words="2", role="folio", item=""),
            ],
            section="article",
            desk="news",
            feats=("f-1",),
        )
    ]
    after = [
        _page(
            5,
            [
                _text(40, 400, 700, 120, words="body"),
                _text(0, 0, 20, 20, words="5", role="folio", item=""),
            ],
            section="article",
            desk="news",
            feats=("f-1",),
        )
    ]
    rows = artefact.classify_identity(before, after)
    assert [row.kind for row in rows] == ["page_moved"]
    assert rows[0].a_n == 2 and rows[0].b_n == 5
    assert rows[0].space == (None, None)
    assert "f-1" in rows[0].identity
    assert "2" in rows[0].text and "5" in rows[0].text


def test_a_pure_page_number_shift_passes_an_identical_claim(tmp_path: Path) -> None:
    before = _engine(tmp_path, "A", [_page_body(n=2, feats=("f-1",))])
    after = _engine(tmp_path, "B", [_page_body(n=5, feats=("f-1",))], pin=-0.5)
    pair = _pair(before, after)
    assert pair.pages_differ == 0
    assert pair.changed == []
    assert [row.kind for row in pair.moved] == ["page_moved"]
    good = [artefact.Control(first=before, second=after, identical=True, differing=[], compared=1)]
    result = artefact.verdict([pair], good, "identical")
    assert result.code == 0
    assert "1 page-number shift" in result.line


def test_identity_match_reports_added_and_removed_pages_by_identity() -> None:
    before = [_page_body(n=2, feats=("f-a",))]
    after = [_page_body(n=2, feats=("f-b",))]
    rows = artefact.classify_identity(before, after)
    assert sorted(row.kind for row in rows) == ["page_added", "page_removed"]
    removed = next(row for row in rows if row.kind == "page_removed")
    added = next(row for row in rows if row.kind == "page_added")
    assert removed.a_n == 2 and removed.b_n is None
    assert added.a_n is None and added.b_n == 2
    assert "f-a" in removed.identity and "f-b" in added.identity


def test_identity_match_refuses_ambiguous_duplicate_identity_and_keeps_both_sides() -> None:
    first = _page_body("alpha", n=2, section="more")
    second = _page_body("beta", n=3, section="more")
    after = _page_body("gamma", n=2, section="more")
    rows = artefact.classify_identity([first, second], [after])
    assert len(rows) == 3
    assert {row.kind for row in rows} == {"page_ambiguous"}
    before_sides = {row.a_n for row in rows if row.a_n is not None}
    after_sides = {row.b_n for row in rows if row.b_n is not None}
    assert before_sides == {2, 3}
    assert after_sides == {2}
    assert all(not (row.a_n is not None and row.b_n is not None) for row in rows)


def test_identity_match_aligns_content_across_an_intra_identity_insertion() -> None:
    before = [
        _page_body("a", n=2, section="more"),
        _page_body("b", n=3, section="more"),
    ]
    after = [
        _page_body("c", n=2, section="more"),
        _page_body("a", n=3, section="more"),
        _page_body("b", n=4, section="more"),
    ]
    rows = artefact.classify_identity(before, after)
    kinds = sorted(row.kind for row in rows)
    assert kinds == ["page_added", "page_moved", "page_moved"]
    moved = sorted((row.a_n, row.b_n) for row in rows if row.kind == "page_moved")
    assert moved == [(2, 3), (3, 4)]
    added = next(row for row in rows if row.kind == "page_added")
    assert added.a_n is None and added.b_n == 2


def test_identity_match_reports_a_unique_changed_page_as_changed(tmp_path: Path) -> None:
    before = [_page_body("old", n=2, feats=("f-1",))]
    after = [_page_body("new", n=5, feats=("f-1",))]
    rows = artefact.classify_identity(before, after)
    assert len(rows) == 1
    row = rows[0]
    assert row.kind not in ("identical", "page_moved", "page_added", "page_removed")
    assert row.a_n == 2 and row.b_n == 5
    assert "5" in row.text and "2" in row.text
    moved = _pair(
        _engine(tmp_path, "A", before),
        _engine(tmp_path, "B", after, pin=-0.5),
    )
    assert [one.kind for one in moved.changed] == [row.kind]


def test_identity_match_uses_role_desk_section_feature_and_blocks() -> None:
    same_words = "same"
    pairs = [
        (
            _page_body(same_words, n=1, role="cover", section="cover"),
            _page_body(same_words, n=1, role="contents", section="contents"),
        ),
        (_page_body(same_words, n=1, desk="news"), _page_body(same_words, n=1, desk="world")),
        (
            _page_body(same_words, n=1, section="article"),
            _page_body(same_words, n=1, section="mixed"),
        ),
        (_page_body(same_words, n=1, feats=("f-1",)), _page_body(same_words, n=1, feats=("f-2",))),
        (
            _page_body(
                same_words,
                n=1,
                section="exhibit",
                blocks=({"group_id": "g", "item_id": "i-a", "part": 1, "of_parts": 1},),
            ),
            _page_body(
                same_words,
                n=1,
                section="exhibit",
                blocks=({"group_id": "g", "item_id": "i-b", "part": 1, "of_parts": 1},),
            ),
        ),
    ]
    for before, after in pairs:
        rows = artefact.classify_identity([before], [after])
        assert sorted(row.kind for row in rows) == ["page_added", "page_removed"]


def test_identity_match_handles_repeated_identical_content_without_ambiguity() -> None:
    before = [
        _page_body("same", n=2, feats=("f-1",)),
        _page_body("same", n=3, feats=("f-1",)),
    ]
    after = [
        _page_body("same", n=4, feats=("f-1",)),
        _page_body("same", n=5, feats=("f-1",)),
    ]
    rows = artefact.classify_identity(before, after)
    assert sorted((row.kind, row.a_n, row.b_n) for row in rows) == [
        ("page_moved", 2, 4),
        ("page_moved", 3, 5),
    ]


def test_contents_normalization_masks_every_pure_digit_line_as_a_documented_limit() -> None:
    before = [
        _page(
            2,
            [_text(0, 0, 20, 20, words="3", role="label", item="")],
            role="contents",
            section="contents",
        )
    ]
    after = [
        _page(
            2,
            [_text(0, 0, 20, 20, words="97", role="label", item="")],
            role="contents",
            section="contents",
        )
    ]
    rows = artefact.classify_identity(before, after)
    assert [row.kind for row in rows] == ["identical"]


def test_contents_normalization_still_reports_a_non_digit_text_change() -> None:
    before = [
        _page(
            2,
            [_text(0, 0, 700, 120, words="News", role="body", item="")],
            role="contents",
            section="contents",
        )
    ]
    after = [
        _page(
            2,
            [_text(0, 0, 700, 120, words="World", role="body", item="")],
            role="contents",
            section="contents",
        )
    ]
    rows = artefact.classify_identity(before, after)
    assert [row.kind for row in rows] == ["figures_repriced"]


def test_identity_match_reads_real_plan_fixture_and_flags_a_shift() -> None:
    demo = json.loads(
        gzip.decompress((SCRIPTS.parent / "backend/tests/fixtures/plan_demo.json.gz").read_bytes())
    )
    pages = demo["pages"]
    shifted = []
    for page in pages:
        clone = json.loads(json.dumps(page))
        clone["n"] = page["n"] + 2
        for primitive in clone["primitives"]:
            if primitive.get("role") == "folio":
                for line in primitive.get("lines") or []:
                    if line.get("text") == str(page["n"]):
                        line["text"] = str(clone["n"])
        shifted.append(clone)
    rows = artefact.classify_identity(pages, shifted)
    assert rows
    assert all(row.kind == "page_moved" for row in rows), [row.kind for row in rows]
    assert all(row.a_n is not None and row.b_n == row.a_n + 2 for row in rows)


def test_index_html_uses_each_sides_page_number_for_a_moved_row(tmp_path: Path) -> None:
    a = _engine(tmp_path, "A", [_page_body(n=2, feats=("f-1",))])
    b = _engine(tmp_path, "B", [_page_body(n=3, feats=("f-1",))], pin=-0.5)
    pair = _pair(a, b)
    html = view.index_html(
        engines=[a, b],
        pairs=[pair],
        costs=artefact.costs([a, b], {}),
        notes=[],
    )
    assert 'class="row moved"' in html
    assert 'src="shots/desks-ladder/a4/page-02.png"' in html
    assert 'src="shots/desks-pin-0.5/a4/page-03.png"' in html
    assert "shots/desks-ladder/a4/page-03.png" not in html
    assert "shots/desks-pin-0.5/a4/page-02.png" not in html
    assert 'data-kind="page_moved"' in html


def test_index_html_keeps_ambiguous_rows_one_sided(tmp_path: Path) -> None:
    a = _engine(tmp_path, "A", [_page_body("alpha", n=2, section="more")])
    b = _engine(tmp_path, "B", [_page_body("beta", n=2, section="more")], pin=-0.5)
    changes = [
        artefact.PageChange(
            2, "page_ambiguous", "ambiguous identity", a_n=2, b_n=None, identity="more#1"
        ),
        artefact.PageChange(
            2, "page_ambiguous", "ambiguous identity", a_n=None, b_n=2, identity="more#1"
        ),
    ]
    html = view.index_html(
        engines=[a, b],
        pairs=[artefact.Pair(title="t", a=a, b=b, changes=changes)],
        costs=artefact.costs([a, b], {}),
        notes=[],
    )
    assert html.count('data-kind="page_ambiguous"') == 2
    assert 'src="shots/desks-ladder/a4/page-02.png"' in html
    assert 'src="shots/desks-pin-0.5/a4/page-02.png"' in html


def test_render_saved_round_trips_identity_rows_and_both_page_numbers(tmp_path: Path) -> None:
    engines = [
        {
            "label": "A",
            "slug": "desks-ladder",
            "day": "live-2026-11-16",
            "desks": True,
            "pin": None,
            "step": 0.0,
            "pages": 1,
            "composes": 1,
            "seconds": 1.0,
            "peak_mb": 1.0,
            "cache_hit": False,
            "fresh": False,
            "variant": "",
        },
        {
            "label": "B",
            "slug": "desks-pin-0.5",
            "day": "live-2026-11-16",
            "desks": True,
            "pin": -0.5,
            "step": -0.5,
            "pages": 1,
            "composes": 1,
            "seconds": 1.0,
            "peak_mb": 1.0,
            "cache_hit": False,
            "fresh": False,
            "variant": "",
        },
    ]
    (tmp_path / "costs.json").write_text(
        json.dumps({"schema": "tdt.engine-ab.costs.v1", "pictures": {}, "engines": engines})
    )
    (tmp_path / "changes.json").write_text(
        json.dumps(
            {
                "schema": "tdt.engine-ab.changes.v2",
                "frame": "a4",
                "match": "identity",
                "claim": {"code": 0, "line": "ok"},
                "notes": [],
                "pairs": [
                    {
                        "title": "t",
                        "a": "desks-ladder",
                        "b": "desks-pin-0.5",
                        "rows": [
                            {
                                "n": 3,
                                "kind": "page_moved",
                                "text": "same content moved",
                                "a_n": 2,
                                "b_n": 3,
                                "identity": "body|news|article|f-1#1",
                                "a_space": None,
                                "b_space": None,
                            },
                            {
                                "n": 4,
                                "kind": "page_ambiguous",
                                "text": "ambiguous",
                                "a_n": None,
                                "b_n": 4,
                                "identity": "body|-|more|-#1",
                                "a_space": None,
                                "b_space": None,
                            },
                        ],
                    }
                ],
                "pixel_changed": [],
                "controls": [],
            }
        )
    )
    assert engine_ab.render_saved(tmp_path) == 0
    html = (tmp_path / "index.html").read_text()
    assert 'src="shots/desks-ladder/a4/page-02.png"' in html
    assert 'src="shots/desks-pin-0.5/a4/page-03.png"' in html
    assert 'data-kind="page_moved"' in html
    assert html.count('data-kind="page_ambiguous"') == 1


def test_pairs_for_defaults_to_identity_matching(tmp_path: Path) -> None:
    a = _engine(tmp_path, "A", [_page_body(n=2, feats=("f-1",))])
    b = _engine(tmp_path, "B", [_page_body(n=3, feats=("f-1",))], pin=-0.5)
    pairs = artefact.pairs_for([a, b], a, None)
    assert len(pairs) == 1
    assert [row.kind for row in pairs[0].moved] == ["page_moved"]
    assert pairs[0].pages_differ == 0


def test_the_command_keeps_exact_matching_as_an_explicit_mode() -> None:
    parser = engine_ab._argument_parser()
    assert parser.parse_args(["--day", "d"]).match == "identity"
    assert parser.parse_args(["--day", "d", "--match", "exact"]).match == "exact"
    before = [_page_body("a", n=1, feats=("f-1",)), _page_body("b", n=2, feats=("f-2",))]
    after = [_page_body("b", n=1, feats=("f-2",))]
    rows = artefact.classify(before, after)
    assert [row.n for row in rows] == [1, 2]
    assert rows[1].kind == "page_removed"
