"""A measured round is a promise about its numbers, and it refuses rather than fall back silently.

Found at `1bd07a9` (`TASK-DK0292`): the DOM on disk named plan `f46ee5b8`, the code had moved, and
`build.py --measured` bound **zero** block heights and planned from estimates anyway. Every table
produced from such a run is estimate-pass data wearing a measured label, and page counts were quoted
from two of them.

So `--measured` is enforced here, not documented: the round refuses **before it writes anything**,
naming the snapshot, both plan digests, the surface it drew on, and the command that re-probes. The
estimate pass is untouched and says what it is.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from tests import test_slice_build_cache as cache

ROOT = Path(__file__).resolve().parents[2]


def _material() -> dict:
    """The frozen `sparse` material: real, tiny, and legal in both boxes.

    Invented prose is not enough here: the stance's measure has a floor, and a two-paragraph day
    is refused by it at 390px — a real question about the choice, not this round's subject.
    """
    path = ROOT / "harness-local" / "freeze" / "sparse" / "material.json"
    if not path.exists():
        from pytest import skip

        skip("harness-local/freeze/sparse is absent: the private corpus is git-ignored")
    return json.loads(path.read_text())


def _rigged(tmp_path: Path) -> tuple[Path, Path]:
    """A `ROOT`/`OUT` pair with a snapshot whose DOM names a plan that no longer stands."""
    root = tmp_path
    out = root / "harness-local" / "slice" / "out"
    snapshot = out / "probe"
    snapshot.mkdir(parents=True)
    for shape in ("a4", "phone"):
        (snapshot / f"plan-{shape}.json").write_text(json.dumps({"stands": shape}))
        (snapshot / f"dom-{'1440' if shape == 'a4' else '390'}.json").write_text(
            json.dumps(
                {
                    "plan_path": f"/harness-local/slice/out/probe/plan-{shape}.json",
                    "plan_sha256": "0" * 64,
                    "surface_sha256": "1" * 64,
                    "pages": [],
                }
            )
        )
    return root, out


def test_a_measured_round_refuses_and_names_both_digests(tmp_path, monkeypatch):
    """Falsifier 1: the refusal names the snapshot, both plan digests, and what to run."""
    build = cache.load_build()
    root, out = _rigged(tmp_path)
    monkeypatch.setattr(build, "ROOT", root)
    monkeypatch.setattr(build, "OUT", out)
    measured = {
        "heights": {},
        "devices": {},
        "furniture": {},
        "pages": {},
        "unverified": {
            "a4": [
                {
                    "page": None,
                    "field": "plan",
                    "why": "the DOM names no plan that still hashes to its digest",
                }
            ]
        },
    }
    rows = build.measured_refusals("probe", measured)
    assert len(rows) == 2, "both shapes are named, bound or not"
    drawn = "0" * 64
    stands = hashlib.sha256((out / "probe" / "plan-a4.json").read_bytes()).hexdigest()
    a4 = next(row for row in rows if "probe a4:" in row)
    assert drawn[:12] in a4, "the plan the DOM drew"
    assert stands[:12] in a4, "the plan that stands now"
    assert "1" * 12 in a4, "the surface it drew on"
    assert "probe-dom.mjs" in a4 and "1440" in a4, "the command that fixes it"
    assert "no block height was bound" in next(row for row in rows if "probe phone:" in row)


def test_a_round_that_can_bind_every_shape_does_not_refuse(tmp_path, monkeypatch):
    """The valid case: a DOM that binds is a measured round, with a count and not a claim."""
    build = cache.load_build()
    root, out = _rigged(tmp_path)
    monkeypatch.setattr(build, "ROOT", root)
    monkeypatch.setattr(build, "OUT", out)
    measured = {"heights": {"a4": {0: 41.0, 1: 68.0}, "phone": {0: 54.0}}, "unverified": {}}
    assert build.measured_refusals("probe", measured) == []
    label = build.pass_label("probe", measured, use_measured=True)
    assert "2 a4" in label and "1 phone" in label, label
    assert "measured pass" in label


def test_the_estimate_pass_still_runs_and_says_what_it_is(tmp_path, monkeypatch, capsys):
    """Falsifier 3: no `--measured`, a working build, and every number labelled an estimate."""
    build = cache.load_build()
    _root, out = _rigged(tmp_path)
    # `ROOT` stays the repository: the estimate pass reads the surface's own source to hash the
    # shape derivation, and only the artifacts belong in the temporary directory here.
    monkeypatch.setattr(build, "OUT", out)
    material = tmp_path / "material.json"
    material.write_text(json.dumps(_material()))
    code = build.main(["--material", str(material), "--snapshot-name", "probe"])
    printed = capsys.readouterr()
    assert "estimate pass" in printed.out, printed.out[-400:]
    assert code in (0, 1), "the estimate pass is a build, not a refusal"
    assert (out / "probe" / "plan-a4.json").is_file(), "it wrote the plan it planned"


def test_a_refused_round_writes_nothing(tmp_path, monkeypatch, capsys):
    """Falsifier 4: the exit is before the first write, so the directory is untouched."""
    build = cache.load_build()
    root, out = _rigged(tmp_path)
    monkeypatch.setattr(build, "ROOT", root)
    monkeypatch.setattr(build, "OUT", out)
    before = {path.name: path.stat().st_mtime_ns for path in (out / "probe").iterdir()}
    material = tmp_path / "material.json"
    material.write_text(json.dumps(_material()))
    code = build.main(["--measured", "--material", str(material), "--snapshot-name", "probe"])
    assert code == build.MEASURED_REFUSED
    after = {path.name: path.stat().st_mtime_ns for path in (out / "probe").iterdir()}
    assert after == before, "a refused round wrote something"
    assert set(after) == {"plan-a4.json", "plan-phone.json", "dom-1440.json", "dom-390.json"}
    printed = capsys.readouterr()
    assert "refused before writing" in printed.err
    assert "0" * 12 in printed.err and "probe-dom.mjs" in printed.err


def test_a_miss_names_the_page_the_field_and_both_values():
    """A refusal that says "these blocks, fragments and devices together" hides its own cause.

    The closest plan page is the one holding these blocks, so the miss names that page, the field
    it disagrees about, and the two values — the difference between re-probing and re-paginating
    (`TASK-DK0299`).
    """
    build = cache.load_build()
    from app.composition.intent.folding import PageIdentity, head_digests
    from app.composition.intent.geometry import box

    identity = PageIdentity(
        blocks=((0, "a"), (1, "b")),
        role="reading",
        box=box("a4").as_dict(),
        head=head_digests("Be outside for the sunrise", "A deck", "A byline"),
    )
    drawn = build.DrawnPage(
        blocks=(0, 1),
        fragments=(),
        devices=(),
        head=head_digests("Be outside for the sunrise", "", ""),
    )
    message = build._miss({9: identity}, drawn)
    assert message.startswith("head:"), message
    assert "plan page 9" in message, message
    assert "deck" in message and "byline" in message, "the differing lines are named"
    assert "title" not in message, "the line that agrees is not blamed"
    assert "blocks: no plan page holds" in build._miss({}, drawn), "an unheld page says so"


# 7 · a block drawn twice is one drawing; a block split is two pieces (TASK-DK0306)
def test_a_block_drawn_twice_in_full_costs_its_height_once() -> None:
    """A plan whose ranges overlap draws one block on two pages, and both rows say `part: null`.

    Summing them counted the block twice, so the next measured pass charged a page for heights
    the browser never drew: every page held two rows and 565px of charge. The block costs one
    drawing — the taller of the two.
    """
    build = cache.load_build()
    drawn = {
        "pages": [
            {"id": "page-1", "blocks": [{"block": 0, "height": 90, "cost": 101.7}]},
            {"id": "page-9", "blocks": [{"block": 0, "height": 90, "cost": 101.7}]},
            {"id": "page-2", "blocks": [{"block": 6, "height": 352.4, "cost": 352.4}]},
            {"id": "page-9b", "blocks": [{"block": 6, "height": 237.6, "cost": 237.6}]},
        ]
    }
    assert build.block_costs(drawn) == {0: 101.7, 6: 352.4}, "one drawing, not two"


def test_a_continued_paragraph_costs_both_of_its_pieces() -> None:
    """The rule the fix must not lose: `part: 1` and `part: 2` are one block's two halves."""
    build = cache.load_build()
    drawn = {
        "pages": [
            {"id": "page-1", "blocks": [{"block": 8, "height": 67.5, "cost": 67.5, "part": 1}]},
            {"id": "page-2", "blocks": [{"block": 8, "height": 67.5, "cost": 79.2, "part": 2}]},
        ]
    }
    assert build.block_costs(drawn) == {8: 146.7}, "both halves, not the last one"


