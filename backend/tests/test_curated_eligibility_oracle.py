"""Frozen eligible-universe expectations, forced-transfer controls and artifact invariants."""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from tests.curated_eligibility_oracle import (
    BAND,
    BODY,
    DAYS,
    EXEMPLAR_SCHEMA,
    FRAMES,
    FREEZE_PATH,
    MORE,
    SCHEMA,
    destination_kind,
    destination_rule,
    entry_allowed_destinations,
    exemplars,
    expected_day,
    expected_identities_from_intake,
    expected_identity,
    home_allowed,
    is_primary_home_kind,
    load_freeze,
    opaque_item_key,
    opaque_url_key,
    placement_violations,
    target_violations,
)

CONTROLS = {
    "live-2026-11-16": {
        "input": 322,
        "prim": {"a4": 100, "phone": 109},
        "rows_only": {"a4": 92, "phone": 92},
        "pages": {"a4": 35, "phone": 67},
        "curated_out": {"a4": 223, "phone": 223},
        "overlap": {"a4": 4, "phone": 12},
        "missing_outside": {"a4": 3, "phone": 2},
        "grouped_source": {"a4": 3, "phone": 2},
    },
    "nopictures-2026-11-13": {
        "input": 12,
        "prim": {"a4": 9, "phone": 6},
        "rows_only": {"a4": 3, "phone": 3},
        "pages": {"a4": 5, "phone": 7},
        "curated_out": {"a4": 7, "phone": 7},
        "overlap": {"a4": 4, "phone": 1},
        "missing_outside": {"a4": 0, "phone": 0},
        "grouped_source": {"a4": 0, "phone": 0},
    },
    "watching-2026-11-15": {
        "input": 13,
        "prim": {"a4": 13, "phone": 13},
        "rows_only": {"a4": 4, "phone": 9},
        "pages": {"a4": 7, "phone": 9},
        "curated_out": {"a4": 0, "phone": 0},
        "overlap": {"a4": 0, "phone": 0},
        "missing_outside": {"a4": 0, "phone": 0},
        "grouped_source": {"a4": 0, "phone": 0},
    },
    "quiet-2026-11-10": {
        "input": 2,
        "prim": {"a4": 2, "phone": 2},
        "rows_only": {"a4": 2, "phone": 2},
        "pages": {"a4": 3, "phone": 4},
        "curated_out": {"a4": 0, "phone": 0},
        "overlap": {"a4": 0, "phone": 0},
        "missing_outside": {"a4": 0, "phone": 0},
        "grouped_source": {"a4": 0, "phone": 0},
    },
    "fullstory-2026-11-16": {
        "input": 39,
        "prim": {"a4": 39, "phone": 39},
        "rows_only": {"a4": 31, "phone": 33},
        "pages": {"a4": 21, "phone": 39},
        "curated_out": {"a4": 0, "phone": 0},
        "overlap": {"a4": 0, "phone": 0},
        "missing_outside": {"a4": 0, "phone": 0},
        "grouped_source": {"a4": 0, "phone": 0},
    },
    "heavy-2026-11-14": {
        "input": 24,
        "prim": {"a4": 24, "phone": 24},
        "rows_only": {"a4": 22, "phone": 22},
        "pages": {"a4": 11, "phone": 19},
        "curated_out": {"a4": 0, "phone": 0},
        "overlap": {"a4": 0, "phone": 0},
        "missing_outside": {"a4": 0, "phone": 0},
        "grouped_source": {"a4": 0, "phone": 0},
    },
}

HEX64 = re.compile(r"^[0-9a-f]{64}$")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def _case(name: str) -> dict:
    cases = {case["name"]: case for case in exemplars()["cases"]}
    return cases[name]


def _home(case: dict, kind: str, *, primary: bool = True, **extra) -> dict:
    item = case["items"][0]
    return {
        "item_id": item["item_id"],
        "version_id": item["version_id"],
        "kind": kind,
        "primary": primary,
        **extra,
    }


def _expected_single(case: dict) -> tuple[str, dict]:
    assert len(case["expected"]) == 1
    return next(iter(case["expected"].items()))


def _target(case: dict, **overrides) -> dict:
    item = case["items"][0]
    key = opaque_item_key(item["item_id"], item["version_id"])
    return {
        "item_id": item["item_id"],
        "version_id": item["version_id"],
        "opening_target_key": key,
        "url_key": opaque_url_key(item["url"]),
        **overrides,
    }


