"""The review station's bundle: what it holds, what it refuses and where it lands.

The station is the owner's judge of the paper (§6 item 4) and the team's view after a
composer change, so the bundle must state what the engine did and never invent a page.
Nothing here is committed: one command builds every bundle into `harness-local/review/`,
and a test proves a fresh run builds each fixture edition.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.curated.contracts.style import Style
from app.curated.dev import real_cache, review
from app.curated.dev.review import (
    BUNDLES,
    CORPUS,
    INDEX_NAME,
    ROOT,
    SCHEMA_VERSION,
    answer_key,
    build_bundles,
    build_fixture_bundles,
    build_real_bundles,
    index_of,
    main,
    write_bundles,
)
from app.curated.editor import Edition
from app.curated.errors import Refusal
from app.curated.flow import FlowError, cuts_for
from app.curated.styles import load_style
from app.curated.typeset import MetricsError, OversetError
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_editor_corpus import requires_corpus

#: The seven mockup editions, and the rundown edition the fixture states beside them (§8.0).
FIXTURES = 8


@pytest.fixture(scope="module")
def fixture_bundles() -> Callable[[], dict[str, dict[str, Any]]]:
    """The fixed fixture editions, built once; every reader takes its own copy."""
    snapshot = build_fixture_bundles()

    def read() -> dict[str, dict[str, Any]]:
        return deepcopy(snapshot)

    return read


def test_fixture_readers_get_independent_copies(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """A reader that edits its copy cannot change what the next reader sees."""
    first = fixture_bundles()
    second = fixture_bundles()
    edition_id = next(iter(first))
    first[edition_id]["label"] = "changed by one reader"
    assert second[edition_id]["label"] != "changed by one reader"
    assert fixture_bundles()[edition_id]["label"] != "changed by one reader"


def test_house_corpus_readers_get_independent_copies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One composed corpus, many readers: a mutation cannot reach the source or a peer.

    The command and the tests both read the house corpus. They must share the one compose,
    not the mutable bundles: a reader that edits a page must not change what the next reader
    sees, whichever entry point it used.
    """
    source: dict[str, dict[str, Any]] = {
        "a-day": {
            "edition_id": "a-day",
            "label": "house",
            "frames": [{"plan": {"pages": [{"n": 1}]}}],
        }
    }
    composes: list[int] = []

    def one_compose(**_kwargs: Any) -> dict[str, Any]:
        composes.append(1)
        return deepcopy(source["a-day"])

    # A fresh cache per test: no derived corpus survives into another reader.
    monkeypatch.setattr(real_cache, "_house", None)
    # The corpus dirs are ambient process state too: `build_real_bundles` composes
    # nothing (and so calls no composer) when neither dir exists, which a wider run
    # or a corpus-less checkout can leave behind. An existing empty tmp dir states
    # the synthetic day's own ground: no `a-day.json`, so the day composes directly.
    monkeypatch.setattr(review, "CORPUS", tmp_path)
    monkeypatch.setattr(review, "REFETCHED", tmp_path)
    monkeypatch.setattr(review, "MEASURED", tmp_path)
    monkeypatch.setattr(review, "build_fixture_bundles", lambda **_kwargs: {})
    monkeypatch.setattr(review, "real_day_plans", lambda: [("a-day", None, [])])
    monkeypatch.setattr(review, "bundle_of", one_compose)

    # The composed bundles live in the process-lifetime snapshot too: a fake composer that
    # stayed there would hand a later reader a bundle with no `kind`, and only the file's
    # order would show it. `_house` is reset above, so the test leaves what it found.
    from_command = build_bundles()
    from_reader = build_real_bundles()
    assert len(composes) == 1, "the command and the reader must compose the corpus once"
    from_command["a-day"]["frames"][0]["plan"]["pages"].clear()
    assert from_reader["a-day"]["frames"][0]["plan"]["pages"] == [{"n": 1}]
    assert source["a-day"]["frames"][0]["plan"]["pages"] == [{"n": 1}]


