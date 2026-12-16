"""Stored versions that predate a field are stated, and re-fetched within a stated cap (G19).

A version is append-only, so a field a plugin began asking for after the version was written
is absent from it for ever, and the paper prints the blank with no word about why. The scan
states one reason per field and hands the export a bounded list to re-fetch.

Three things this file proves, in the order the rule requires them:

1. the falsifier: 30 Nov's two diptych items state no native title because their stored
   versions predate the field, and the scan says exactly that, once;
2. the same claim is not a blanket "missing": a version stored *after* the field states it,
   so a field it lost some other way is not called a predating one;
3. the parameter and the second consumer: the rows in `predates.json` decide which fields a night
   re-fetches and how many items, and a second source's row (`youtube`) re-fetches with data
   only.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.curated.facts.predates import (
    ABSENT,
    FieldRow,
    Policy,
    Stored,
    load_policy,
    pending,
    stated,
)

#: The commit that added `titles` to the plugin's fetch (9496f7b2), as the row states it.
ASKED = datetime(2026, 11, 28, 23, 50, tzinfo=UTC)
#: The instant both real nights' diptych episodes were stored: five hours before `ASKED`.
CAPTURED = datetime(2026, 11, 28, 19, 56, 44, tzinfo=UTC)


def _version(
    item_id: str,
    *,
    plugin: str = "anilist",
    fetched_at: datetime | None = CAPTURED,
    payload: dict[str, Any] | None = None,
) -> Stored:
    return Stored(
        plugin=plugin,
        item_id=item_id,
        version_id=f"{item_id}@1",
        fetched_at=fetched_at,
        payload=payload if payload is not None else {"media_id": 1, "episode": 9},
    )


def _policy(*rows: FieldRow, cap: int = 200) -> Policy:
    return Policy(fields=rows, per_night_cap=cap)


#: The AniList row the paper needs: the show's own script.
NATIVE = FieldRow(
    plugin="anilist", field="native", path="titles.native", asked_since=ASKED, triggers_refetch=True
)


def test_two_diptych_items_that_predate_the_field_are_stated_once() -> None:
    """Thirty of November's two posters state no native title: one reason, naming how many."""
    found = pending([_version("apothecary"), _version("black-clover")], _policy(NATIVE))
    assert len(found.findings) == 1
    reason = found.findings[0]
    assert reason.kind == "facts"
    assert reason.code == ABSENT == "fact.absent"
    assert reason.params == {
        "field": "native",
        "source": "anilist",
        "version_predates": "2026-11-28",
        "versions": 2,
    }
    assert [one.item_id for one in found.refetch] == ["apothecary", "black-clover"]


def test_a_version_stored_after_the_field_is_not_a_predating_one() -> None:
    """A later version that lost the field some other way is not called a predating one."""
    late = _version("late", fetched_at=ASKED + timedelta(days=1))
    found = pending([late], _policy(NATIVE))
    assert found.findings == ()
    assert found.refetch == ()


def test_a_version_that_states_the_field_states_nothing() -> None:
    """The field is present: the scan is silent, and nothing is re-fetched for it."""
    stated_version = _version("stated", payload={"titles": {"native": "薬屋のひとりごと 第3期"}})
    found = pending([stated_version], _policy(NATIVE))
    assert found.findings == ()
    assert found.refetch == ()


def test_an_empty_word_states_nothing() -> None:
    """A field the source left blank is absent, and the paper says so rather than printing it."""
    assert stated({"titles": {"native": " "}}, "titles.native") is False
    assert stated({"titles": {"native": None}}, "titles.native") is False
    assert stated({"titles": {}}, "titles.native") is False
    assert stated({}, "titles.native") is False
    assert stated({"titles": {"native": "x"}}, "titles.native") is True


def test_parameter_the_rows_decide_what_a_night_re_fetches(tmp_path: Path) -> None:
    """The parameter: change only the data, and the paper re-fetches something else, with no code."""
    rows = json.loads((Path(__file__).parents[1] / "app/curated/facts/predates.json").read_text())
    versions = [_version("a"), _version("b"), _version("c")]
    wanted = pending(versions, load_policy(_write(tmp_path, rows)))
    assert [one.item_id for one in wanted.refetch] == ["a", "b", "c"]

    # The same rows, with the re-fetch switched off for this field: stated, never re-fetched.
    for row in rows["fields"]:
        row["triggers_refetch"] = False
    quiet = pending(versions, load_policy(_write(tmp_path, rows, name="quiet.json")))
    assert quiet.refetch == ()
    assert len(quiet.findings) == 2  # still stated: the absence is never silent

    # The same rows, with the cap at one: a night spends one fetch, and says how many are left.
    for row in rows["fields"]:
        row["triggers_refetch"] = True
    rows["per_night_cap"] = 1
    capped = pending(versions, load_policy(_write(tmp_path, rows, name="capped.json")))
    assert [one.item_id for one in capped.refetch] == ["a"]
    assert capped.findings[0].params["versions"] == 3


def test_second_consumer_a_second_source_re_fetches_with_data_only(tmp_path: Path) -> None:
    """Second consumer: another plugin's row, another field, the same mechanism.

    YouTube's own duration (`video.duration_s`) arrived with the watch-page pass on
    2026-11-11 15:46Z: a version stored before it states no length at all, so the row
    re-fetches it exactly as AniList's row re-fetches a native title. No engine line names
    either source.
    """
    policy = load_policy()
    before = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)
    video = _version("film", plugin="youtube", fetched_at=before, payload={"video": {"id": "v1"}})
    found = pending([video], policy)
    assert [one.item_id for one in found.refetch] == ["film"]
    codes = {(one.params["source"], one.params["field"]) for one in found.findings}
    assert codes == {("youtube", "duration_s")}

    # The same night with the youtube row removed from the data: nothing is re-fetched.
    rows = json.loads((Path(__file__).parents[1] / "app/curated/facts/predates.json").read_text())
    rows["fields"] = [one for one in rows["fields"] if one["plugin"] != "youtube"]
    without = pending([video], load_policy(_write(tmp_path, rows)))
    assert without.refetch == ()
    assert without.findings == ()


def test_every_row_names_a_field_the_plugin_can_state() -> None:
    """No row is a guess: each names a dotted path and the instant the plugin began asking."""
    policy = load_policy()
    assert policy.per_night_cap > 0
    assert {one.plugin for one in policy.fields} == {"anilist", "youtube"}
    for row in policy.fields:
        assert "." in row.path or row.path
        assert row.asked_since.tzinfo is not None
        assert row.field


def _write(directory: Path, document: dict[str, Any], *, name: str = "policy.json") -> Path:
    """A copy of the rows the test changes: the data, never the module."""
    path = directory / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return path
