"""One data-row kind-policy registry drives facts, editor, facets, forms and exports.

A new non-music kind is a registry row plus source data; unknown types still take the generic
fallback row. Existing kind words, default rundown groups and facets stay identical.
"""

from __future__ import annotations

import asyncio
import copy
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.facets import facets_of
from app.curated.contracts import kind_policy, kind_policy_export
from app.curated.contracts.form import judge_form
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionInput,
    SectionIntent,
)
from app.curated.contracts.sections import (
    DEFAULT_RUNDOWN_GROUPS,
    default_rundown_groups,
    group_of_kind,
)
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.material_offers import offer_from_declared
from app.curated.flow.section_engine import compose_sections
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.curated.styles import load_style
from app.plugins.builtin import BUILTIN_PLUGINS_DIR
from app.plugins.host import PluginHost
from tests.curated_editor_fixtures import edit, edition
from tests.curated_picture_fixtures import drawn_picture

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "backend" / "tests" / "fixtures" / "plugins"
PLUGIN_DIR = FIXTURES / "festival_schedule_demo"
PICTURE_URL = (
    "https://owned-fixtures.thedailytea.invalid/section/festival_programme/quiet-poster-v1.png"
)
AT = datetime(2027, 6, 1, 9, 0, tzinfo=UTC)


def _registry_document() -> dict[str, Any]:
    return json.loads(kind_policy.TABLE.read_text(encoding="utf-8"))


def _write_registry(path: Path, document: dict[str, Any]) -> Path:
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _festival_row(**changed: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "kind": "festival",
        "words": {"label": "Festival", "selectable": True},
        "editor": {
            "feature": False,
            "reading": False,
            "coming_up": False,
            "length_unit": "watch",
        },
        "rundown_group": "watch",
        "facets": {"adapter": "event", "aspect": None},
        "renderer": "photo",
        "form": "event",
        "envelope": True,
    }
    row.update(changed)
    return row


def _ctx() -> Any:
    return type(
        "Ctx",
        (),
        {
            "now": staticmethod(lambda: AT),
            "state": {},
            "log": staticmethod(lambda *args, **kwargs: None),
        },
    )()


def _loaded(tmp_path: Path) -> tuple[Any, list[dict[str, Any]]]:
    target = tmp_path / "plugins" / "festival_schedule_demo"
    shutil.copytree(PLUGIN_DIR, target, ignore=shutil.ignore_patterns("__pycache__"))
    host = PluginHost(BUILTIN_PLUGINS_DIR, target.parent)
    loaded, _skipped = host.discover()
    plugin = next(one for one in loaded if one.manifest.id == "festival_schedule_demo")
    items = asyncio.run(plugin.module.fetch(_ctx(), {"festival": "harbour"}))
    return plugin, items


def _version(plugin: Any, item: dict[str, Any]) -> StoredVersion:
    return StoredVersion(
        item_id=item["external_id"],
        version_id=f"{item['external_id']}-v1",
        source_id="source-1",
        plugin_id=plugin.manifest.id,
        type=item["type"],
        payload=item["payload"],
        title=item["title"],
        url=item["url"],
        published_at=item["published_at"],
        outlet="Harbour Festival",
        facts_contract=plugin.manifest.facts_contract,
        facts_capabilities=plugin.manifest.facts_capabilities,
        behaviours=frozenset(plugin.manifest.behaviours),
    )