def test_rule_table_matches_owner_destinations() -> None:
    assert destination_rule() == (BODY, MORE)
    assert destination_rule(hidden_winner=True) == (MORE,)
    assert destination_rule(excluded=True) == ()
    assert destination_rule(muted=True) == ()
    assert destination_rule(eligible=False) == ()
    assert destination_kind(BAND) == BODY
    assert destination_kind(MORE) == MORE
    assert destination_kind("reference") is None
    assert destination_kind("decorative") is None
    assert is_primary_home_kind(BAND) and is_primary_home_kind(MORE)
    assert not is_primary_home_kind("reference")


def test_freeze_controls_are_frozen_per_day_and_frame() -> None:
    freeze = load_freeze()
    assert freeze["schema"] == SCHEMA
    assert tuple(freeze["days"]) == DAYS
    assert tuple(freeze["frames"]) == FRAMES
    assert re.fullmatch(r"[0-9a-f]{40}", freeze["base_commit"])
    assert re.fullmatch(r"[0-9a-f]{40}", freeze["preview_commit"])
    assert freeze["rules"]["ordinary_winner"] == [BODY, MORE]
    assert freeze["rules"]["hidden_winner"] == [MORE]
    assert freeze["rules"]["excluded_or_muted"] == []
    assert freeze["rules"]["url_is_not_identity"] is True
    assert freeze["rules"]["opening_target_is_identity"] is True
    assert freeze["unavailability"]
    for day, expected in CONTROLS.items():
        doc = freeze["days"][day]
        assert doc["provenance"]["intake_item_count"] == expected["input"]
        assert doc["counts"]["identities"] == expected["input"]
        assert doc["observations"]["input_keys"] == expected["input"]
        for frame in FRAMES:
            obs = doc["observations"][frame]
            assert obs["primitive_item_attributions"] == expected["prim"][frame]
            assert obs["rows_only_feats_rids"] == expected["rows_only"][frame]
            assert obs["curated_out_distinct"] == expected["curated_out"][frame]
            assert obs["curated_out_intersect_printed"] == expected["overlap"][frame]
            assert obs["missing_outside_curated_out"] == expected["missing_outside"][frame]
            assert (
                obs["missing_outside_curated_out_grouped_source"]
                == expected["grouped_source"][frame]
            )
            assert doc["provenance"]["frames"][frame]["page_count"] == expected["pages"][frame]
        assert "not expected totals" in doc["observations"]["source"]
        assert any("receipts" in caveat for caveat in doc["observations"]["caveats"])


def test_freeze_before_render_hashes_and_timings_are_consistent() -> None:
    freeze = load_freeze()
    for doc in freeze["days"].values():
        provenance = doc["provenance"]
        assert HEX64.match(provenance["intake_sha256"])
        assert HEX64.match(provenance["stored_bundle_sha256"])
        timings = provenance["timings_seconds"]
        assert timings["compose_a4"] > 0 and timings["compose_phone"] > 0
        assert timings["total"] > 0
        for frame in FRAMES:
            instance = provenance["frames"][frame]
            assert HEX64.match(instance["frame_json_sha256"])
            assert len(instance["provenance"]["contract_versions"]) == 4
            pages = instance["pages"]
            assert instance["page_count"] == instance["png_count"] == len(pages)
            assert pages
            expected_names = [f"page-{index:02d}.png" for index in range(1, len(pages) + 1)]
            assert [page["file"] for page in pages] == expected_names
            for page in pages:
                assert page["bytes"] > 0 and HEX64.match(page["sha256"])
            joined = "\n".join(page["sha256"] for page in pages) + "\n"
            assert instance["png_composite_sha256"] == hashlib.sha256(joined.encode()).hexdigest()
            assert instance["png_bytes"] == sum(page["bytes"] for page in pages)


