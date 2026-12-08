"""The picture measure: which pictures a plan prints, and how a measured payload lands.

The fetches are not this file's business (they are `corpus_measure`'s, through the real ingest
path); the seams that decide *what* is measured and *how it is folded back* are, and they are the
ones a wrong morning would corrupt silently.

Falsifiers: an item the plan does not draw is never measured, a plan that prints no picture is a
refusal rather than a run over nothing (checklist 67), and a measured payload replaces the day's
own for that item while every other item is left exactly as it was.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import measure_printed  # noqa: E402  # pyrefly: ignore[missing-import]

PLAN = {
    "pages": [
        {
            "n": 1,
            "primitives": [
                {"type": "text", "lines": [{"text": "A title"}]},
                {"type": "picture", "picture_item_id": "a"},
            ],
        },
        {
            "n": 2,
            "primitives": [
                {"type": "picture", "picture_item_id": "b"},
                {"type": "picture", "picture_item_id": "a"},
                {"type": "picture", "picture_item_id": None},
            ],
        },
    ]
}


def test_printed_items_are_the_pictures_the_plan_draws_once_each_in_order() -> None:
    """`a` prints twice and is measured once; a picture with no item is not one."""
    assert measure_printed.printed_items(PLAN) == ("a", "b")


def test_a_band_that_names_an_entry_measures_the_item_that_states_its_picture() -> None:
    """A desk's band names the show, not the item: the address finds the item that holds it.

    The 30 November Watching page names `anilist:195516` and prints its cover; the day keys
    its items by id, so the run measured nothing for that page and the judge called its art
    unmeasured. The picture's own file name is the address both sides state.
    """
    plan = {
        "pages": [
            {
                "n": 19,
                "primitives": [
                    {
                        "type": "picture",
                        "picture_item_id": "anilist:195516",
                        "src": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/"
                        "large/bx195516-MJpUZlOberqH.jpg",
                    }
                ],
            }
        ]
    }
    day = {
        "items": [
            {
                "item_id": "episode-7",
                "payload": {
                    "image": {
                        "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/"
                        "medium/bx195516-MJpUZlOberqH.jpg"
                    }
                },
            },
            {"item_id": "a-news-story", "payload": {"image": {"url": "https://x.test/a.jpg"}}},
        ]
    }
    assert measure_printed.printed_items(plan) == ("anilist:195516",)
    assert measure_printed.printed_items(plan, day) == ("episode-7",)


def test_a_plan_that_prints_no_picture_is_refused(tmp_path: Path) -> None:
    """Checklist 67: a measure over nothing must not look like a measure."""
    assert measure_printed.printed_items({"pages": []}) == ()
    corpus = tmp_path / "nightly"
    corpus.mkdir()
    (corpus / "day-2026-12-01.json").write_text('{"name": "day-2026-12-01", "items": []}')
    plan = tmp_path / "day-2026-12-01-a4.json"
    plan.write_text('{"pages": []}')
    with pytest.raises(ValueError):
        measure_printed.measure_day(
            "day-2026-12-01", plan_path=plan, corpus_dir=tmp_path, out_dir=tmp_path / "measured"
        )


def test_a_day_the_corpus_does_not_hold_is_refused_before_any_request(tmp_path: Path) -> None:
    """A name that is not a day is a miss, not an empty run that looks measured."""
    with pytest.raises(FileNotFoundError):
        measure_printed.measure_day(
            "day-2099-01-01",
            plan_path=tmp_path / "plan.json",
            corpus_dir=tmp_path,
            out_dir=tmp_path / "measured",
        )


def test_a_run_that_remeasures_clears_the_capture_s_stale_numbers() -> None:
    """A capture measured under an older shape states numbers this build cannot trust (NR1c)."""
    day = {
        "name": "day-1",
        "items": [
            {
                "item_id": "a",
                "payload": {
                    "url": "https://example.test/a",
                    "image": {
                        "url": "https://example.test/a.jpg",
                        "width": 10,
                        "contrast": 0.5,
                        "palette": {"night": "#000000"},
                        "picture_facts": {"palette": {"night": "#000000"}},
                    },
                },
            }
        ],
    }
    cleared = measure_printed.unstated(day)
    image = cleared["items"][0]["payload"]["image"]
    assert image == {"url": "https://example.test/a.jpg", "width": 10}, "address and claim stay"
    assert day["items"][0]["payload"]["image"]["contrast"] == 0.5, "the input is not mutated"


def test_only_items_keeps_the_day_shaped_and_narrows_the_items() -> None:
    """The day's own keys travel; only `items` is filtered, and it keeps its order."""
    day = {
        "schema": 1,
        "name": "day-2026-12-01",
        "window": {"start": None, "end": "now"},
        "items": [{"item_id": "a"}, {"item_id": "b"}, {"item_id": "c"}],
    }
    narrowed = measure_printed.only_items(day, ["c", "a"])
    assert narrowed["items"] == [{"item_id": "a"}, {"item_id": "c"}]
    assert narrowed["name"] == "day-2026-12-01"
    assert narrowed["window"] == day["window"]