def test_every_page_charges_the_blocks_its_ranges_cover() -> None:
    """The invariant, with heights as the input and the plan as the output.

    A page's `used_px` is the cost of the blocks its own `ranges` cover, plus the display repeat
    it prints. The heights are set here, not read back from the plan, so the assertion cannot
    agree with itself: change a page's ranges and the charge must move with them.
    """
    from app.composition.intent import build_intent, surface_plan

    material = _material()
    heights = {block: 40.0 + 17.0 * block for block in range(60)}
    for shape in ("a4", "phone"):
        plan = surface_plan(build_intent(material, shape=shape, heights=heights), shape=shape)
        for page in plan["pages"]:
            covered = {i for r in page.get("ranges") or () for i in range(r["start"], r["end"])}
            charged = round(sum(heights.get(block, 0.0) for block in covered), 1)
            # Two things a page charges that are not the whole blocks its ranges cover: a display
            # repeat it prints, and the share of a paragraph it continues (`part` on the row). Both
            # are stated by the page; without either, the charge is the covered blocks and nothing
            # else — which is what the doubled heights of TASK-DK0306 broke.
            stated = any(region.get("repeat") for region in page.get("regions") or ()) or any(
                row.get("part")
                for region in page.get("regions") or ()
                for row in (region.get("blocks") or {}).get("body") or ()
            )
            delta = round(float(page.get("used_px") or 0.0) - charged, 1)
            assert stated or delta == 0.0, (
                shape,
                page["number"],
                sorted(covered),
                charged,
                page.get("used_px"),
            )