def test_registry_rows_keep_the_existing_vocabularies() -> None:
    old_kind_words = {
        "album",
        "anime_episode",
        "article",
        "audio",
        "event",
        "newsletter",
        "photo",
        "podcast",
        "release",
        "status_event",
        "track",
        "video",
    }
    assert kind_policy.kind_words() == old_kind_words
    assert kind_policy.kind_for_type("video") == "video"
    assert kind_policy.kind_for_type("album") == "album"
    assert kind_policy.kind_for_type("package_delivery") == "article"
    assert kind_policy.kind_for_type("audio") == "article"
    assert {
        kind: group_of_kind(DEFAULT_RUNDOWN_GROUPS, kind)
        for group in DEFAULT_RUNDOWN_GROUPS
        for kind in group.kinds
    } == {
        "article": "read",
        "event": "read",
        "video": "watch",
        "episode": "watch",
        "album": "listen",
        "track": "listen",
        "podcast": "listen",
    }
    rules = {row.kind: row for row in kind_policy.rows()}
    assert rules["article"].editor.reading is True
    assert rules["article"].editor.feature is True
    assert rules["event"].editor.feature is False
    assert rules["upcoming"].editor.coming_up is True
    assert rules["album"].editor.length_unit == "listen"
    assert rules["video"].form == "video"
    assert rules["podcast"].form == "audio"
    assert rules["photo"].renderer == "photo"
    assert rules["release"].renderer == "release"
    assert rules["status_event"].renderer == "status_event"
    assert kind_policy.label_for("article") == "Writing"
    assert kind_policy.label_for("blog") == "Blog"


def _aspect(type_word: str) -> tuple[int, int] | None:
    art = facets_of(type_word, "A", {"image": {"url": "https://x.test/a.png"}}).art
    return art.aspect if art is not None else None


def test_existing_facets_and_fallback_stay_byte_identical() -> None:
    assert _aspect("audio") == (1, 1)
    assert _aspect("podcast") == (1, 1)
    assert _aspect("photo") == (3, 2)
    assert _aspect("anime_episode") == (2, 3)
    release = facets_of("release", "R", {"repository": "tea"})
    assert release.subtitle == "tea"
    status = facets_of("status_event", "S", {"service": "tea", "status": "green"})
    assert (status.subtitle, status.badge) == ("tea", "green")
    unknown = facets_of("package_delivery", "Parcel", {"subtitle": "door"})
    assert unknown.subtitle == "door"


def test_unknown_and_declared_kinds_fall_back_generically() -> None:
    fallback = kind_policy.rule_for("package_delivery")
    assert fallback.kind == "article"
    assert fallback.facets.adapter == "generic"
    assert fallback.renderer == "article"
    assert fallback.editor.reading is True
    assert fallback.editor.feature is True
    assert fallback.rundown_group == "read"
    assert kind_policy.label_for("package_delivery") == "Package_delivery"


def test_row_change_moves_group_words_facet_renderer_and_form_without_code(
    tmp_path: Path, monkeypatch: Any
) -> None:
    base_doc = _registry_document()
    base_doc["kinds"].append(_festival_row())
    base_path = _write_registry(tmp_path / "base.json", base_doc)
    monkeypatch.setattr(kind_policy, "TABLE", base_path)

    assert kind_policy.kind_words() >= {"festival"}
    assert kind_policy.kind_for_type("festival") == "festival"
    assert kind_policy.label_for("festival") == "Festival"
    assert group_of_kind(DEFAULT_RUNDOWN_GROUPS, "festival") is None
    base_groups = {group.group_id: list(group.kinds) for group in default_rundown_groups()}
    assert "festival" in base_groups["watch"]
    assert kind_policy.rule_for("festival").form == "event"

    base_facets = facets_of(
        "festival",
        "Harbour",
        {"starts_at": "2027-06-12T18:00:00+01:00", "tags": ["longform"]},
        published_at=AT,
    )
    assert base_facets.when_kind == "starts"

    changed_doc = copy.deepcopy(base_doc)
    festival = next(row for row in changed_doc["kinds"] if row["kind"] == "festival")
    festival["words"]["label"] = "Festival programme"
    festival["rundown_group"] = "listen"
    festival["facets"]["adapter"] = "article"
    festival["renderer"] = "release"
    festival["form"] = "notice"
    changed_path = _write_registry(tmp_path / "changed.json", changed_doc)
    monkeypatch.setattr(kind_policy, "TABLE", changed_path)

    assert kind_policy.label_for("festival") == "Festival programme"
    changed_groups = {group.group_id: list(group.kinds) for group in default_rundown_groups()}
    assert "festival" in changed_groups["listen"]
    assert changed_groups["watch"].count("festival") == 0
    assert kind_policy.rule_for("festival").form == "notice"
    changed_facets = facets_of(
        "festival",
        "Harbour",
        {"starts_at": "2027-06-12T18:00:00+01:00", "tags": ["longform"]},
        published_at=AT,
    )
    assert changed_facets.when_kind == "published"
    assert changed_facets.badge == "Long read"

    assert kind_policy_export.export(kind_policy.table(base_path)) != kind_policy_export.export(
        kind_policy.table(changed_path)
    )


