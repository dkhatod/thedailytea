from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.core.music_follows import (
    ArtistSnapshot,
    MusicFollow,
    MusicFollows,
    followed_artists,
    merge_follows,
    replace_follows,
)
from app.core.music_import import parse_import_text
from app.export_openapi import DEAD_URL
from app.schemas.music_follows import MusicFollowsInput

MBID = "a74b1b7f-71a5-4011-9441-d0b5e4122711"
OTHER = "b1392450-e666-3926-a536-22c65f834433"
OLD = "00000000-0000-4000-8000-000000000001"
NOW = "2026-12-25T04:00:00+00:00"


def follow(mbid: str = MBID, name: str = "Radiohead", **extra: str) -> MusicFollow:
    return MusicFollow(
        mbid=mbid,
        name=name,
        disambiguation=extra.get("disambiguation", ""),
        added_via=extra.get("added_via", "manual"),
        added_at=extra.get("added_at", NOW),
    )


def test_merge_is_idempotent_and_preserves_provenance() -> None:
    existing = MusicFollows(artists=(follow(added_at="2026-12-24T00:00:00+00:00"),))
    merged = merge_follows(
        existing,
        [ArtistSnapshot(MBID, "Radiohead", "UK rock band")],
        added_via="manual",
        added_at=NOW,
    )
    assert len(merged.artists) == 1
    row = merged.artists[0]
    assert row.disambiguation == "UK rock band"
    assert row.added_at == "2026-12-24T00:00:00+00:00"
    again = merge_follows(merged, [ArtistSnapshot(MBID, "Radiohead", "UK rock band")], added_at=NOW)
    assert again == merged


def test_merge_appends_new_artist_and_redirect_merges_duplicates() -> None:
    existing = MusicFollows(
        artists=(
            follow(OLD, "Old name", added_at="2026-12-23T00:00:00+00:00"),
            follow(OTHER, "Other"),
        )
    )
    merged = merge_follows(
        existing,
        [ArtistSnapshot(MBID, "Radiohead", "")],
        aliases={OLD: MBID},
        added_via="manual",
        added_at=NOW,
    )
    assert [row.mbid for row in merged.artists] == [MBID, OTHER]
    assert merged.artists[0].name == "Radiohead"
    assert merged.artists[0].added_at == "2026-12-23T00:00:00+00:00"


def test_replace_preserves_existing_provenance_and_removes_absent() -> None:
    existing = MusicFollows(artists=(follow(added_at="2026-12-24T00:00:00+00:00"),))
    replaced = replace_follows(
        existing,
        [ArtistSnapshot(OTHER, "Thom Yorke", ""), ArtistSnapshot(MBID, "Radiohead", "band")],
        now_iso=NOW,
    )
    assert [row.mbid for row in replaced.artists] == [OTHER, MBID]
    assert replaced.artists[0].added_at == NOW and replaced.artists[0].added_via == "manual"
    assert replaced.artists[1].added_at == "2026-12-24T00:00:00+00:00"
    assert replaced.artists[1].disambiguation == "band"


def test_followed_artists_is_read_only_projection_without_provenance() -> None:
    rows = followed_artists(MusicFollows(artists=(follow(added_via="manual"),)))
    assert rows == (("a74b1b7f-71a5-4011-9441-d0b5e4122711", "Radiohead", ""),)
    assert isinstance(rows, tuple)


def test_text_import_parses_names_explicit_mbids_and_invalid_rows() -> None:
    text = "Radiohead\n# note\nThom Yorke | " + MBID + "\n\nbad | nope\n" + OTHER
    rows = parse_import_text(text, "text")
    assert [(row.line, row.name, row.mbid, row.error) for row in rows] == [
        (1, "Radiohead", None, None),
        (3, "Thom Yorke", MBID, None),
        (5, "bad", None, "invalid_mbid"),
        (6, "", OTHER, None),
    ]


def test_csv_import_accepts_header_and_quotes() -> None:
    text = (
        'name,mbid\n"Thom, Yorke",\nRadiohead,'
        + MBID
        + "\nBad,"
        + "not-an-mbid"
        + "\n"
        + "too,many,cols\n"
    )
    rows = parse_import_text(text, "csv")
    assert [(row.line, row.name, row.mbid, row.error) for row in rows] == [
        (2, "Thom, Yorke", None, None),
        (3, "Radiohead", MBID, None),
        (4, "Bad", None, "invalid_mbid"),
        (5, "too", None, "too_many_columns"),
    ]


def test_import_rejects_oversized_or_empty_input() -> None:
    with pytest.raises(ValueError):
        parse_import_text("", "text")
    with pytest.raises(ValueError):
        parse_import_text("\n".join(f"Artist {n}" for n in range(26)), "text")
    with pytest.raises(ValueError):
        parse_import_text("Radiohead", "json")


def test_musicbrainz_user_agent_setting_has_default_and_non_default() -> None:
    base = {"database_url": DEAD_URL, "secrets_key": "k" * 32}
    default = Settings(**base)
    assert (
        default.musicbrainz_user_agent == "TheDailyTea/1.0 (https://github.com/dkhatod/thedailytea)"
    )
    custom = Settings(**base, musicbrainz_user_agent="CommunityTea/2.0 (ops@example.test)")
    assert custom.musicbrainz_user_agent == "CommunityTea/2.0 (ops@example.test)"


def test_payload_rejects_duplicate_mbid_and_extra_fields() -> None:
    good = {"schema": 1, "artists": [{"mbid": MBID, "name": "Radiohead"}]}
    assert MusicFollowsInput(**good).schema_version == 1
    with pytest.raises(ValidationError):
        MusicFollowsInput(
            schema=1,
            artists=[
                {"mbid": MBID, "name": "Radiohead"},
                {"mbid": MBID, "name": "Radiohead"},
            ],
        )
    with pytest.raises(ValidationError):
        MusicFollowsInput.model_validate({**good, "added_at": "x"})
    with pytest.raises(ValidationError):
        MusicFollowsInput(schema=1, artists=[{"mbid": "not-a-mbid", "name": "Radiohead"}])
    with pytest.raises(ValidationError):
        MusicFollowsInput(schema=1, artists=[{"mbid": MBID.upper(), "name": "Radiohead"}])
