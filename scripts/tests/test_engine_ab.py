"""Falsifiers for the engine comparison: the classifier, the pin, the index, the cache wall.

The command's failure modes are the expensive kind. A classifier that calls every difference
"identical" turns 30 of 42 into 0 of 42 and the owner reads the opposite recommendation; a pin
routed through `cached_compose` writes an experimental paper under the shipped style's cache key
and every later lane draws it; a pin built by mutating the shared style's list repins every
composition after it in the same process.

These tests use synthetic page dicts and a fake composer, never a real compose: the shot and the
cost are proved by the command's own run, and the corpus is not a fixture.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, cast

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import engine_ab  # noqa: E402  # pyrefly: ignore[missing-import]
import engine_ab_compose as machine  # noqa: E402  # pyrefly: ignore[missing-import]
import engine_ab_index as artefact  # noqa: E402  # pyrefly: ignore[missing-import]
import engine_ab_page as view  # noqa: E402  # pyrefly: ignore[missing-import]
import page_png  # noqa: E402  # pyrefly: ignore[missing-import]

# --------------------------------------------------------------------------- fixtures


def _text(
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    size: float = 17,
    lines: int = 3,
    role: str = "body",
    item: str = "i-1",
    words: str = "line 0",
) -> dict:
    return {
        "type": "text",
        "role": role,
        "x_px": x,
        "y_px": y,
        "w_px": w,
        "h_px": h,
        "size_px": size,
        "line_px": size * 1.4,
        "item_id": item,
        "lines": [
            {"text": words if one == 0 else f"line {one}", "width_px": w - 1}
            for one in range(lines)
        ],
        "numbers": [{"value": 22.5, "key": "read-min"}] if words != "line 0" else [],
    }


def _picture(x: int, y: int, w: int, h: int, *, item: str = "i-1") -> dict:
    return {
        "type": "picture",
        "role": "picture",
        "x_px": x,
        "y_px": y,
        "w_px": w,
        "h_px": h,
        "picture_item_id": item,
        "src": "https://example.test/a.jpg",
    }


def _page(n: int, primitives: list[dict]) -> dict:
    return {"n": n, "role": "article", "section": "article", "desk": "", "primitives": primitives}


def _pair(before: dict | None, after: dict | None, n: int = 1) -> artefact.PageChange:
    return artefact.classify_page(before, after, n=n)


def _plan(pages: int, *, step: float = 0.0, picture: int = 200) -> dict:
    """A frame's plan: `pages` pages of one story with a picture and three lines of body."""
    return {
        "scale_step": step,
        "pages": [
            _page(
                one,
                [
                    _picture(40, 60, picture, picture, item=f"i-{one}"),
                    _text(40, 500, 700, 120, item=f"i-{one}"),
                ],
            )
            for one in range(1, pages + 1)
        ],
    }