def test_freeze_identities_are_opaque_unproved_candidates_with_targets() -> None:
    freeze = load_freeze()
    for doc in freeze["days"].values():
        identities = doc["identities"]
        assert len(identities) == doc["counts"]["identities"]
        for key, entry in identities.items():
            assert HEX64.match(key)
            assert key == entry["opening_target_key"]
            assert HEX64.match(entry["version_key"])
            assert HEX64.match(entry["url_key"])
            assert entry["allowed_destinations"] == [BODY, MORE]
            assert entry["rule_allowed"] == [BODY, MORE]
            assert entry["forced_destinations"] is None
            assert entry["rule"] == "ordinary_candidate"
            assert entry["eligibility"] == "candidate_unproved"
            assert entry["proved"] is False
            assert entry["desk"] and entry["desk"].startswith(
                (
                    "news",
                    "world",
                    "nation",
                    "business",
                    "technology",
                    "science",
                    "health",
                    "sports",
                    "entertainment",
                    "substack",
                    "anime",
                    "local",
                    "watching",
                    "youtube",
                    "listening",
                    "more",
                    "practical",
                )
            )
            assert entry["desk_reason_kind"] == "desk"
            assert entry["desk_reason_code"]
        status = doc["provenance"]["declaration_status"]
        assert status["source_desks"] == "unavailable"
        assert status["exclusions"] == "unavailable"
        assert status["mutes"] == "unavailable"
        assert doc["unproved_inputs"]
        assert doc["counts"]["url_missing_count"] == 0


def test_url_is_not_identity_and_collisions_are_opaque() -> None:
    freeze = load_freeze()
    for doc in freeze["days"].values():
        identities = doc["identities"]
        groups = doc["counts"]["url_collision_groups"]
        assert len(groups) == doc["counts"]["url_collision_group_count"]
        assert sum(len(group) for group in groups) == doc["counts"]["url_collision_identity_count"]
        for group in groups:
            assert len(group) > 1 and len(set(group)) == len(group)
            keys = {identities[key]["url_key"] for key in group}
            assert len(keys) == 1
            assert all(identities[key]["opening_target_key"] == key for key in group)
    live = freeze["days"]["live-2026-11-16"]["counts"]
    assert live["url_collision_group_count"] == 15
    assert live["url_collision_identity_count"] == 45
    for day in DAYS:
        if day != "live-2026-11-16":
            assert freeze["days"][day]["counts"]["url_collision_group_count"] == 0


def test_freeze_artifact_has_no_private_intake_keys_urls_or_content() -> None:
    text = FREEZE_PATH.read_text()
    assert UUID.search(text) is None
    assert "http://" not in text and "https://" not in text

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                assert key not in {"title", "url", "item_id", "version_id", "payload", "content"}
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(load_freeze())


def test_expected_day_is_a_copy_and_unknown_identity_is_none() -> None:
    first = expected_day("quiet-2026-11-10")
    first["identities"].clear()
    assert expected_day("quiet-2026-11-10")["identities"]
    assert expected_identity("quiet-2026-11-10", "pub-none", "v-none") is None


def test_public_exemplars_are_public_and_cover_forced_controls() -> None:
    table = exemplars()
    assert table["schema"] == EXEMPLAR_SCHEMA and table["public"] is True
    names = {case["name"] for case in table["cases"]}
    assert names == {
        "ordinary_open_winner",
        "hidden_winner_open_runner_up",
        "explicit_hidden_source_assignment",
        "hidden_loser_open_winner",
        "explicit_open_source_assignment_over_hidden_topic",
        "excluded_item",
        "muted_source_item",
        "never_enabled_opt_in",
        "same_url_distinct_versions",
        "band_promoted_transfer_control",
        "continuation_reference_not_home",
    }
    for case in table["cases"]:
        assert case["public"] is True
        for item in case["items"]:
            assert item["item_id"].startswith("pub-")
            assert item["url"].startswith("https://example.test/")


def test_hidden_winners_are_forced_to_more_only() -> None:
    for name in ("hidden_winner_open_runner_up", "explicit_hidden_source_assignment"):
        case = _case(name)
        _, entry = _expected_single(case)
        assert entry["allowed_destinations"] == [MORE]
        assert entry["forced_destinations"] == [MORE]
        assert entry_allowed_destinations(entry) == frozenset({MORE})
        assert home_allowed(entry, MORE)
        assert not home_allowed(entry, BODY)
        assert not home_allowed(entry, BAND)
        ok = placement_violations(case["expected"], [_home(case, MORE)])
        assert ok == []
        for forbidden_kind in (BODY, BAND):
            bad = placement_violations(case["expected"], [_home(case, forbidden_kind)])
            assert any(one.startswith("forbidden_destination") for one in bad)
        missing = placement_violations(case["expected"], [])
        assert len(missing) == 1 and missing[0].startswith("missing_primary_home:")


