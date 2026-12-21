"""The desk paper's truth pins: the exact GAP-71/72 days and the cut items in More."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from app.curated.contracts.page_plan import PagePlan
from app.curated.critic import check
from app.curated.critic.rules.membership import once
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow import compose
from app.curated.probes import review
from app.curated.probes.review import CORPUS, MEASURED
from app.curated.styles import load_style
from tests.test_curated_more import STYLE as BUSY_STYLE
from tests.test_curated_more import _busy_plan

STYLE = load_style()
ROOT = Path(__file__).resolve().parents[2]
PICTURES = Path(__file__).resolve().parent / "fixtures" / "curated_desk_paper_truth_pictures.json"


@pytest.fixture(scope="module")
def station_cache(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("station")


def _day(name: str):
    day = review.one_day_edition(name, desks=True)
    return day.plan, {item.item_id: item for item in day.pool}


def test_the_gap_days_print_every_desk_item_once_on_the_sheet() -> None:
    import pytest

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent: NOT MEASURED")
    for name in ("fullstory-2026-11-16", "live-2026-11-16"):
        plan, by_id = _day(name)
        for frame in ("a4", "phone"):
            paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id=frame)
            assert not once(Context.of(paper, plan, by_id, STYLE)), f"{name}/{frame}"


BAND_GROUPS = ("preview:band:", "band:", "preview:band-rows:")
BASE_PHONE_SLACK = 2718


def _fixture_pictures(root: Path) -> Path:
    manifest = json.loads(PICTURES.read_text())
    pictures = root / "pictures"
    pictures.mkdir(parents=True, exist_ok=True)
    for address in manifest["served"]:
        digest = hashlib.sha256(address.encode()).hexdigest()
        (pictures / f"{digest}.jpg").write_bytes(b"")
    return pictures


def _withheld_key(name: str, manifest: dict) -> str:
    from compose_days import engine_key, input_key, resolve_day_input, style_sha256

    from app.curated.contracts.absence import stem

    entry = resolve_day_input(name, CORPUS, MEASURED)
    return input_key(
        day=name,
        engine_sha=engine_key(),
        corpus_sha256=entry.corpus_sha256,
        overlay_sha256=entry.overlay_sha256,
        style_sha256_value=style_sha256(),
        desks=True,
        strict=True,
        selected_role=entry.selected_role,
        selected_filename=entry.selected_filename,
        selected_sha256=entry.selected_sha256,
        cannot_serve={stem(address) for address in manifest["withheld"]},
    )


def _station_frame(name: str, frame_id: str, *, withheld: bool = True, cache_root: Path):
    sys.path.insert(0, str(ROOT / "scripts" / "edition_reel"))
    from compose_days import cached_compose, engine_key, style_sha256

    manifest = json.loads(PICTURES.read_text())
    result = cached_compose(
        name,
        corpus_dir=CORPUS,
        measured_dir=MEASURED,
        engine_sha=engine_key(),
        style_hash=style_sha256(),
        cache_dir=cache_root / "compose",
        desks=True,
        picture_cache=_fixture_pictures(cache_root) if withheld else None,
    )
    if withheld:
        assert manifest["day"] == name, (manifest["day"], name)
        assert result["input_key"] == _withheld_key(name, manifest), (
            "the withheld picture capability moved from the tracked manifest"
        )
    frame = next(one for one in result["bundle"]["frames"] if one["frame"]["frame_id"] == frame_id)
    return PagePlan.model_validate(frame["plan"])


def _band_ids(page) -> set[str]:
    return {
        one.item_id
        for one in page.primitives
        if (one.group_id or "").startswith(BAND_GROUPS) and one.item_id
    }


def _text(primitive) -> str:
    return "".join(line.text for line in primitive.lines)


def test_the_fullstory_phone_gap_takes_its_band_from_more_and_strips_the_row(
    station_cache: Path,
) -> None:
    import pytest

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent: NOT MEASURED")
    plan, by_id = _day("fullstory-2026-11-16")
    paper = _station_frame("fullstory-2026-11-16", "phone", cache_root=station_cache)
    page = next(one for one in paper.pages if one.n == 9)
    bands = _band_ids(page)
    assert bands, "phone p9 fills its foot gap from More"
    labels = [one.lines[0].text for one in page.primitives if one.role == "label" and one.lines]
    assert any(text.startswith("From More") for text in labels), labels
    assert page.slack_px == 18, page.slack_px
    assert len(paper.pages) == 36, len(paper.pages)
    slack = sum(one.slack_px for one in paper.pages)
    assert slack == 1391 and slack <= BASE_PHONE_SLACK, (slack, BASE_PHONE_SLACK)
    assert max(one.slack_px for one in paper.pages) == 309
    chosen = next(one for one in paper.findings if one.code == "arrangement.chosen")
    name = str(chosen.params["name"])
    assert "news@briefing_lead" in name, name
    assert "news@crowned_cast" not in name, name
    assert not [one for one in paper.findings if one.code == "layout.desk_crowned"]
    p23 = next(one for one in paper.pages if one.n == 23)
    assert p23.slack_px == 26 and not _band_ids(p23), (p23.slack_px, _band_ids(p23))
    printed = {
        one.item_id or one.picture_item_id
        for other in paper.pages
        for one in other.primitives
        if one.item_id or one.picture_item_id
    }
    assert len(printed) == 39, len(printed)
    assert not once(Context.of(paper, plan, by_id, STYLE)), "the banded story prints once"
    more = {
        one.item_id
        for other in paper.pages
        for one in other.primitives
        if (one.group_id or "").startswith("more:") and one.item_id
    }
    assert not (bands & more), bands & more
    assert all(
        item not in bands
        for other in paper.pages
        if other.section == "more"
        for item in (*other.rids, *other.refs)
    ), "the stripped More row is gone from More's rids and refs too"
    assert all(
        other.refs[item] == page.n for other in paper.pages for item in bands if item in other.refs
    ), "a remaining reference points to the band's page"
    warm = _station_frame("fullstory-2026-11-16", "phone", withheld=False, cache_root=station_cache)
    warm_page = next(one for one in warm.pages if one.n == 9)
    assert _band_ids(warm_page), "the all-pictures production pass also bands p9"
    assert warm_page.slack_px <= 60, warm_page.slack_px
    assert not once(Context.of(warm, plan, by_id, STYLE)), "the warm pass prints each story once"
    wide = _station_frame("fullstory-2026-11-16", "a4", cache_root=station_cache)
    wide_bands = [
        (one.n, one.slack_px, len(_band_ids(one))) for one in wide.pages if _band_ids(one)
    ]
    assert wide_bands == [(11, 18, 2), (16, 18, 1)], wide_bands
    assert len(wide.pages) == 19, len(wide.pages)
    assert sum(one.slack_px for one in wide.pages) == 424
    assert [(one.n, one.slack_px) for one in wide.pages if one.slack_px > 600] == []
    assert not once(Context.of(wide, plan, by_id, STYLE)), "a4 also prints each story once"


def test_the_stripped_more_page_restates_its_counts_numbering_fit_and_air(
    station_cache: Path,
) -> None:
    import pytest

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent: NOT MEASURED")
    paper = _station_frame("fullstory-2026-11-16", "phone", cache_root=station_cache)
    pages = [one for one in paper.pages if one.section == "more"]
    rows = [one for page in pages for one in page.rids]
    count = len(rows)
    assert count == 7
    assert all(
        (move.params.get("rows") or 0) == len(page.rids)
        for page in pages
        for move in page.fit
        if move.code == "fit.more_last_page"
    )
    numbers = [
        _text(one)
        for page in pages
        for one in page.primitives
        if (one.group_id or "").startswith("more:number:")
    ]
    assert numbers == [f"{index:02d}" for index in range(1, count + 1)], numbers
    head = [one for one in pages[0].primitives if one.group_id == "more:head"]
    assert any(f"{count} items from 3 sources and 1 desk" in _text(one) for one in head)
    assert all("9 items" not in _text(one) for one in head)
    counts = []
    for page in pages:
        primitives = list(page.primitives)
        for index, one in enumerate(primitives):
            if one.role != "body" or one.group_id or one.item_id or index + 1 >= len(primitives):
                continue
            following = primitives[index + 1]
            if following.role != "body" or following.group_id or following.item_id:
                continue
            if _text(following).isdigit() and _text(one) not in ("More", "continued"):
                counts.append(int(_text(following)))
    assert 0 not in counts, counts
    assert counts[0] == count, counts
    assert sum(counts[1:]) == count, counts
    contents = [
        _text(one)
        for page in paper.pages
        if page.section != "more"
        for one in page.primitives
        if "in More" in _text(one) and "continues" not in _text(one) and "neither" not in _text(one)
    ]
    assert contents, "the front states its More count"
    assert all("9 in More" not in text for text in contents), contents
    assert any(f"{count} in More" in text for text in contents), contents
    assert [page.slack_px for page in pages] == [90, 54]


def test_the_sitting_days_do_not_print_more_than_their_sitting() -> None:
    import pytest

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent: NOT MEASURED")
    for name in ("live-2026-11-28-events", "live-2026-11-28"):
        plan, by_id = _day(name)
        paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
        assert not [
            row for row in check(paper, plan, by_id, STYLE) if row.code == "length.over_sitting"
        ], name


def test_the_withheld_pins_do_not_read_the_ambient_picture_cache(
    tmp_path: Path, station_cache: Path, monkeypatch
) -> None:
    import pytest

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent: NOT MEASURED")
    manifest = json.loads(PICTURES.read_text())
    assert manifest["served"] == []
    assert len(manifest["withheld"]) == 14
    absent = tmp_path / "ambient-absent"
    empty = tmp_path / "ambient-empty"
    empty.mkdir()
    partial = tmp_path / "ambient-partial"
    partial.mkdir()
    warm = tmp_path / "ambient-warm"
    warm.mkdir()
    unrelated = tmp_path / "ambient-34-like"
    unrelated.mkdir()
    for index, address in enumerate(manifest["withheld"]):
        digest = hashlib.sha256(address.encode()).hexdigest()
        if index == 0:
            (partial / f"{digest}.jpg").write_bytes(b"")
        (warm / f"{digest}.jpg").write_bytes(b"")
    for index in range(33):
        digest = hashlib.sha256(f"unrelated-{index}".encode()).hexdigest()
        (unrelated / f"{digest}.jpg").write_bytes(b"")
    for ambient in (absent, empty, partial, warm, unrelated):
        monkeypatch.setitem(globals(), "PICTURE_CACHE", ambient)
        paper = _station_frame("fullstory-2026-11-16", "phone", cache_root=station_cache)
        page = next(one for one in paper.pages if one.n == 9)
        assert page.slack_px == 18, (ambient.name, page.slack_px)


def test_a_briefings_cut_stories_wait_in_more_with_handles() -> None:
    plan, facts = _busy_plan()
    paper = compose(style=BUSY_STYLE, plan=plan, facts=facts)
    handles = {
        part.item_id
        for page in paper.pages
        for part in page.primitives
        if (part.group_id or "").startswith("more:desk:") and part.role == "title"
    }
    left = set(plan.ledger.numbers["desk.news.left"].item_ids)
    assert left and handles & left