def test_declared_festival_kind_builds_judges_plans_and_composes_from_data_only(
    tmp_path: Path, monkeypatch: Any
) -> None:
    document = _registry_document()
    document["kinds"].append(_festival_row())
    path = _write_registry(tmp_path / "kind_policy.json", document)
    monkeypatch.setattr(kind_policy, "TABLE", path)

    plugin, items = _loaded(tmp_path)
    items = [
        {**item, "payload": {"facts": {**item["payload"]["facts"], "kind": "festival"}}}
        for item in items
    ]
    assert all(item["payload"]["facts"]["kind"] == "festival" for item in items)
    facts = build_facts(_version(plugin, items[0]))
    assert facts.kind == "festival"
    assert facts.form is None
    judged = judge_form(
        title=facts.title,
        deck=facts.deck,
        body=facts.body,
        kind=facts.kind,
        declared_form=facts.form,
    )
    assert judged.form == "event"
    assert judged.basis == "source"
    assert judged.evidence[0].code == "source_kind"

    plan = edit(edition(facts), style=load_style())
    assert {group.group_id: group.item_ids for group in plan.rundown} == {"watch": [facts.item_id]}

    document["kinds"][-1]["rundown_group"] = "listen"
    moved_path = _write_registry(tmp_path / "kind_policy_moved.json", document)
    monkeypatch.setattr(kind_policy, "TABLE", moved_path)
    moved_plan = edit(edition(facts), style=load_style())
    assert {group.group_id: group.item_ids for group in moved_plan.rundown} == {
        "listen": [facts.item_id]
    }

    document["kinds"][-1]["rundown_group"] = "watch"
    back_path = _write_registry(tmp_path / "kind_policy_back.json", document)
    monkeypatch.setattr(kind_policy, "TABLE", back_path)
    offer = offer_from_declared(
        _version(plugin, items[0]),
        source_key="harbour",
        picture_facts=drawn_picture(
            url=PICTURE_URL,
            kind="illustration",
            aspect="4:5",
            size=(1200, 1500),
            credit="Owned synthetic poster fixture",
            caption="Owned synthetic poster fixture, not a real event poster",
        ).facts,
    )
    pack = PACKS / "festival_programme"
    _manifest, contract, _preview = read_section_pack(pack)
    result = compose_sections(
        pack_style(pack),
        contract,
        SectionInput(
            id="festival_schedule_demo",
            name="Harbour Festival",
            date="2027-06-12",
            intent=SectionIntent(emphasis="quiet"),
            mode="derived",
            seed=20270612,
            constraints=SectionConstraints(
                allowed_capabilities=("ordered_rows",),
                required_capabilities=("ordered_rows",),
            ),
            form_preference=("plate_hero",),
            sources=(offer,),
        ),
        frames=("a4", "phone"),
        page_id=pack.name,
    )
    a4 = result["a4"]
    assert not a4.refused, a4.reasons
    assert a4.plan is not None
    text = " ".join(
        line.text
        for page in a4.plan.pages
        for primitive in page.primitives
        if primitive.type in ("text", "rows")
        for line in primitive.lines
    )
    assert "Opening Recital" in text