def test_excluded_and_muted_have_no_home_including_more() -> None:
    for name in ("excluded_item", "muted_source_item"):
        case = _case(name)
        _, entry = _expected_single(case)
        assert entry["allowed_destinations"] == []
        assert entry["forced_destinations"] == []
        assert entry_allowed_destinations(entry) == frozenset()
        for forbidden_kind in (BODY, BAND, MORE):
            assert not home_allowed(entry, forbidden_kind)
            bad = placement_violations(case["expected"], [_home(case, forbidden_kind)])
            assert any(one.startswith("forbidden_destination") for one in bad)
        assert placement_violations(case["expected"], []) == []


def test_ordinary_hidden_loser_open_assignment_and_opt_in_keep_both_destinations() -> None:
    for name in (
        "ordinary_open_winner",
        "hidden_loser_open_winner",
        "explicit_open_source_assignment_over_hidden_topic",
        "never_enabled_opt_in",
    ):
        case = _case(name)
        _, entry = _expected_single(case)
        assert entry["allowed_destinations"] == [BODY, MORE]
        assert entry["forced_destinations"] is None
        assert entry["proved"] is True
        for kind in (BODY, BAND, MORE):
            assert home_allowed(entry, kind)
            assert placement_violations(case["expected"], [_home(case, kind)]) == []
        missing = placement_violations(case["expected"], [])
        assert len(missing) == 1 and missing[0].startswith("missing_primary_home:")


def test_band_promotion_is_a_body_transfer_not_a_second_home() -> None:
    case = _case("band_promoted_transfer_control")
    _, entry = _expected_single(case)
    assert entry["rule_allowed"] == [BODY, MORE]
    assert entry["forced_destinations"] == [BODY]
    assert entry_allowed_destinations(entry) == frozenset({BODY})
    assert home_allowed(entry, BAND)
    assert home_allowed(entry, BODY)
    assert not home_allowed(entry, MORE)
    assert placement_violations(case["expected"], [_home(case, BAND)]) == []
    assert any(
        one.startswith("forbidden_destination")
        for one in placement_violations(case["expected"], [_home(case, MORE)])
    )


def test_references_decorations_and_continuations_are_never_homes() -> None:
    case = _case("continuation_reference_not_home")
    _expected_single(case)
    item = case["items"][0]
    reference = {
        "item_id": item["item_id"],
        "version_id": item["version_id"],
        "kind": "reference",
        "primary": True,
    }
    decorative = {
        "item_id": item["item_id"],
        "version_id": item["version_id"],
        "kind": "decorative",
        "primary": True,
    }
    continuation = _home(case, BODY, primary=False)
    missing = placement_violations(case["expected"], [reference, decorative, continuation])
    assert len(missing) == 1 and missing[0].startswith("missing_primary_home:")
    body = _home(case, BODY)
    assert placement_violations(case["expected"], [body, reference, decorative, continuation]) == []


def test_duplicate_masked_by_missing_home_is_rejected_while_page_shift_passes() -> None:
    case = _case("same_url_distinct_versions")
    items = case["items"]
    first = {
        "item_id": items[0]["item_id"],
        "version_id": items[0]["version_id"],
        "kind": BODY,
        "primary": True,
    }
    second = {
        "item_id": items[1]["item_id"],
        "version_id": items[1]["version_id"],
        "kind": BODY,
        "primary": True,
    }
    bad = placement_violations(case["expected"], [first, {**first, "kind": MORE}])
    assert any(one.startswith("duplicate_primary_home:") for one in bad)
    assert any(one.startswith("missing_primary_home:") for one in bad)
    shifted = [
        {**first, "page_n": 9, "page": "news#9"},
        {**second, "kind": BAND, "page_n": 12, "page": "more#1"},
    ]
    assert placement_violations(case["expected"], shifted) == []
    assert placement_violations(case["expected"], [first, second]) == []


