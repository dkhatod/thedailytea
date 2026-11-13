"""The export keeps a block's link evidence, and the workbench's reader keeps it too.

The evidence is the plugin's record (ADR-0010 amendment 01): the target verbatim, the
anchor's words, whether the block was nothing but the link, and where the anchor sat.
Everything else in the payload stays where it was — the export is a projection, not a
copy, and a field added to it silently would change every `material_sha256`.
"""

from __future__ import annotations

from composition_workbench.export_edition import body_of
from composition_workbench.model import scenario_from_dict

#: A target with a query string and a tracking parameter, kept exactly as captured.
HREF = "https://www.blackbirdspyplane.com/p/spyplane-global-intel-travel-chat?ref=feed&utm=x"

EVIDENCE = {"text": "here", "href": HREF, "standalone": False, "at": 54}


def _scenario(blocks: list[dict[str, object]]) -> dict[str, object]:
    return {
        "schema": 1,
        "name": "exported",
        "blurb": "One story with a link line.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "lead", "style": "lead", "items": ["a"]}],
            }
        ],
        "items": [
            {
                "id": "a",
                "title": "Story a",
                "source": "Blackbird Spyplane",
                "image": {"url": "art://a.jpg", "width": 1600, "height": 1100},
                "body": blocks,
            }
        ],
    }


def test_an_exported_block_carries_its_links_verbatim() -> None:
    payload = {
        "body": [
            {
                "kind": "paragraph",
                "text": "Mach 3+ city intel for traveling the entire planet is here.",
                "links": [dict(EVIDENCE)],
            }
        ]
    }

    (block,) = body_of(
        payload,
    )

    assert block["links"] == [EVIDENCE], "the target must survive the export unmodified"


def test_a_list_block_keeps_the_link_on_each_entry() -> None:
    payload = {
        "body": [
            {
                "kind": "list",
                "items": ["Mach 3+ city intel"],
                "links": [dict(EVIDENCE, standalone=True)],
            }
        ]
    }

    (block,) = body_of(payload)

    assert block["links"] == [dict(EVIDENCE, standalone=True)]


def test_a_block_without_links_gains_no_keys() -> None:
    payload = {"body": [{"kind": "paragraph", "text": "No anchor here.", "stray": "dropped"}]}

    assert body_of(payload) == [{"kind": "paragraph", "text": "No anchor here."}]


def test_a_record_without_a_target_is_not_evidence() -> None:
    payload = {
        "body": [
            {
                "kind": "paragraph",
                "text": "Two records, one target.",
                "links": [{"text": "here", "href": ""}, dict(EVIDENCE)],
            }
        ]
    }

    (block,) = body_of(payload)

    assert block["links"] == [EVIDENCE]


def test_the_links_round_trip_through_the_workbenchs_reader() -> None:
    """The acceptance: exported, then read by the composer as material, still linked."""
    payload = {"body": [{"kind": "paragraph", "text": "... is here.", "links": [dict(EVIDENCE)]}]}

    exported = body_of(payload)
    scenario = scenario_from_dict(_scenario(exported), origin="synthetic")

    assert scenario.item("a").body[0] == exported[0]