def test_merged_puts_the_measured_payload_back_and_states_what_was_asked_for() -> None:
    """Every other item is untouched; the overlay says which items this run measured."""
    whole = {"items": [{"item_id": "a", "payload": {"image": {}}}, {"item_id": "b"}]}
    measured = [{"item_id": "a", "payload": {"image": {"width": 1200, "picture_facts": {}}}}]
    document = measure_printed.merged(whole, measured, {"requests": 2, "items": ["a"]})
    assert document["items"][0]["payload"]["image"]["width"] == 1200
    assert document["items"][1] == {"item_id": "b"}
    assert document["overlay"] == {"requests": 2, "items": ["a"]}


def test_an_overlay_that_already_states_every_printed_picture_needs_no_read(tmp_path: Path) -> None:
    """A second pass over the same morning costs no request; a missing picture costs a run."""
    overlay = tmp_path / "day-2026-12-01.json"
    overlay.write_text(
        json.dumps(
            {
                "items": [
                    {"item_id": "a", "payload": {"image": {"picture_facts": {"measured": True}}}},
                    {"item_id": "b", "payload": {"image": {}}},
                ]
            }
        )
    )
    assert measure_printed.already_measured(overlay, ["a"])
    assert not measure_printed.already_measured(overlay, ["a", "b"])
    assert not measure_printed.already_measured(tmp_path / "nothing.json", ["a"])


def test_a_document_that_is_not_a_day_is_not_measured(tmp_path: Path) -> None:
    """A shape this build cannot read is a miss, so the run measures rather than trusting it."""
    path = tmp_path / "instrument-i2-not-a-day.json"
    path.write_text(json.dumps({"items": "not a list of items"}))
    assert not measure_printed.already_measured(path, ["a"])


def test_the_ceilings_are_arguments_with_the_stated_defaults() -> None:
    """A caller states its ceiling; the tool's default is the one measured on 1 December."""
    assert measure_printed.MAX_REQUESTS == 120
    assert measure_printed.MAX_BYTES == 40_000_000
    # D161: a page's accent reads the story's own photography, so a run measures the
    # first three of each printed item; the request ceiling above bounds the cost.
    assert measure_printed.PICTURES_PER_ITEM == 3


def test_a_printed_night_spends_its_cut_out_allowance_in_page_rank_order() -> None:
    """The cover's plate is measured before a feature's, and a `more` band's last (D237).

    One matte costs ~11 GB and ~10 s, so the order is the whole budget decision: a night that ran
    out would have measured the cover and the features, and a `more` band's thumbnail not at all.
    """
    plan = {
        "pages": [
            {
                "n": 20,
                "role": "body",
                "section": "more",
                "primitives": [{"type": "picture", "picture_item_id": "band"}],
            },
            {
                "n": 3,
                "role": "body",
                "section": "lead",
                "primitives": [{"type": "picture", "picture_item_id": "lead"}],
            },
            {
                "n": 14,
                "role": "body",
                "section": "exhibit",
                "primitives": [{"type": "picture", "picture_item_id": "feature"}],
            },
            {
                "n": 1,
                "role": "cover",
                "section": "cover",
                "primitives": [{"type": "picture", "picture_item_id": "cover"}],
            },
        ]
    }
    ranks = measure_printed.printed_ranks(plan)
    assert ranks == {"band": 3, "lead": 1, "feature": 1, "cover": 0}
    day = {"items": [{"item_id": name} for name in ("band", "lead", "feature", "cover")]}
    ordered = measure_printed.only_items(day, ("band", "lead", "feature", "cover"), ranks)
    assert [item["item_id"] for item in ordered["items"]] == ["cover", "lead", "feature", "band"]


def test_a_printed_night_states_its_own_allowance_not_one_sources() -> None:
    """The rows' caps are ingest's (one source's leads); a printed night states its own ceiling."""
    from app.services.picture_passes import MatteBudget

    class Row:
        model = "an-example-model"
        max_per_run = 4

    narrow = MatteBudget(max_per_row=2)
    assert narrow.admit(Row()) and narrow.admit(Row()) and not narrow.admit(Row())
    printed = MatteBudget(max_per_row=24)
    assert sum(printed.admit(Row()) for _ in range(24)) == 24
    assert not printed.admit(Row())