def test_real_day_plans_loads_the_corpus_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Thirty-five callers share one load of the real days; none can edit a peer's pool.

    Building facts for every captured day takes about a minute. Every test that asked for
    one day rebuilt all of them, which looked like a hang; one process-lived read fixes
    the gate for all callers.
    """
    loads: list[str] = []

    def one_load(directory: Path, *, tag: str, desks: bool, **_kwargs: Any) -> list[Any]:
        loads.append(tag)
        return [("day", None, [object()])]

    # The disk cache would return plans from an earlier run and call nothing; this reads
    # the process-lifetime memoisation, which is what the test is about.
    monkeypatch.setattr(review, "cached_plans", lambda compute, **_kwargs: compute())
    monkeypatch.setattr(review, "_corpus_plans", one_load)
    review.real_day_plans.cache_clear()
    try:
        first = review.real_day_plans()
        second = review.real_day_plans()
        assert loads == ["", "-desks", "-refetched-desks"]
        assert [name for name, _, _ in first] == ["day"] * 3
        assert isinstance(first[0][2], tuple)
        assert first is second
    finally:
        review.real_day_plans.cache_clear()


def test_a_stated_day_supplies_its_source_desks_to_the_editor(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The station reads the desk map from the day file, not from the editor's guess.

    The name is one no capture has: `measured_day` prefers a measured overlay with the same
    file name, and `day-2026-11-30` has one in the shared corpus, which hid this file (a red
    for every worktree that shares the corpus, green in one that does not).
    """
    item = facts("a")
    monkeypatch.setattr(review, "_real_pool", lambda _items: [item])
    path = tmp_path / "day-2099-12-31.json"
    path.write_text(
        json.dumps(
            {
                "name": "day-2099-12-31",
                "items": [],
                "source_desks": {"src1": "news", "src2": "watching"},
            }
        )
    )
    chosen = review.PRESETS[review.DEFAULT_PRESET]
    stated = review._edition_from_path(path, desks=True, preset=chosen, label=review.DEFAULT_PRESET)
    assert stated.source_desks == {"src1": "news", "src2": "watching"}

    path.write_text(json.dumps({"name": "day-2099-12-31", "items": []}))
    unstated = review._edition_from_path(
        path, desks=True, preset=chosen, label=review.DEFAULT_PRESET
    )
    assert unstated.source_desks == {}


def test_an_unstated_real_day_says_so_on_its_pages() -> None:
    """An older day uses an empty map, and its loop-state check names the absence."""
    item = facts("a")
    day = edition(item, source_desks={})
    plan = edit(day)
    style = load_style()
    bundle = review.bundle_of(
        kind="real",
        style=style,
        plan=plan,
        facts={item.item_id: item},
        cuts=cuts_for(style),
        source_desks={},
        desks_stated=False,
    )
    assert bundle["source_desks"] == {}
    assert bundle["source_desks_stated"] is False
    codes = [
        finding["code"]
        for frame in bundle["frames"]
        if frame["plan"]
        for finding in frame["plan"]["findings"]
    ]
    assert "source_desks.unstated" in codes


def test_a_fresh_run_builds_every_fixture_edition() -> None:
    """The eight fixture editions (seven mockups and one rundown), in A4 and in the phone."""
    bundles = build_fixture_bundles()
    assert len(bundles) == FIXTURES
    for bundle in bundles.values():
        assert bundle["schema_version"] == SCHEMA_VERSION
        assert bundle["kind"] == "fixture"
        assert [frame["frame"]["frame_id"] for frame in bundle["frames"]] == ["a4", "phone"]


