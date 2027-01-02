"""A source's behaviour is data it declares, never a name the engine reads.

Three rules used to name a source (`EXTENSIBILITY-GAPS.md` G6, G7, G10): the video form read
`platform == "youtube"`, the source name and the title trim read `plugin_id == "youtube"`, and the
back page's grouped rows read `GROUPED_SOURCE_HINTS = ("anilist",)`. Each is now a closed manifest
`[behaviours]` declaration carried on StoredVersion, and the falsifier is a *new* source whose
manifest declares a capability and gets the behaviour with no engine line and no boolean table.

D17 sits in the same seam: an AniList card with nothing aired is a listing, and a listing is never
priced in reading minutes (design §13, "Anime shows what aired").
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from app.curated.contracts.form import judge_form
from app.curated.facts import adapters, build_facts
from app.curated.facts.adapter_types import Draft, StoredVersion
from tests.test_curated_facts import anilist, version
from thedailytea_sdk.manifest import declarations_from_manifest, load_manifest

ENGINE = Path(__file__).resolve().parents[1] / "app/curated"


def fixture_draft(version: StoredVersion) -> Draft:
    """A new source's adapter: it answers what its payload can answer, and nothing more."""
    return Draft(kind="article", body=[], creator="A Fixture Desk")


def test_a_new_source_declares_a_capability_and_the_engine_honours_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The falsifier: one adapter line, one manifest declaration, zero engine lines."""
    monkeypatch.setitem(adapters.ADAPTERS, "fixture_source", fixture_draft)
    stored = version(
        "fixture_source",
        {"title": "Six ferries, one pier", "video": {"channel_title": "Pier Weekly"}},
        source_id="fixture_source",
        behaviours=frozenset({"own_channel", "group_rows"}),
    )
    facts = build_facts(stored)
    assert facts.source_name == "Pier Weekly", "the declared channel is the publisher's own name"
    assert facts.source_name_kind == "stated"
    assert facts.group_rows is True, "the declared grouping reaches the back page's fact"


def test_a_manifest_behaviour_reaches_facts_with_no_engine_edit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "plugin.toml"
    path.write_text(
        'id = "fixture_source"\nname = "Fixture"\nversion = "1.0.0"\n'
        'sdk = ">=1.8,<2.0"\nproduces = ["article@1"]\n'
        '[behaviours]\ncapabilities = ["own_channel", "group_rows"]\n',
        encoding="utf-8",
    )
    manifest = load_manifest(path)
    declarations = declarations_from_manifest(manifest)
    monkeypatch.setitem(adapters.ADAPTERS, "fixture_source", fixture_draft)
    stored = version(
        "fixture_source",
        {"title": "Six ferries, one pier", "video": {"channel_title": "Pier Weekly"}},
        source_id="fixture_source",
        behaviours=declarations.behaviours,
    )
    facts = build_facts(stored)
    assert facts.source_name == "Pier Weekly"
    assert facts.group_rows is True


def test_a_source_that_declares_nothing_gets_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative control: the same adapter with no declaration is an ordinary article source."""
    monkeypatch.setitem(adapters.ADAPTERS, "plain_source", fixture_draft)
    stored = version(
        "plain_source",
        {"title": "Six ferries, one pier", "video": {"channel_title": "Pier Weekly"}},
        source_id="plain_source",
    )
    facts = build_facts(stored)
    assert facts.source_name != "Pier Weekly", "an undeclared channel is not read as a publisher"
    assert facts.group_rows is False


def test_the_video_form_reads_the_kind_not_the_platform_name() -> None:
    """G6: `kind` is the adapter's fact, so no source's name decides the form."""
    video = judge_form(title="A ferry crossing", deck=None, body=[], kind="video")
    named = judge_form(
        title="A ferry crossing", deck=None, body=[], kind="article", platform="youtube"
    )
    assert video.form == "video"
    assert named.form != "video", "a platform's name alone makes no video"


@pytest.mark.parametrize("name", ["form.py", "build.py", "more_entries.py"])
def test_no_engine_file_compares_a_source_name(name: str) -> None:
    """The sweep: no `plugin_id == "<name>"` and no `platform == "<name>"` in the engine."""
    where = "contracts" if name == "form.py" else ("flow" if name == "more_entries.py" else "")
    source = (ENGINE / where / name).read_text() if where else (ENGINE / "facts" / name).read_text()
    assert not re.search(r"""plugin_id\s*(==|!=)\s*['"]""", source), "a plugin id is never a rule"
    assert not re.search(r"""platform\s*(==|!=)\s*['"]""", source), "a platform is never a rule"
    assert "GROUPED_SOURCE_HINTS" not in source, "the back page's grouping is declared, not hinted"


def test_first_party_manifests_declare_their_behaviours() -> None:
    root = Path(__file__).resolve().parents[2]
    anilist_manifest = load_manifest(root / "plugins" / "anilist" / "plugin.toml")
    youtube_manifest = load_manifest(root / "plugins" / "youtube" / "plugin.toml")
    assert declarations_from_manifest(anilist_manifest).behaviours == frozenset({"group_rows"})
    assert declarations_from_manifest(youtube_manifest).behaviours == frozenset({"own_channel"})
    assert not hasattr(adapters, "CAPABILITIES")
    assert not hasattr(adapters, "capabilities")
    assert importlib.util.find_spec("app.curated.facts.adapters.capabilities") is None


def test_a_show_card_with_nothing_aired_is_a_listing_and_costs_no_minutes() -> None:
    """D17: a card of what is to come is not a piece to read (design §13)."""
    payload = anilist(
        title="Frieren",
        url="https://anilist.co/anime/154587",
        summary="Coming up on your list. Trending anime on AniList.",
    )
    facts = build_facts(version("anilist", payload))
    assert facts.shape == "listing"
    assert facts.length is None, "a listing states no reading minutes"


def test_a_schedule_item_is_a_listing_and_costs_no_minutes() -> None:
    payload = anilist(
        title="Frieren",
        url="https://anilist.co/anime/154587",
        summary="Coming up on your list.",
        body=[{"kind": "paragraph", "text": "The next episode airs Monday."}],
    )
    facts = build_facts(version("anilist", payload))
    assert facts.shape == "listing"
    assert facts.length is None


def test_an_aired_episode_stays_an_episode_and_keeps_its_kind() -> None:
    facts = build_facts(version("anilist", anilist()))
    assert facts.kind == "episode"
    assert facts.shape != "listing", "what aired is not a listing"
    assert facts.episode == 5
