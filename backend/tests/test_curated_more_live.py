"""The back page on the live desk day: one corpus compose, read-only, checked twice.

Two checks need the owner's own day rather than a synthetic plan: the More view is one
immutable read the whole paper shares, and the front's "N in More" counts the rows More
prints. Both are `slow` because the fixture composes the corpus once per module.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

#: The live desk day whose More ledger and rows the back-page test reads.
LIVE_DESK_DAY = "live-2026-11-16-refetched-desks"


@pytest.fixture(scope="module")
def live_house_bundles() -> Mapping[str, Any]:
    """One composed corpus for both live-day checks; the snapshot reader caches it."""
    from app.curated.probes.review import read_house_bundles

    bundles = read_house_bundles()
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    return bundles


@pytest.mark.slow  # one full house-corpus compose, even with the module fixture
def test_the_back_page_shares_an_immutable_read_of_the_live_day(
    live_house_bundles: Mapping[str, Any],
) -> None:
    """The More reader shares the house snapshot; an edit must not reach a peer."""
    from app.curated.probes.review import read_house_bundles

    bundles = live_house_bundles
    read = bundles[LIVE_DESK_DAY]
    again = read_house_bundles()[LIVE_DESK_DAY]
    assert read is again, "one read-only view is shared, so it must refuse writes"
    assert read["editorial"]["ledger"] == again["editorial"]["ledger"]
    with pytest.raises(TypeError):
        read["editorial"]["ledger"] = {}
    assert read["editorial"]["ledger"] == again["editorial"]["ledger"]


@pytest.mark.slow  # one full house-corpus compose, even with the module fixture
def test_the_front_counts_the_rows_more_prints(
    live_house_bundles: Mapping[str, Any],
) -> None:
    """OakNova 24 Nov scope ADD (decision 9): never print the unprinted rest.

    The live refetched desk day is the owner's evidence: its contents line said
    `175 more` while More printed 17 news rows. The same claim appears on the desk head.
    One ledger key (`more.desk.<id>`) owns the count on both surfaces and on the back page.

    Restated at gate 23: a surface is a line that *states* a count. A desk with nothing
    left keeps its line and prints no phrase — `flow/desk_more_count.py:109` reads each
    `more.desk.<id>` "and number.value", so a zero never reaches the words — while the
    desk line still carries `desk.<id>.left` for the restating pass. The live day's
    Watching desk is that case (`desk.watching.left` 0, no More rows), so the test now
    counts a desk as stated only where its line really says "in More", and keeps the two
    assertions that matter: every desk More prints is stated on the front, and no line
    states a count More does not print.
    """
    # This test only reads the ledger and primitives, so it takes the frozen view.
    # A caller that writes still uses `build_real_bundles()`, which copies on read.
    bundles = live_house_bundles
    bundle = bundles[LIVE_DESK_DAY]
    for frame in bundle["frames"]:
        plan = frame["plan"]
        numbers = plan["ledger"]["numbers"]
        stated = {
            key.removeprefix("more.desk."): int(value["value"])
            for key, value in numbers.items()
            if key.startswith("more.desk.")
        }
        back: dict[str, str] = {}
        for page in plan["pages"]:
            if page["section"] != "more":
                continue
            for part in page["primitives"]:
                keys = [number["key"] for number in part.get("numbers") or ()]
                for key in keys:
                    if key.startswith("more.desk."):
                        back[key.removeprefix("more.desk.")] = " ".join(
                            line["text"] for line in part.get("lines") or ()
                        ).strip()
        assert all(text == str(stated[desk]) for desk, text in back.items()), (
            frame["frame"]["frame_id"],
            back,
            stated,
        )
        seen: set[str] = set()
        for page in plan["pages"]:
            boxes = [
                (
                    part["x_px"],
                    part["y_px"],
                    part["x_px"] + part["w_px"],
                    part["y_px"] + part["h_px"],
                )
                for part in page["primitives"]
                if part.get("type") == "text" and part.get("lines")
            ]
            for i, left_box in enumerate(boxes):
                for right_box in boxes[i + 1 :]:
                    assert not (
                        left_box[0] < right_box[2]
                        and right_box[0] < left_box[2]
                        and left_box[1] < right_box[3]
                        and right_box[1] < left_box[3]
                    ), (frame["frame"]["frame_id"], page["n"], left_box, right_box)
            for part in page["primitives"]:
                keys = [number["key"] for number in part.get("numbers") or ()]
                left = [
                    key[5:-5] for key in keys if key.startswith("desk.") and key.endswith(".left")
                ]
                if not left or part.get("type") != "text":
                    continue
                text = " ".join(line["text"] for line in part.get("lines") or ())
                if " in More" in text:
                    # A zero-left desk prints its line without the phrase, so it is no
                    # surface for the count (flow/desk_more_count.py:109, decision 9).
                    seen.update(left)
                for desk_id in left:
                    # The count now lives in its own numbered primitive; a desk
                    # line must not print a stale count against the one ledger.
                    if stated.get(desk_id) and "in More" in text:
                        wanted = f"{stated[desk_id]} in More"
                        assert wanted in text, (frame["frame"]["frame_id"], desk_id, text)
                    assert " more" not in text.split("·")[-1], text
        assert seen == set(stated), (frame["frame"]["frame_id"], seen, set(stated))