def test_a_frame_states_its_box_its_pages_or_its_refusal(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """A page plan is drawable, and a frame that refused says why (never a blank page)."""
    for bundle in fixture_bundles().values():
        for frame in bundle["frames"]:
            box = frame["frame"]
            assert set(box) >= {
                "frame_id",
                "width_px",
                "height_px",
                "columns_px",
                "gutter_px",
                "content",
                "columns",
            }
            gaps = box["gutter_px"] * (len(box["columns_px"]) - 1)
            assert box["content"]["w_px"] == sum(box["columns_px"]) + gaps
            assert box["columns"][0]["x_px"] == box["content"]["x_px"]
            if frame["refusal"] is None:
                assert frame["plan"]["pages"], f"{bundle['edition_id']} composed no page"
                assert frame["plan"]["frame_id"] == box["frame_id"]
            else:
                assert frame["plan"] is None


@requires_corpus
def test_the_reel_styles_the_day_the_product_routes() -> None:
    """The reel's one-day editor stamps the anime route, as the product call does."""
    day = review.one_day_edition("watching-2026-11-28", desks=True)
    assert day.plan.art.route is not None
    assert day.plan.art.route.route_id == "anime.grid"


def test_the_reel_edit_call_carries_the_product_style(monkeypatch: pytest.MonkeyPatch) -> None:
    """A reel edit without style is the fallback paper; fail loudly if it returns."""
    seen: dict[str, Any] = {}

    def spy(_edition: object, **kwargs: Any) -> object:
        seen.update(kwargs)
        return object()

    monkeypatch.setattr(review, "edit", spy)
    dummy = cast(Edition, SimpleNamespace(edition_id="guard", pool=[]))
    review._edited_day(dummy, "")
    style = seen.get("style")
    assert isinstance(style, Style)
    assert style.model_dump() == load_style().model_dump()
    assert seen["cut_rule"] == style.body_cut


def test_every_primitive_names_an_item_the_bundle_prints(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """The station prints a title for anything the page names, so the item table is whole."""
    for bundle in fixture_bundles().values():
        for frame in bundle["frames"]:
            for page in (frame["plan"] or {}).get("pages", []):
                for primitive in page["primitives"]:
                    item_id = primitive.get("item_id")
                    if item_id is None:
                        continue
                    assert item_id in bundle["items"], (
                        f"{bundle['edition_id']} page {page['n']} prints {item_id}, "
                        "and the bundle has no facts for it"
                    )


def test_every_placed_item_has_a_reason_the_style_can_print(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """`why is this here` has an answer for every feature, in the paper's own words.

    A rundown edition features nothing, so there is no reason for it to print (§8.0); every
    other edition's features carry reasons the style can say.
    """
    for bundle in fixture_bundles().values():
        if bundle["editorial"]["kind"] == "rundown":
            assert bundle["editorial"]["features"] == []
            continue
        features = bundle["editorial"]["features"]
        assert features
        for feature in features:
            assert feature["reasons"], feature["item_id"]
            for reason in feature["reasons"]:
                assert reason["code"] in bundle["reason_text"]
                assert set(reason) >= {"kind", "code", "params"}
                assert "{" not in _fill(bundle, reason["code"], reason["params"])


def test_the_index_counts_what_the_bundle_holds(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """The index is the station's front page: its counts must equal the pages behind it."""
    bundles = fixture_bundles()
    index = index_of(bundles)
    assert index["schema_version"] == SCHEMA_VERSION
    assert len(index["editions"]) == FIXTURES
    for entry in index["editions"]:
        bundle = bundles[entry["edition_id"]]
        for frame in bundle["frames"]:
            frame_id = frame["frame"]["frame_id"]
            pages = len(frame["plan"]["pages"]) if frame["plan"] is not None else None
            assert entry["pages"][frame_id] == pages
        assert entry["findings"] == len(bundle["findings"])
        assert entry["private"] is False


def test_a_synthetic_real_day_is_private_in_the_index(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real day stays private in the index; the fixtures beside it stay public.

    The real day is a copy of one fixture, so this checks the classification consumer
    without composing the private corpus.
    """
    fixtures = build_fixture_bundles()
    day = deepcopy(next(iter(fixtures.values())))
    day["kind"] = "real"
    day["edition_id"] = "synthetic-real-day"

    def one_real_day(**_kwargs: Any) -> dict[str, dict[str, Any]]:
        return {day["edition_id"]: day}

    # Reuse the template's fixture compose; only the corpus is synthetic.
    monkeypatch.setattr(review, "build_fixture_bundles", lambda **_kwargs: dict(fixtures))
    monkeypatch.setattr(review, "build_real_bundles", one_real_day)
    index = index_of(build_bundles())
    entries = {entry["edition_id"]: entry for entry in index["editions"]}

    assert len(entries) == FIXTURES + 1
    assert entries[day["edition_id"]]["kind"] == "real"
    assert entries[day["edition_id"]]["private"] is True
    assert [entry["private"] for entry in entries.values() if entry["kind"] == "fixture"] == [
        False
    ] * FIXTURES


def test_the_private_days_are_marked_private_in_the_same_index() -> None:
    """One index, both kinds: the owner reads the real days beside the fixtures."""
    bundles = build_bundles()
    index = index_of(bundles)
    private = [entry for entry in index["editions"] if entry["private"]]
    if not CORPUS.is_dir():
        assert private == []
        assert len(index["editions"]) == FIXTURES
        return
    assert private, "the corpus is here, so its days belong in the index"
    for entry in private:
        assert entry["kind"] == "real"
        assert bundles[entry["edition_id"]]["kind"] == "real"


def test_the_critic_judges_every_composed_frame(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """The station's findings are the critic's, and the plan keeps the cost it charged.
    A composed edition may be clean, so a count is not the assertion: what is, is that the
    critic ran on every frame, priced it, and pinned every finding it made. One clean
    edition is a good day; seven would mean the judge stopped looking.
    """
    earned = 0
    for bundle in fixture_bundles().values():
        critic = bundle["critic"]
        assert critic["status"] == "present", critic.get("note")
        assert critic["entry"] == "app.curated.critic.critique"
        assert isinstance(critic["badness"], float)
        assert isinstance(critic["by_rule"], dict)
        for frame in bundle["frames"]:
            frame_id = frame["frame"]["frame_id"]
            assert frame["plan"]["badness"] == pytest.approx(critic["frames"][frame_id]["badness"])
            assert frame["report"]["pages"] == len(frame["plan"]["pages"])
            pinned = [f for f in bundle["findings"] if f["frame_id"] == frame_id]
            earned += len(pinned)
            for finding in pinned:
                assert finding["source"] in {"plan", "critic"}
                assert isinstance(finding["page_n"], int)
                assert finding["page_n"] <= len(frame["plan"]["pages"])
    assert earned, "the tree still earns findings: a critic that reports none is broken"


@pytest.mark.parametrize(
    "error",
    [
        FlowError("the body holds a `image` block: step 2 pours nothing"),
        MetricsError("cut `newsreader-400-opsz16` has no advance for '🔔'"),
        OversetError("`Saturday—but` is 348.04 px, wider than the 342 px measure"),
    ],
)
def test_a_refused_compose_is_a_refusal_with_its_reason(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """A page the engine cannot pour is shown as the reason, never dropped or faked.

    Every way `compose` declines an input lands in one clause: an unmeasurable character
    and an unbreakable word are `Refusal`s (lane C's `errors.py`), and the pour's own
    `FlowError` joins them when it derives from the same type.
    """
    assert isinstance(error, (Refusal, FlowError))

    def refuse(**_kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr("app.curated.dev.review.compose", refuse)
    bundle = next(iter(build_fixture_bundles().values()))
    refusals = [frame["refusal"] for frame in bundle["frames"]]
    assert refusals == [str(error)] * 2
    assert all(frame["plan"] is None for frame in bundle["frames"])
    assert index_of({bundle["edition_id"]: bundle})["editions"][0]["refusal"]


def test_the_answer_key_marks_an_edition_when_it_is_saved(
    tmp_path: Path, fixture_bundles: Callable[[], dict[str, dict[str, Any]]]
) -> None:
    """A marked day says which item leads and which ones the owner picked."""
    answers = tmp_path / "answers.json"
    bundle = next(iter(fixture_bundles().values()))
    answers.write_text(
        json.dumps(
            {
                "schema": 1,
                "days": [
                    {
                        "day": bundle["edition_id"],
                        "lead": "the-lead",
                        "features": ["the-lead", "another"],
                    }
                ],
            }
        )
    )
    key = answer_key(answers)
    assert key[bundle["edition_id"]]["lead"] == "the-lead"
    assert answer_key(tmp_path / "absent.json") == {}


def test_writing_is_idempotent_and_writes_the_index(
    tmp_path: Path, fixture_bundles: Callable[[], dict[str, dict[str, Any]]]
) -> None:
    """The command is safe to re-run, and its index is one of the files it writes."""
    bundles = fixture_bundles()
    first = write_bundles(bundles, tmp_path)
    assert [path.name for path in first][-1] == INDEX_NAME
    assert len(first) == FIXTURES + 1
    written = {path.name: path.read_text() for path in first}
    again = write_bundles(bundles, tmp_path)
    assert {path.name: path.read_text() for path in again} == written
    assert json.loads((tmp_path / INDEX_NAME).read_text()) == index_of(bundles)
    assert write_bundles({}, tmp_path / "empty")[0].name == INDEX_NAME


def test_the_command_writes_both_kinds_where_it_says(tmp_path: Path) -> None:
    """`--out` is one directory, and the index there names every edition it wrote."""
    main(["--out", str(tmp_path)])
    index = json.loads((tmp_path / INDEX_NAME).read_text())
    assert len(index["editions"]) == len(list(tmp_path.glob("*.json"))) - 1
    kinds = {entry["edition_id"]: entry["kind"] for entry in index["editions"]}
    expected = {"fixture", "real"} if CORPUS.is_dir() else {"fixture"}
    assert set(kinds.values()) == expected
    for edition_id, entry in kinds.items():
        document = json.loads((tmp_path / f"{edition_id}.json").read_text())
        assert document["kind"] == entry


def test_nothing_the_station_writes_is_tracked() -> None:
    """Private sources' text is in these bundles: the directory is outside git."""
    assert BUNDLES == ROOT / "harness-local" / "review"
    assert ROOT / "frontend" not in BUNDLES.parents, "a bundle under frontend/ would ship"


def test_a_real_day_is_a_bundle_of_its_own_kind() -> None:
    """Each captured day, when the corpus is here: the editor's plan, in both frames."""
    bundles = build_real_bundles()
    if not bundles:
        pytest.skip("the private corpus is not in this clone")
    for bundle in bundles.values():
        assert bundle["kind"] == "real"
        assert bundle["inputs"]["reader_name"] == "Dhruv"
        assert bundle["inputs"]["preset"]["time"] in {"short", "medium", "long"}
        editorial = bundle["editorial"]
        if editorial["kind"] == "rundown":
            # A day with nothing to feature states that it is a rundown edition (§8.0): no
            # lead, no features, every item a rundown row.
            assert editorial["lead"] is None
            assert editorial["features"] == []
            assert editorial["counts"]["rundown"] >= 1
        else:
            assert editorial["lead"] in {f["item_id"] for f in editorial["features"]}
        refused = [frame for frame in bundle["frames"] if frame["refusal"] is not None]
        assert len(refused) in {0, 2}, "one frame refusing alone would be surprising"


def _fill(bundle: dict[str, Any], code: str, params: dict[str, Any]) -> str:
    """A reason's sentence with its values in it, as the edition prints it."""
    says = bundle["reason_text"][code]["says"]
    for name, value in params.items():
        says = says.replace("{" + name + "}", str(value))
    return says


def test_exhibit_refusal_preserves_prose_and_adds_a_structured_cause(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.curated.flow.errors import ExhibitPlateTooTall

    def refuse(**_kwargs: Any) -> Any:
        raise ExhibitPlateTooTall("private prose")

    monkeypatch.setattr("app.curated.dev.review.compose", refuse)
    bundle = next(iter(build_fixture_bundles().values()))
    for frame in bundle["frames"]:
        assert frame["refusal"] == "private prose"
        assert frame["refusal_cause"] == {
            "kind": "composer",
            "code": "curated-failed",
            "params": {"stage": "compose", "error": "exhibit_plate_too_tall"},
        }