def test_a_page_box_states_no_grid_and_a_stanced_plan_still_binds(tmp_path: Path) -> None:
    """The box is width, height, margins, content, font, line; the grid is `pages[].grid`.

    `PageBox.as_dict()` carried `columns`, and the stance's body grid changed it: a plan
    then said 2 while `A4` said 1, `plan_refusal` compares every field of the box, and
    every measured round was refused from TASK-DK0298 Phase B to DK0316. One author for
    the count — `furniture.page_grid` — and the box keeps its measure.
    """
    from app.composition.intent import slice_report
    from app.composition.intent.geometry import A4, PHONE

    build = cache.load_build()
    for shape, box in (("a4", A4), ("phone", PHONE)):
        assert "columns" not in box.as_dict(), f"{shape}: the box states the grid"
    fixture = ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json"
    material = json.loads(fixture.read_text())
    slice_report(
        material,
        snapshot="probe",
        origin="",
        out_dir=tmp_path,
        surface_dir=ROOT / "scripts" / "slice" / "surface",
        write=True,
    )
    for shape in ("a4", "phone"):
        plan = json.loads((tmp_path / "probe" / f"plan-{shape}.json").read_text())
        assert "columns" not in (plan.get("geometry") or {}), "the plan's box states the grid"
        assert build.plan_refusal(plan, material, shape) is None, "a stanced plan binds"
        # And a grid on the pages is still stated, by its one author.
        assert any(page.get("grid") for page in plan["pages"]), "the pages state their grid"


# 8 · a round that binds part of a shape says so (TASK-DK0318)
def _dom(rows: Any, pages: int = 1) -> dict:
    """A drawn document from `(block, height)` rows, split over `pages` pages."""
    per_page = max(1, len(rows) // pages)
    pages_rows = [rows[i : i + per_page] for i in range(0, len(rows), per_page)] or [[]]
    return {
        "pages": [
            {"id": f"page-{index}", "blocks": [
                {"block": block, "height": height, "cost": height} for block, height in chunk
            ]}
            for index, chunk in enumerate(pages_rows, start=1)
        ]
    }


def _with_doms(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, doms: dict[str, Any]) -> Any:
    """`build` pointed at a snapshot whose DOMs are `doms` ({'1440': doc, '390': doc})."""
    build = cache.load_build()
    out = tmp_path / "out"
    (out / "probe").mkdir(parents=True, exist_ok=True)
    for width, doc in doms.items():
        (out / "probe" / f"dom-{width}.json").write_text(json.dumps(doc))
    monkeypatch.setattr(build, "OUT", out)
    return build


def test_a_partial_measurement_is_named_with_both_counts(tmp_path, monkeypatch) -> None:
    """Falsifier 1: three blocks drawn, two costed — the round says 2 of 3, by shape."""
    build = _with_doms(
        tmp_path, monkeypatch, {"1440": _dom([(0, 120.0), (1, None), (2, 80.0)])}
    )
    flags = build.measure_flags("probe", {})
    assert len(flags) == 1, flags
    assert "partial measurement" in flags[0] and "2 of 3" in flags[0], flags[0]
    assert "probe a4" in flags[0]


def test_a_complete_measurement_says_nothing(tmp_path, monkeypatch) -> None:
    """Falsifier 2: every drawn block costed — no flag, and the label carries both counts."""
    build = _with_doms(tmp_path, monkeypatch, {"1440": _dom([(0, 120.0), (1, 60.0)])})
    assert build.measure_flags("probe", {}) == []
    label = build.pass_label("probe", {}, use_measured=True)
    assert "2/2 a4" in label, label


def test_a_shape_that_binds_nothing_still_refuses(tmp_path, monkeypatch) -> None:
    """Falsifier 3: the DK0292 refusal is untouched — zero costed blocks is not a partial round."""
    build = _with_doms(tmp_path, monkeypatch, {"1440": _dom([(0, None), (1, None)])})
    assert build.measure_flags("probe", {}) == [], "a refusal is not also a flag"
    refusals = build.measured_refusals("probe", {"heights": {}, "unverified": {}})
    assert refusals, "a round that binds nothing must still refuse"


def test_the_counts_come_from_the_doms_rows_not_the_plans_pages(tmp_path, monkeypatch) -> None:
    """Falsifier 4: one page, four blocks, five rows — drawn 4, rows 5, pages 1."""
    rows = [(0, 100.0), (1, 50.0), (1, 60.0), (2, 40.0), (3, 30.0)]
    build = _with_doms(tmp_path, monkeypatch, {"1440": _dom(rows)})
    drawn = json.loads((tmp_path / "out" / "probe" / "dom-1440.json").read_text())
    coverage = build.measure_coverage(drawn)
    assert coverage == {"drawn": 4, "bound": 4, "rows": 5}, coverage
    assert len(drawn["pages"]) == 1, "the page count is not the denominator"