def test_decorative_only_id_does_not_satisfy_home() -> None:
    case = _case("ordinary_open_winner")
    item = case["items"][0]
    decorative = {
        "item_id": item["item_id"],
        "version_id": item["version_id"],
        "kind": "decorative",
        "primary": True,
    }
    violations = placement_violations(case["expected"], [decorative])
    assert violations == [
        f"missing_primary_home:{opaque_item_key(item['item_id'], item['version_id'])[:12]}"
    ]


def test_same_url_distinct_versions_open_by_identity_not_url() -> None:
    case = _case("same_url_distinct_versions")
    items = case["items"]
    key_a = opaque_item_key(items[0]["item_id"], items[0]["version_id"])
    key_b = opaque_item_key(items[1]["item_id"], items[1]["version_id"])
    assert key_a != key_b
    entry_a = case["expected"][key_a]
    entry_b = case["expected"][key_b]
    assert entry_a["url_key"] == entry_b["url_key"] == opaque_url_key(items[0]["url"])
    assert opaque_item_key("pub-same-url-a", "v-other") != opaque_item_key(
        "pub-same-url-a", "v-same-url-a"
    )
    correct = [
        {
            "item_id": items[0]["item_id"],
            "version_id": items[0]["version_id"],
            "opening_target_key": key_a,
            "url_key": entry_a["url_key"],
        },
        {
            "item_id": items[1]["item_id"],
            "version_id": items[1]["version_id"],
            "opening_target_key": key_b,
            "url_key": entry_b["url_key"],
        },
    ]
    assert target_violations(case["expected"], correct) == []
    swapped = [
        {
            "item_id": items[0]["item_id"],
            "version_id": items[0]["version_id"],
            "opening_target_key": key_b,
            "url_key": entry_a["url_key"],
        },
        correct[1],
    ]
    assert any(
        one.startswith("opening_target_mismatch:")
        for one in target_violations(case["expected"], swapped)
    )
    wrong_url = [
        {
            "item_id": items[0]["item_id"],
            "version_id": items[0]["version_id"],
            "opening_target_key": key_a,
            "url_key": opaque_url_key("https://example.test/other"),
        },
    ]
    assert any(
        one.startswith("url_target_mismatch:")
        for one in target_violations(case["expected"], wrong_url)
    )


def test_target_checks_separate_opening_identity_from_ultimate_url() -> None:
    case = _case("ordinary_open_winner")
    key, entry = _expected_single(case)
    proper = _target(case)
    assert target_violations(case["expected"], [proper]) == []
    opening_as_url = _target(case, opening_target_key=entry["url_key"])
    violations = target_violations(case["expected"], [opening_as_url])
    assert violations == [f"opening_target_mismatch:{key[:12]}"]
    wrong_url = _target(case, url_key=opaque_url_key("https://example.test/wrong"))
    assert target_violations(case["expected"], [wrong_url]) == [f"url_target_mismatch:{key[:12]}"]
    foreign = _target(case)
    foreign["item_id"] = "pub-foreign"
    assert target_violations(case["expected"], [foreign])[0].startswith("foreign_target:")
    unresolved = _target(case)
    unresolved["version_id"] = None
    assert target_violations(case["expected"], [unresolved]) == ["unresolved_target_identity"]


def test_placement_rejects_foreign_home_and_non_primary_multiplicity() -> None:
    case = _case("ordinary_open_winner")
    foreign = {"item_id": "pub-foreign", "version_id": "v-foreign", "kind": BODY, "primary": True}
    violations = placement_violations(case["expected"], [foreign])
    assert any(one.startswith("foreign_home:") for one in violations)
    assert any(one.startswith("missing_primary_home:") for one in violations)
    proper = _home(case, BODY)
    assert placement_violations(case["expected"], [proper, {**proper, "primary": False}]) == []


@pytest.mark.slow
def test_freeze_matches_independent_intake_derivation() -> None:
    from app.curated.probes.review import CORPUS

    if not CORPUS.is_dir():
        pytest.skip("private corpus absent")
    freeze = load_freeze()
    for day in DAYS:
        document = json.loads((CORPUS / f"{day}.json").read_text())
        derived = expected_identities_from_intake(document)
        frozen = freeze["days"][day]
        assert derived["identities"] == frozen["identities"]
        assert derived["url_collision_groups"] == frozen["counts"]["url_collision_groups"]
        assert derived["declaration_status"] == frozen["provenance"]["declaration_status"]
        assert derived["count"] == frozen["provenance"]["intake_item_count"]