def _result(pages: int = 2, *, step: float = 0.0, day: str = "live-2026-11-16") -> dict:
    return {
        "day": day,
        "bundle": {
            "frames": [
                {"frame": {"frame_id": "a4"}, "plan": _plan(pages, step=step)},
                {"frame": {"frame_id": "phone"}, "plan": _plan(max(1, pages // 2), step=step)},
            ]
        },
        "timings": {"compose": 1.0},
        "pages": {"a4": pages},
    }


def _day(tmp_path: Path) -> page_png.Day:
    corpus = tmp_path / "corpus"
    corpus.mkdir(exist_ok=True)
    return page_png.Day("live-2026-11-16", corpus, corpus)


# --------------------------------------------------------------------------- T1 the taxonomy


def test_classify_reports_every_kind() -> None:
    """One synthetic pair per class lands in that class, and no class swallows another."""
    base = _page(
        1,
        [
            _picture(40, 60, 200, 300),
            _text(40, 400, 700, 120, item="i-1"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    other_item = _page(
        1,
        [
            _picture(40, 60, 200, 300, item="i-9"),
            _text(40, 400, 700, 120, item="i-9"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    reordered = _page(
        1,
        [
            _text(40, 600, 700, 120, item="i-2"),
            _picture(40, 60, 200, 300),
            _text(40, 400, 700, 120, item="i-1"),
        ],
    )
    rescaled = _page(
        1,
        [
            _picture(40, 60, 200, 300),
            _text(40, 400, 700, 120, size=16, item="i-1"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    reformed = _page(
        1,
        [
            _picture(40, 60, 200, 300),
            _text(40, 400, 700, 120, size=24, role="heading", item="i-1"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    moved = _page(
        1,
        [
            _picture(40, 60, 200, 300),
            _text(40, 410, 700, 132, item="i-1"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    wider = _page(
        1,
        [
            _picture(40, 60, 230, 326),
            _text(40, 400, 700, 120, item="i-1"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    priced = _page(
        1,
        [
            _picture(40, 60, 200, 300),
            _text(40, 400, 700, 120, item="i-1", words="22½ min"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )
    repriced = _page(
        1,
        [
            _picture(40, 60, 200, 300),
            _text(40, 400, 700, 120, item="i-1", words="22 min"),
            _text(40, 600, 700, 120, item="i-2"),
        ],
    )

    shifted = _page(2, base["primitives"])
    ambiguous_left = _page(1, other_item["primitives"])
    ambiguous_right = _page(1, moved["primitives"])
    landed = {
        "page_added": _pair(None, base),
        "page_removed": _pair(base, None),
        "page_moved": artefact.classify_identity([base], [shifted])[0],
        "page_ambiguous": artefact.classify_identity([base, ambiguous_left], [ambiguous_right])[0],
        "items_changed": _pair(base, other_item),
        "items_reordered": _pair(base, reordered),
        "type_rescaled": _pair(base, rescaled),
        "reflowed": _pair(base, moved),
        "pictures_rescaled": _pair(base, wider),
        # the reader's own bytes found this one: a step reprices the preview words, and no box moves
        "figures_repriced": _pair(priced, repriced),
        "identical": _pair(base, json.loads(json.dumps(base))),
    }
    assert set(landed) == set(artefact.KINDS), "a class the table can print has no test"
    for kind, row in landed.items():
        assert row.kind == kind, f"{kind} landed in {row.kind}"
        assert len(row.text) > 20, f"the {kind} row prints no sentence a reader can act on"
    assert "22" in landed["figures_repriced"].text
    # a heading replacing a paragraph is a form change, and the row must say so
    sentence = artefact.classify_page(base, reformed, n=1).text
    assert artefact.classify_page(base, reformed, n=1).kind == "type_rescaled"
    assert "heading 24 px" in sentence and "was body 17 px" in sentence, sentence
    assert "->" not in sentence, "an ASCII arrow is not the paper's vocabulary"


def test_a_changed_row_carries_the_numbers_it_changed() -> None:
    """The brief's rule: a row says which parameter moved and by how much, never `differs` alone."""
    base = _page(1, [_picture(40, 60, 200, 300), _text(40, 400, 700, 120)])
    wider = _page(1, [_picture(40, 60, 230, 326), _text(40, 400, 700, 120)])
    row = _pair(base, wider)
    assert "200x300" in row.text and "230x326" in row.text, row.text
    assert "px" in row.text
    assert row.n == 1


def test_classify_pairs_pages_by_their_number_and_keeps_the_longer_list() -> None:
    """ "30 of 42 pages differ" needs the 42 on the table, not just the 30."""
    before = [_page(1, [_text(0, 0, 10, 10)]), _page(2, [_text(0, 0, 10, 10)])]
    after = [
        _page(1, [_text(0, 0, 10, 10)]),
        _page(2, [_text(0, 5, 10, 10)]),
        _page(3, [_text(0, 0, 10, 10)]),
    ]
    rows = artefact.classify(before, after)
    assert [row.n for row in rows] == [1, 2, 3]
    assert [row.kind for row in rows] == ["identical", "reflowed", "page_added"]


# --------------------------------------------------------------------------- T2 the cache wall


def test_pinned_run_never_touches_the_shared_cache(tmp_path: Path, monkeypatch) -> None:
    """A pinned paper is never written under the shipped style's key, and never read from it.

    The ladder run may use `cached_compose` (it is the shipped paper). A pin goes straight to
    `compose_one(restyle=…)`, which takes no cache directory: routing a pin through the cache is
    what this test forbids, and it is the one mistake that would poison every later lane.
    """
    shared = tmp_path / "shared-compose-cache"
    monkeypatch.setattr(machine, "DEFAULT_COMPOSE_CACHE", shared)
    seen: dict[str, list] = {"cached": [], "one": []}

    def fake_cached(day: str, **kwargs):
        seen["cached"].append(kwargs)
        return _result(30)

    def fake_one(day: str, **kwargs):
        seen["one"].append(kwargs)
        return _result(30)

    monkeypatch.setattr(machine, "cached_compose", fake_cached)
    monkeypatch.setattr(machine, "compose_one", fake_one)
    day = _day(tmp_path)

    ladder = machine.compose_engine(
        day, label="A · desks · ladder", desks=True, pin=None, out=tmp_path / "out"
    )
    assert len(seen["cached"]) == 1 and not seen["one"], "the ladder run reads the shipped cache"
    assert ladder.composes == 0, "the fake composer counted no composition"

    pinned = machine.compose_engine(
        day, label="B · desks · pin -0.5", desks=True, pin=-0.5, out=tmp_path / "out"
    )
    assert len(seen["cached"]) == 1, "a pinned engine made a cache call"
    assert len(seen["one"]) == 1, "a pinned engine did not go straight to the composer"
    assert callable(seen["one"][0]["restyle"]), "the pin never reached the composer"
    assert "cache_dir" not in seen["one"][0], "compose_one took a cache directory"
    assert not shared.exists() or not list(shared.iterdir()), "a pin wrote into the shared cache"
    assert pinned.step == 0.0 and len(pinned.pages) == 30


def test_the_control_engine_composes_without_reading_the_shared_cache(
    tmp_path: Path, monkeypatch
) -> None:
    """A shot twice is only a control when the second shot did not read the first one's bundle."""
    seen: list[Path] = []

    def fake_cached(day: str, **kwargs):
        seen.append(Path(kwargs["cache_dir"]))
        return _result(30)

    monkeypatch.setattr(machine, "cached_compose", fake_cached)
    day = _day(tmp_path)
    machine.compose_engine(
        day, label="A · desks · ladder", desks=True, pin=None, out=tmp_path / "out"
    )
    control = machine.compose_engine(
        day, label="A · shot twice", desks=True, pin=None, out=tmp_path / "out", fresh=True
    )
    assert seen[0] == machine.DEFAULT_COMPOSE_CACHE
    assert seen[1] != machine.DEFAULT_COMPOSE_CACHE, "the control read the shared cache"
    assert control.fresh is True and control.cache_hit is False


# --------------------------------------------------------------------------- T3 the pin's shape


def test_pin_reaches_the_composer_as_a_one_step_ladder() -> None:
    """The pin is a copy with one step, never an edit of the style the caller handed in.

    `Style` is frozen but its lists are not (`styles/__init__.py:117`): a pin written as
    `style.fit.scale_steps[:] = [step]` would repin every composition after it in the process,
    silently, and the day's second engine would be measured against the first engine's pin.
    """
    from app.curated.styles import load_style

    style = load_style()
    before = list(style.fit.scale_steps)
    assert len(before) > 1, "the shipped ladder has one step: this test would prove nothing"

    pinned = machine.pin_style(0.5)(style)

    assert pinned.fit.scale_steps == [0.5]
    assert pinned is not style
    assert style.fit.scale_steps == before, "the pin mutated the style it was handed"
    assert load_style().fit.scale_steps == before, "a later composition inherits the pin"
    assert pinned.fit.slack_max_px == style.fit.slack_max_px, "the pin changed more than the ladder"


def test_counted_counts_the_compositions_one_run_asked_for() -> None:
    """`comp` is `book._compose_at` calls, the fit lane's own unit, so the ratio is comparable."""
    from app.curated.flow import book

    calls = {"n": 0}

    def compose(*_args, **_kwargs):
        calls["n"] += 1
        return f"plan-{calls['n']}"

    original = book._compose_at
    with machine.counted(compose) as meter:
        # The counter is about calls, not about the engine's signature: cast, so this test
        # proves "every composition is counted" and not "the composer takes two arguments".
        wrapped = cast(Any, book._compose_at)
        assert wrapped(1, 2) == "plan-1"
        assert wrapped(3) == "plan-2"
    assert meter.composes == 2
    assert book._compose_at is original, "the counter left the engine patched"
    assert meter.seconds >= 0 and meter.peak_mb > 0


# --------------------------------------------------------------------------- T4/T5 the index


def _engine(
    tmp_path: Path,
    label: str,
    pages: int,
    *,
    step: float,
    desks: bool,
    pin: float | None = None,
    picture: int = 200,
    composes: int = 100,
) -> machine.Engine:
    slug = machine.slug_for(desks, pin)
    out = tmp_path / "shots" / slug
    (out / "a4").mkdir(parents=True, exist_ok=True)
    plan = _plan(pages, step=step, picture=picture)
    for page in plan["pages"]:
        (out / "a4" / f"page-{page['n']:02d}.png").write_bytes(b"png")
    (out / "plan.json").write_text(json.dumps(plan))
    return machine.Engine(
        label=label,
        day="live-2026-11-16",
        desks=desks,
        pin=pin,
        plan=plan,
        composes=composes,
        seconds=20.0,
        peak_mb=900.0,
        cache_hit=False,
        fresh=False,
        out=out,
    )


def test_index_pairs_every_page_and_marks_only_changed_ones(tmp_path: Path) -> None:
    """A page row exists for every page of the longer paper, and only a real change is marked."""
    a = _engine(tmp_path, "A · desks · ladder", 4, step=-0.5, desks=True)
    b = _engine(tmp_path, "B · desks · pin -0.5", 4, step=-0.5, desks=True, pin=-0.5, picture=230)
    # page 2 identical, the rest rescaled: the row set is the max, and the marking is per row.
    b.plan["pages"][1] = a.plan["pages"][1]
    changes = artefact.classify(a.plan["pages"], b.plan["pages"])
    html = view.index_html(
        engines=[a, b],
        pairs=[artefact.Pair(title="desks", a=a, b=b, changes=changes)],
        costs=artefact.costs([a, b], {}),
        notes=[],
        control=None,
    )
    assert a.label in html and b.label in html
    assert html.count('class="row changed"') == 3, "three of four pages changed"
    assert html.count('class="row same"') == 1, "the identical page is not marked"
    assert html.count('class="page"') == 4, "one row per page of the longer paper"
    assert 'id="only-changed"' in html, "a reviewer of 42 pages wants the changed ones"
    assert html.count('data-kind="pictures_rescaled"') == 3, "every row states its kind"
    assert "pictures_rescaled" in html


def test_a_day_that_composed_twice_names_both_papers(tmp_path: Path) -> None:
    """One corpus day, two compositions: a label keyed on the day alone names them the same."""
    desked = _engine(tmp_path, "A · desks · ladder", 3, step=-0.5, desks=True)
    free = _engine(tmp_path, "A · desk-free · ladder", 3, step=1.0, desks=False, picture=250)
    assert desked.label != free.label
    assert free.slug != desked.slug
    html = view.index_html(
        engines=[desked, free],
        pairs=[
            artefact.Pair(
                title="desk-free",
                a=free,
                b=free,
                changes=artefact.classify(free.plan["pages"], free.plan["pages"]),
            )
        ],
        costs=artefact.costs([desked, free], {}),
        notes=[],
        control=None,
    )
    assert "desk-free" in html and "desks" in html
    assert html.count("live-2026-11-16") >= 2, "the day's name does not identify a paper alone"


def test_the_slug_of_a_pin_says_which_step_it_pinned() -> None:
    """Two pinned runs of one day differ by their step, so their shot folders must differ."""
    assert machine.slug_for(True, None) == "desks-ladder"
    assert machine.slug_for(False, None) == "deskfree-ladder"
    assert machine.slug_for(True, -0.5) == "desks-pin-0.5"
    assert machine.slug_for(False, 1.0) == "deskfree-pin+1"
    assert (
        len(
            {
                machine.slug_for(True, None),
                machine.slug_for(True, -0.5),
                machine.slug_for(True, 1.0),
            }
        )
        == 3
    )


def test_the_control_is_the_first_thing_the_index_states(tmp_path: Path) -> None:
    """`0 of 30 differ` is unfalsifiable until the shooter is proved to draw the same PNG twice."""
    a = _engine(tmp_path, "A · desks · ladder", 2, step=-0.5, desks=True)
    again = _engine(tmp_path, "A · shot twice", 2, step=-0.5, desks=True)
    html = view.index_html(
        engines=[a, again],
        pairs=[],
        costs=artefact.costs([a, again], {}),
        notes=[],
        controls=[artefact.Control(first=a, second=again, identical=True, differing=[])],
    )
    assert html.index("shot twice") < html.index(a.label), "the control comes before the pairs"
    assert "byte-identical" in html


def test_a_broken_picture_is_named_with_its_page(tmp_path: Path, monkeypatch) -> None:
    """A holed page is named, never silently shot: the run says which page and which picture."""

    def fake_shoot(**_kwargs):
        return {
            "pages": [
                {
                    "n": 1,
                    "path": str(tmp_path / "a4/page-01.png"),
                    "printed": 2,
                    "pictures": 2,
                    "broken": 0,
                    "missing": [],
                },
                {
                    "n": 2,
                    "path": str(tmp_path / "a4/page-02.png"),
                    "printed": 0,
                    "pictures": 1,
                    "broken": 1,
                    "missing": [{"hash": "abc123", "name": "The last ferry"}],
                },
            ]
        }

    monkeypatch.setattr(page_png, "shoot", fake_shoot)
    engine = _engine(tmp_path, "A · desks · ladder", 2, step=-0.5, desks=True)
    report = machine.shoot_engine(engine, pictures=tmp_path / "pics", port=1, root=tmp_path)
    assert report.holed == [(2, "The last ferry")], "the holed page is named with its picture"


# --------------------------------------------------------------------------- the instrument


def test_the_command_accepts_the_flags_the_doc_names(tmp_path: Path) -> None:
    """The instrument's surface is what the doc and `make engine-ab` type: a rename breaks it."""
    parsed = engine_ab._argument_parser().parse_args(
        [
            "--day",
            "live-2026-11-16",
            "--also-desk-free",
            "--pin",
            "1",
            "--restyle",
            "fit.scale_steps=[-0.5]",
            "--expect",
            "identical",
            "--pages",
            "1,9",
            "--out",
            str(tmp_path),
        ]
    )
    assert parsed.pin == 1.0 and parsed.also_desk_free is True
    assert parsed.restyle == ["fit.scale_steps=[-0.5]"]
    assert parsed.expect == "identical" and parsed.pages == "1,9"
    names = {action.dest for action in engine_ab._argument_parser()._actions}
    assert {"day", "pin", "restyle", "expect", "also_desk_free", "pages", "out"} <= names


def test_a_parameter_that_is_not_json_fails_before_a_forty_second_compose() -> None:
    """A malformed `--restyle` must cost a parser error, not a composition of the day.

    Parsed here rather than through `main`: a test that reaches `main` with a *valid* parameter
    composes a real day (measured: 24 MB of sheets and a network warm in one afternoon).
    """
    with pytest.raises(SystemExit) as refused:
        engine_ab._restyles(["fit.scale_steps=[0"])
    assert "not JSON" in str(refused.value)
    with pytest.raises(SystemExit) as wanted:
        engine_ab._restyles(["fit.scale_steps"])
    assert "PATH=JSON" in str(wanted.value)
    assert engine_ab._restyles(["fit.scale_steps=[-0.5]"]) == [("fit.scale_steps", [-0.5])]


def test_two_frames_in_one_run_is_refused() -> None:
    """Two frames are two papers, and a page-by-page pair across them means nothing."""
    with pytest.raises(SystemExit) as refused:
        engine_ab.main(["--day", "live-2026-11-16", "--frames", "a4,phone"])
    assert "one frame per run" in str(refused.value)


def test_any_style_parameter_can_be_the_b() -> None:
    """A restyle is data: validated, applied to a copy, and the shipped ladder is untouched."""
    from pydantic import ValidationError

    from app.curated.styles import load_style

    style = load_style()
    shipped = list(style.fit.scale_steps)
    restyled = machine.restyle_style("fit.scale_steps", [-1.0])(style)
    assert restyled.fit.scale_steps == [-1.0]
    assert style.fit.scale_steps == shipped, "the restyle mutated the style it was handed"
    assert load_style().fit.scale_steps == shipped

    with pytest.raises(KeyError) as missing:
        machine.restyle_style("fit.no_such_parameter", 1)(style)
    assert "fit.no_such_parameter" in str(missing.value), (
        "a typo must name the path it could not find"
    )

    with pytest.raises(ValidationError):
        machine.restyle_style("fit.scale_steps", "not-a-list")(style)


def _pair_of(a: machine.Engine, b: machine.Engine) -> artefact.Pair:
    return artefact.Pair(title="t", a=a, b=b, changes=artefact.classify(a.pages, b.pages))


def test_the_verdict_tests_the_claim_it_was_given(tmp_path: Path) -> None:
    """`identical` is a lane's identity claim, `control` is the instrument's own, `none` neither."""
    a = _engine(tmp_path, "A · desks · ladder", 3, step=-0.5, desks=True)
    same = _engine(tmp_path, "B · desks · pin -0.5", 3, step=-0.5, desks=True, pin=-0.5)
    other = _engine(tmp_path, "C · desks · pin +1", 3, step=1.0, desks=True, pin=1.0, picture=300)
    good = [artefact.Control(first=a, second=same, identical=True, differing=[], compared=3)]
    bad = [artefact.Control(first=a, second=same, identical=False, differing=[2], compared=3)]
    # one failing control is enough: the two day classes are two papers, both must be proved
    mixed = good + bad

    assert artefact.verdict([_pair_of(a, same)], good, "identical").code == 0
    assert artefact.verdict([_pair_of(a, other)], good, "identical").code == 1
    assert artefact.verdict([_pair_of(a, other)], good, "none").code == 0
    assert artefact.verdict([_pair_of(a, same)], bad, "control").code == 1
    # an unfalsifiable zero is not a proof: a failed control fails the identity claim too
    assert artefact.verdict([_pair_of(a, same)], bad, "identical").code == 1
    assert artefact.verdict([_pair_of(a, same)], mixed, "identical").code == 1
    assert "control" in artefact.verdict([_pair_of(a, same)], bad, "identical").line


def test_no_pair_ever_compares_two_day_classes(tmp_path: Path) -> None:
    """The desks axis is held fixed inside a pair: otherwise the diff describes the desks."""
    desked = _engine(tmp_path, "A · desks · ladder", 3, step=-0.5, desks=True)
    free = _engine(tmp_path, "A · desk-free · ladder", 4, step=1.0, desks=False)
    desk_pin = _engine(tmp_path, "B · desks · pin +1", 3, step=1.0, desks=True, pin=1.0)
    free_pin = _engine(tmp_path, "B · desk-free · pin +1", 4, step=1.0, desks=False, pin=1.0)
    restyled = _engine(tmp_path, "R · fit.slack_max_px=16", 3, step=-0.5, desks=True)
    pairs = artefact.pairs_for([desked, free, desk_pin, free_pin, restyled], desked, free)
    assert len(pairs) == 3, "one pair per candidate engine: two desked, one desk-free"
    assert all(pair.a.desks == pair.b.desks for pair in pairs)
    assert all(pair.b.fresh is False for pair in pairs)


def test_the_control_compares_only_the_pages_this_run_drew(tmp_path: Path) -> None:
    """`--pages 1,2` must not report 28 unshot pages as "differ": that is the shooter, not a pin."""
    a = _engine(tmp_path, "A · desks · ladder", 4, step=-0.5, desks=True)
    again = _engine(tmp_path, "A · shot twice", 4, step=-0.5, desks=True)
    for engine in (a, again):
        for page in (3, 4):
            (engine.out / "a4" / f"page-{page:02d}.png").unlink(missing_ok=True)
    control = artefact.control_of(a, again, pages=[1, 2])
    assert control.compared == 2, "the control counted pages it never drew"
    assert control.identical is True and control.differing == []
    assert "2 pages" in artefact.verdict([], [control], "control").line


def test_a_cache_hit_is_priced_by_the_fresh_shot_of_the_same_ladder(tmp_path: Path) -> None:
    """A hit is 0 compositions: dividing a pin's cost by it would say the pin saves nothing."""
    ladder = _engine(tmp_path, "A · desks · ladder", 3, step=-0.5, desks=True, composes=0)
    fresh = _engine(tmp_path, "A · shot twice", 3, step=-0.5, desks=True)
    pinned = _engine(
        tmp_path, "B · desks · pin -0.5", 3, step=-0.5, desks=True, pin=-0.5, composes=46
    )

    hit = artefact.costs([ladder, fresh, pinned], {})
    for one in hit["engines"]:
        one["composes"] = {
            "A · desks · ladder": 0,
            "A · shot twice": 107,
            "B · desks · pin -0.5": 46,
        }[one["label"]]
        one["fresh"] = one["label"] == "A · shot twice"
        one["cache_hit"] = one["label"] == "A · desks · ladder"
    assert artefact.compose_cost(ladder, hit) == 107
    assert artefact.compose_cost(pinned, hit) == 46, "a composed engine is priced by its own work"
    page = view.index_html(
        engines=[ladder, fresh, pinned],
        pairs=[_pair_of(ladder, pinned)],
        costs=hit,
        notes=[],
        control=None,
    )
    assert "2.3x" in page, "the pin's saving was priced against a cache hit"
    assert "0.0x" not in page


def test_the_page_template_is_a_file_the_review_surface_owns() -> None:
    """The surface is markup, not Python soup: it must carry the review controls and one hole."""
    page = (SCRIPTS / "probes" / "engine_ab_page.html").read_text()
    assert page.count("{{body}}") == 1, "the template has one hole, and it is the body"
    assert 'id="only-changed"' not in page, "the filter is a control, and controls live in the bar"
    assert "only-changed" in page, "the filter's state persists across pairs"
    assert "prefers-reduced-motion" in page
    assert "<dialog" not in page, "no mouse-only overlay: a sheet is a link, so it takes focus"
    assert view.PAGE.replace("{{body}}", "") == page.replace("{{body}}", "")


def test_a_page_that_exists_on_one_side_only_has_one_sheet(tmp_path: Path) -> None:
    """A row never points at a file the other paper never drew: that renders as a broken image."""
    a = _engine(tmp_path, "A · desk-free · ladder", 3, step=1.0, desks=False)
    b = _engine(tmp_path, "B · desk-free · pin -0.5", 4, step=-0.5, desks=False, pin=-0.5)
    page = view.index_html(
        engines=[a, b],
        pairs=[_pair_of(a, b)],
        costs=artefact.costs([a, b], {}),
        notes=[],
    )
    added = next(row for row in artefact.classify(a.pages, b.pages) if row.n == 4)
    assert added.kind == "page_added"
    assert 'src="shots/deskfree-ladder/a4/page-04.png"' not in page, "a sheet the A paper has not"
    assert 'src="shots/deskfree-pin-0.5/a4/page-04.png"' in page, "the page B added, drawn"
