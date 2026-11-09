"""The edition's voice: chosen from the material, and explained in reasons."""

from pathlib import Path

import pytest
from composition_workbench.experimental import look, voice
from composition_workbench.experimental.measure import Measure
from composition_workbench.model import load_scenario

SCENARIOS = Path(__file__).parents[1] / "scenarios"


def _load(name: str):
    return load_scenario(SCENARIOS / f"{name}.json")


@pytest.fixture(scope="module")
def harbour():
    return _load("harbour-issue")


@pytest.fixture(scope="module")
def mixed():
    return _load("mixed-kinds")


def test_the_material_chooses_the_voice(harbour, mixed):
    """A picture paper and a paper of small type are not the same edition.

    Harbour carries four pictures at 900 px or more, a third of its issue, so it
    prints as a picture paper. Mixed kinds carries two of ten, and its longest read
    costs twenty-one rows: it is a type paper, and it prints in the house voice.
    """
    rich = voice.choose(harbour)
    assert rich.look.name == "picture-led"
    assert rich.loud, "four large pictures and a forty-eight-row read earn a loud page"

    plain = voice.choose(mixed)
    assert plain.look.name == "paper-7"
    assert not plain.loud
    assert plain.gesture.kind == "none"


def test_an_issue_of_several_kinds_prints_in_the_expressive_voice():
    """Three kinds of material cannot share one tempo, so the issue says so."""
    chosen = voice.choose(_load("media-issue"))
    assert chosen.look.name == "expressive"
    codes = [reason["code"] for reason in chosen.reasons]
    assert "many-kinds" in codes


def test_the_bend_touches_one_axis_and_no_other(harbour):
    """A loud issue moves its pictures forward and changes nothing else.

    The palette, the events and every other weight stay the curator's. A voice that
    quietly rewrote the inks would make the look files decorative, and the owner
    could no longer curate one.
    """
    chosen = voice.choose(harbour)
    source = next(look for look in _catalogue() if look.name == "picture-led")
    assert chosen.look.palette == source.palette
    assert chosen.look.devices == source.devices
    assert chosen.look.events == source.events
    bent = {
        key: value
        for key, value in chosen.look.weights.items()
        if source.weights.get(key) != value
    }
    assert list(bent) == ["picture"]


def test_every_choice_is_a_structured_reason(harbour):
    """Reasons are `{kind, code, params}`, never prose."""
    chosen = voice.choose(harbour)
    assert chosen.reasons
    for reason in chosen.reasons:
        assert set(reason) == {"kind", "code", "params"}
        assert isinstance(reason["code"], str) and reason["code"]
        assert isinstance(reason["params"], dict)


def test_the_voice_composes_the_edition_it_chose(harbour):
    """The edition prints in the soundest voice, and says which one and why.

    The material asks for a picture paper. Today the composer prints that voice with
    last-resort pages, so the paper disposes: it prints the house voice and records
    `voice-did-not-print` with the look it wanted. The record is the point — a
    reader of the wall can see the disagreement instead of a paper that pretends.
    """
    plan = voice.compose(harbour)
    recorded = plan.meta["voice"]
    codes = [reason["code"] for reason in recorded["reasons"]]
    catalogue = {entry.name: entry for entry in look.load_all(voice.LOOKS_DIR)}
    printed = catalogue[recorded["look"]]
    # The recorded look must be the look whose palette the pages print, and a
    # fallback must say so. A name whitelist drifted; this cannot.
    assert plan.tokens.palette == printed.palette, "the pages print the voice they name"
    if recorded["look"] != voice.choose(harbour).look.name:
        assert "voice-did-not-print" in codes
        assert recorded["loud"] is True, "the issue still earned a loud page"
    assert any(decision.startswith("Voice:") for decision in plan.decisions)
    assert plan.pages, "the voice must produce a paper, not a decision"


def test_a_quiet_issue_earns_no_loud_page(mixed):
    """A short issue is not a failure to be loud."""
    chosen = voice.choose(mixed)
    assert chosen.gesture.earned is False
    assert chosen.gesture.page is None
    assert chosen.gesture.reason is None


def test_evidence_counts_the_material_and_nothing_else(harbour):
    """No topic, no title, no tag: pictures, media, figures, kinds, length."""
    evidence = voice.survey(harbour, Measure(harbour))
    assert evidence.items == len(harbour.items)
    assert evidence.large_pictures == 4
    assert evidence.kinds == 1
    assert 40 <= evidence.longest_rows <= 60
    assert evidence.sections == 3


def _catalogue():
    from composition_workbench.experimental import look

    return look.load_all(voice.LOOKS_DIR)


def test_the_catalogue_is_the_vocabulary(harbour):
    """A look a curator has not written cannot be chosen by the material."""
    narrowed = tuple(look for look in _catalogue() if look.name != "picture-led")
    chosen = voice.choose(harbour, catalogue=narrowed)
    assert chosen.look.name in {look.name for look in narrowed}
    assert chosen.look.name != "picture-led"


def test_the_chosen_voice_reaches_the_pages(harbour, mixed):
    """Two issues of one app, two papers, no setting touched."""
    rich = voice.compose(harbour)
    plain = voice.compose(mixed)
    catalogue = {entry.name: entry for entry in look.load_all(voice.LOOKS_DIR)}
    for plan in (rich, plain):
        # Whatever voice a corpus earns, the pages print the palette of the look the
        # plan names. A snapshot of "both print the house voice" was true once and
        # said nothing about that.
        assert plan.tokens.palette == catalogue[plan.meta["voice"]["look"]].palette
    assert rich.label != plain.label
