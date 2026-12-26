"""Article chronology third consumer, timeline policy and O-U undated seam."""

from __future__ import annotations

from app.curated.contracts.composition_identity import build_section_identity
from app.curated.contracts.presentation import presentation_digest
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionContract,
    SectionEvent,
    SectionFacts,
    SectionInput,
    SectionOffer,
    SectionTypeRoles,
)
from app.curated.flow.section_engine import compose_section
from app.curated.flow.section_receipt import preview_receipt
from app.curated.style_packs import PACKS, pack_style, read_section_pack


def _contract(contract: SectionContract) -> SectionContract:
    return contract.model_copy(
        update={
            "capability_blocks": {"timeline": "start_times"},
            "capability_scores": {"timeline": 100},
            "reading_order": ("timeline",),
            "type_roles": SectionTypeRoles(),
            "presentation": contract.presentation.model_copy(
                update={"timeline": "release_timeline"}
            )
            if contract.presentation is not None
            else None,
        }
    )


def _input(events: tuple[SectionEvent, ...], *, name: str = "Chronology") -> SectionInput:
    offer = SectionOffer(
        id="article_chronology",
        kind="article",
        capabilities=("timeline",),
        facts=SectionFacts(
            title=name,
            deck="An article chronology fixture",
            zone="UTC",
            events=events,
        ),
    )
    return SectionInput(
        id="article_chronology",
        name=name,
        date="2026-12-01",
        mode="derived",
        seed=7,
        constraints=SectionConstraints(
            allowed_capabilities=("timeline",),
            required_capabilities=("timeline",),
            palette_from=None,
        ),
        sources=(offer,),
    )


def _events() -> tuple[SectionEvent, ...]:
    return (
        SectionEvent(
            id="m_b",
            label="Morning briefing",
            at="2026-12-01T10:00:00+00:00",
            end="",
            venue="The Hall",
            body="First note",
            credits=("Ada",),
        ),
        SectionEvent(
            id="m_a",
            label="Opening remarks",
            at="2026-12-01T10:00:00+00:00",
            end="",
            venue="The Online Room",
            body="Point note",
            credits=("Ben",),
        ),
        SectionEvent(
            id="m_interval",
            label="Panel",
            at="2026-12-01T11:00:00+00:00",
            end="2026-12-01T12:00:00+00:00",
            venue="The Hall",
            body="",
            credits=("Cora",),
        ),
    )


def _texts(result) -> str:
    assert result.plan is not None
    return "\n".join(
        line.text
        for one in result.plan.pages[0].primitives
        if one.type in ("text", "rows")
        for line in one.lines
    )


def test_article_chronology_reuses_the_timeline_recipe_and_late_fields() -> None:
    _m, contract, _preview = read_section_pack(PACKS / "release_room")
    style = pack_style(PACKS / "release_room")
    article = _contract(contract)
    result = compose_section(style, article, _input(_events()), "a4", page_id="article")
    assert not result.refused and result.plan is not None
    text = _texts(result)
    assert text.index("Morning briefing") < text.index("Opening remarks")
    assert "10:00" in text and "11:00\u201312:00" in text
    for word in ("The Hall", "First note", "Ada", "The Online Room", "Point note", "Ben", "Cora"):
        assert word in text
    shapes = [one for one in result.plan.pages[0].primitives if one.type == "shape"]
    circles = [mark for one in shapes for mark in one.shape if mark.kind == "circle"]
    assert len(circles) == 2
    time_labels = [
        line.text
        for one in result.plan.pages[0].primitives
        if one.type == "text"
        for line in one.lines
    ]
    assert time_labels.count("10:00") == 1


def test_timeline_recipe_policies_are_data_only() -> None:
    _m, contract, _preview = read_section_pack(PACKS / "release_room")
    style = pack_style(PACKS / "release_room")
    article = _contract(contract)
    recipe = style.presentation.recipes.timeline["release_timeline"]
    omit_recipe = recipe.model_copy(update={"end_policy": "omit", "venue_policy": "omit"})
    omit_style = style.model_copy(
        update={
            "presentation": style.presentation.model_copy(
                update={
                    "recipes": style.presentation.recipes.model_copy(
                        update={
                            "timeline": {
                                **style.presentation.recipes.timeline,
                                "release_timeline": omit_recipe,
                            }
                        }
                    )
                }
            )
        }
    )
    result = compose_section(omit_style, article, _input(_events()), "a4", page_id="article")
    assert not result.refused and result.plan is not None
    text = _texts(result)
    assert "12:00" not in text
    assert "The Hall" not in text
    assert "First note" in text and "Ada" in text
    date_recipe = recipe.model_copy(update={"tick_scale": "date"})
    date_style = omit_style.model_copy(
        update={
            "presentation": style.presentation.model_copy(
                update={
                    "recipes": style.presentation.recipes.model_copy(
                        update={
                            "timeline": {
                                **style.presentation.recipes.timeline,
                                "release_timeline": date_recipe,
                            }
                        }
                    )
                }
            )
        }
    )
    dated = compose_section(date_style, article, _input(_events()), "a4", page_id="article")
    assert "01 Dec" in _texts(dated)


def test_o_u_undated_policy_defaults_to_refuse_and_tail_is_an_explicit_data_flip() -> None:
    _m, contract, _preview = read_section_pack(PACKS / "release_room")
    style = pack_style(PACKS / "release_room")
    article = _contract(contract)
    events = (*_events(), SectionEvent(id="m_u", label="Undated note", at="", venue="", body=""))
    refused = compose_section(style, article, _input(events), "a4", page_id="article")
    assert refused.refused and any(one.code == "event_invalid" for one in refused.reasons)
    before_identity = build_section_identity(style, article, _input(events))
    before_digest = presentation_digest(style.presentation, article.presentation)
    old_recipe = style.presentation.recipes.timeline["release_timeline"]
    tail_recipe = old_recipe.model_copy(
        update={"undated": old_recipe.undated.model_copy(update={"mode": "tail"})}
    )
    tail_style = style.model_copy(
        update={
            "presentation": style.presentation.model_copy(
                update={
                    "recipes": style.presentation.recipes.model_copy(
                        update={
                            "timeline": {
                                **style.presentation.recipes.timeline,
                                "release_timeline": tail_recipe,
                            }
                        }
                    )
                }
            )
        }
    )
    after_digest = presentation_digest(tail_style.presentation, article.presentation)
    assert after_digest != before_digest
    tailed = compose_section(tail_style, article, _input(events), "a4", page_id="article")
    assert not tailed.refused and tailed.plan is not None
    text = _texts(tailed)
    assert "Undated note" in text and "date not announced" in text
    assert any(one.code == "event_undated" for one in tailed.plan.pages[0].reasons)
    after_identity = build_section_identity(tail_style, article, _input(events))
    receipt = preview_receipt(
        tail_style, article, _input(events), frames=("a4",), expected=before_identity
    )
    assert receipt.status == "diverged"
    assert "presentation_digest_differs" in {one.code for one in receipt.reasons}
    assert after_identity.identity_digest != before_identity.identity_digest
    no_word = tail_style.model_copy(
        update={
            "labels": {k: v for k, v in tail_style.labels.items() if k != "section.event.undated"}
        }
    )
    missing = compose_section(no_word, article, _input(events), "a4", page_id="article")
    assert missing.refused and any(one.code == "word_missing" for one in missing.reasons)
