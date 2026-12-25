"""The accessible twin: linear XHTML and EPUB 3 from Facts and an EditorialPlan."""

from __future__ import annotations

import html
import io
import zipfile
from html.parser import HTMLParser
from typing import Any
from xml.etree import ElementTree

import pytest

from app.curated.contracts.blocks import BodyBlock, TableRow
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan, Preset
from app.curated.contracts.facts import ItemFacts
from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.services.accessible_twin import (
    TwinExportError,
    TwinProvenance,
    linear_edition_html,
    linear_item_order,
)
from app.services.accessible_twin_epub import linear_edition_epub
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_picture_fixtures import drawn_picture

XC = "http://www.w3.org/1999/xhtml"
OPF = "http://www.idpf.org/2007/opf"
DC_ELEMENTS = "http://purl.org/dc/elements/1.1/"
EPUB_NS = "http://www.idpf.org/2007/ops"
CONTAINER_NS = "urn:oasis:names:tc:opendocument:xmlns:container"
CONTAINER = f"{{{CONTAINER_NS}}}rootfile"
PRESET = Preset(time="short", lean="read", articles="full", medium="screen")
PROVENANCE = TwinProvenance(
    edition_number=12,
    local_date="2026-11-15",
    composed_at="2026-11-15T07:30:00Z",
    manifest_digest="sha256:" + "a" * 64,
    composition_version="curated/14",
    plan_schema_version=14,
    retention_mode="smart_clean",
    frozen_layout_sha256="sha256:" + "b" * 64,
    frozen_sources_sha256="sha256:" + "c" * 64,
    omitted_count=2,
)


class Document(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[tuple[str, str | None]] = []
        self.attr_names: set[str] = set()
        self.ids: list[str] = []
        self.entries: list[str] = []
        self.headings: list[tuple[int, str]] = []
        self.images: list[dict[str, str | None]] = []
        self.links: list[dict[str, str | None]] = []
        self.text: list[str] = []
        self._heading: int | None = None
        self._heading_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        values = dict(attrs)
        self.attrs.extend(attrs)
        self.attr_names.update(name for name, _ in attrs)
        if values.get("id"):
            self.ids.append(str(values["id"]))
        if values.get("data-item-id"):
            self.entries.append(str(values["data-item-id"]))
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = int(tag[1])
            self._heading_text = []
        if tag == "img":
            self.images.append(values)
        if tag == "a":
            self.links.append(values)

    def handle_endtag(self, tag: str) -> None:
        if self._heading is not None and tag == f"h{self._heading}":
            self.headings.append((self._heading, "".join(self._heading_text).strip()))
            self._heading = None

    def handle_data(self, data: str) -> None:
        self.text.append(data)
        if self._heading is not None:
            self._heading_text.append(data)


def parse(markup: str) -> Document:
    document = Document()
    document.feed(markup)
    document.close()
    return document


def entry_of(item_id: str, *, mode: str = "full", **extra: Any) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "mode": mode,
        "weight": 0,
        "reasons": [{"kind": "editor", "code": "test.selected", "params": {}}],
        **extra,
    }


def plan_for(
    features: list[dict[str, Any]] | None = None,
    *,
    order: list[str] | None = None,
    pairings: list[dict[str, Any]] | None = None,
    rundown: list[dict[str, Any]] | None = None,
    coming: list[str] | None = None,
    more: list[dict[str, Any]] | None = None,
    label: str = "Test edition",
) -> EditorialPlan:
    features = features or []
    rundown = rundown or []
    if not features:
        rundown = rundown or [{"group_id": "read", "item_ids": ["row"], "features": []}]
    payload = {
        "schema_version": SCHEMA_VERSION,
        "edition_id": "ed-test",
        "date": "2026-11-15",
        "label": label,
        "inputs": {
            "preset": PRESET.model_dump(),
            "favourites": {},
            "reader_name": "Reader",
            "facts_version": "facts-1",
        },
        "kind": "edition" if features else "rundown",
        "lead": features[0]["item_id"] if features else None,
        "features": features,
        "order": [one["item_id"] for one in features] if order is None else order,
        "pairings": pairings or [],
        "rundown": rundown,
        "rundown_more": more or [],
        "coming_up": coming or [],
        "extent": {"read": 0, "watch": 0, "listen": 0},
        "counts": {
            "features": len(features),
            "rundown": sum(len(group["item_ids"]) for group in rundown),
        },
    }
    return EditorialPlan.model_validate(payload)


def by_id(*items: ItemFacts) -> dict[str, ItemFacts]:
    return {item.item_id: item for item in items}


def _epub_member(epub: bytes, name: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(epub)) as archive:
        return archive.read(name)


def _opf(epub: bytes) -> ElementTree.Element:
    return ElementTree.fromstring(_epub_member(epub, "OEBPS/content.opf"))  # noqa: S314


def _meta(root: ElementTree.Element, prop: str) -> list[str]:
    return [
        (element.text or "").strip()
        for element in root.findall(f".//{{{OPF}}}meta")
        if element.attrib.get("property") == prop
    ]


def test_linear_order_follows_plan_reading_order_and_ignores_unplaced_facts() -> None:
    a = facts("a", title="Alpha story", minutes=4)
    b = facts("b", title="Beta story", minutes=4, source="src2")
    extra = facts("extra", title="Unplaced secret story", minutes=4)
    plan = plan_for([entry_of("a"), entry_of("b")], order=["b", "a"])
    markup = linear_edition_html(plan, by_id(a, b, extra))
    document = parse(markup)
    assert linear_item_order(plan) == ("b", "a")
    assert document.entries == ["b", "a"]
    assert "Unplaced secret story" not in "".join(document.text)
    assert "Alpha story" in "".join(document.text)
    toc = [link["href"] for link in document.links if str(link.get("href", "")).startswith("#")]
    assert toc == ["#entry-1", "#entry-2"]


def test_missing_required_facts_raise_and_unpinned_more_items_are_a_stated_count() -> None:
    missing = plan_for([entry_of("a")])
    with pytest.raises(TwinExportError) as raised:
        linear_edition_html(missing, by_id(facts("b")))
    assert raised.value.code == "missing_facts"
    assert raised.value.item_id == "a"

    a = facts("a", title="Alpha story", minutes=4)
    more_item = facts("m-more", title="Unpinned More story", minutes=4)
    plan = plan_for(
        [entry_of("a")],
        more=[
            {
                "source_id": "src2",
                "source_name": "Harbour More",
                "count": 2,
                "item_ids": ["m-more", "m-capped"],
                "capped_count": 0,
            }
        ],
    )
    assert linear_item_order(plan) == ("a", "m-more", "m-capped")
    markup = linear_edition_html(plan, by_id(a, more_item))
    document = parse(markup)
    assert document.entries == ["a", "m-more"]
    text = "".join(document.text)
    assert "Harbour More" in text
    assert "2 more" in text
    without_more = linear_edition_html(plan, by_id(a))
    assert "Unpinned More story" not in "".join(parse(without_more).text)


def test_feature_mode_notice_skips_body_while_full_uses_the_editor_cut() -> None:
    notice = facts("notice", title="A notice", minutes=4, words=600)
    notice = notice.model_copy(update={"deck": "The notice deck."})
    notice_plan = plan_for([entry_of("notice", mode="notice")])
    markup = linear_edition_html(notice_plan, by_id(notice))
    document = parse(markup)
    text = "".join(document.text)
    assert "A notice" in text
    assert "The notice deck." in text
    assert notice.creator.name in text
    assert "word word word" not in text
    assert not document.images

    blocks = [
        BodyBlock(
            kind="paragraph",
            text=f"distinct opening {number} " + "word " * 80 + ".",
            words=82,
        )
        for number in range(8)
    ]
    long_item = facts("long", title="A long story", minutes=4, words=656)
    long_item = long_item.model_copy(update={"body": tuple(blocks)})
    long_plan = edit(edition(long_item))
    feature = long_plan.features[0]
    assert feature.cut is not None and feature.cut.kind == "at_break"
    long_markup = linear_edition_html(long_plan, by_id(long_item))
    long_document = parse(long_markup)
    long_text = "".join(long_document.text)
    printed = [block.text for block in feature.cut.blocks]
    assert printed
    assert printed[0] in long_text
    omitted = [block for block in long_item.body if block.text not in printed]
    assert omitted
    assert any(block.text not in long_text for block in omitted)


def test_rich_blocks_keep_semantics_and_escape_unsafe_content() -> None:
    picture = drawn_picture(
        kind="photograph",
        url="https://example.test/lead.jpg?a=1&b=2",
        label='A "safe" <label>',
        caption="Lead caption <b>bad</b>",
        credit="AP & Co",
    )
    body_picture = drawn_picture(
        kind="illustration",
        url="javascript:alert(1)",
        caption="Body caption",
    )
    blocks = [
        BodyBlock(kind="paragraph", text='<script>alert("p")</script> & more'),
        BodyBlock(kind="heading", text="Subhead <x>", level=1),
        BodyBlock(kind="quote", text="Quoted words", by='Ana "Q" <b>'),
        BodyBlock(kind="list", items=["one <i>", "two & three"]),
        BodyBlock(kind="image", picture=body_picture, caption="Figure <caption>"),
        BodyBlock(kind="code", text="if (a < b && c > d) {}"),
        BodyBlock(kind="divider"),
        BodyBlock(
            kind="table",
            caption="Table <caption>",
            header=["H1", "H2"],
            rows=[TableRow(cells=["a & b", "<c>"]), TableRow(cells=["band"], band=True)],
        ),
    ]
    item = facts("rich", title='<script>alert("t")</script> & story', minutes=4)
    item = item.model_copy(
        update={
            "body": tuple(blocks),
            "picture": picture,
            "creator": item.creator.model_copy(update={"name": 'Ana "Q" <b>'}),
            "outlet": "Harbour & Notes",
            "deck": "<img src=x onerror=alert(1)>",
            "url": "javascript:alert(1)",
        }
    )
    plan = plan_for([entry_of("rich")])
    markup = linear_edition_html(plan, by_id(item))
    document = parse(markup)
    assert "<script>" not in markup
    assert "script" not in document.tags
    assert "onerror" not in document.attr_names
    assert "javascript:" not in markup
    assert "h2" in document.tags and "h3" in document.tags
    assert "blockquote" in document.tags and "ul" in document.tags and "li" in document.tags
    assert "figure" in document.tags and "figcaption" in document.tags
    assert "pre" in document.tags and "code" in document.tags and "hr" in document.tags
    assert "table" in document.tags and "th" in document.tags and "td" in document.tags
    assert "colspan" in document.attr_names
    assert html.unescape(str(document.images[0]["alt"])) == 'A "safe" <label>'
    text = "".join(document.text)
    assert '<script>alert("p")</script> & more' in text
    assert "Quoted words" in text
    assert "Lead caption <b>bad</b>" in text
    for link in document.links:
        href = str(link.get("href") or "")
        assert not href.lower().startswith("javascript:")
    for image in document.images:
        assert not str(image.get("src") or "").lower().startswith("javascript:")
    ElementTree.fromstring(markup)  # noqa: S314


def test_alt_text_comes_from_picture_facts_and_is_never_empty() -> None:
    labelled = facts("labelled", title="Story title", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="https://example.test/a.jpg",
                label="A labelled picture",
                caption="A caption",
                credit="Photo credit",
            )
        }
    )
    captioned = facts("captioned", title="Captioned story", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="https://example.test/b.jpg",
                caption="The caption is the description",
            )
        }
    )
    fallback = facts("fallback", title="Fallback story title", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="https://example.test/c.jpg",
                credit="Only a credit",
            )
        }
    )
    plan = plan_for([entry_of("labelled"), entry_of("captioned"), entry_of("fallback")])
    markup = linear_edition_html(plan, by_id(labelled, captioned, fallback))
    document = parse(markup)
    alts = [str(image.get("alt")) for image in document.images]
    assert len(alts) == 3
    assert all(alt.strip() for alt in alts)
    assert "A labelled picture" in alts
    assert "The caption is the description" in alts
    assert "Fallback story title" in alts
    assert all("Photo credit" not in alt and "Only a credit" not in alt for alt in alts)
    text = "".join(document.text)
    assert "A caption" in text and "Photo credit" in text


def test_missing_and_unsafe_pictures_are_described_honestly_without_images() -> None:
    missing_facts = drawn_picture(
        kind="photograph",
        url="https://example.test/missing.jpg",
        label="The pier at dawn",
        credit="Photo credit",
    )
    missing_facts = missing_facts.model_copy(
        update={
            "facts": missing_facts.facts.model_copy(
                update={
                    "affordance": missing_facts.facts.affordance.model_copy(
                        update={
                            "usable_work_art": False,
                            "refusal": "missing_file",
                            "measured": False,
                        }
                    )
                }
            )
        }
    )
    missing = facts("missing", title="Missing picture story", minutes=4).model_copy(
        update={"picture": missing_facts}
    )
    unsafe = facts("unsafe", title="Unsafe picture story", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="http://[broken",
                caption="Unsafe address caption",
                credit="Unsafe credit",
            )
        }
    )
    credential = facts("credential", title="Credential story", minutes=4).model_copy(
        update={
            "url": "https://user:pass@example.test/story",
            "picture": drawn_picture(
                kind="photograph",
                url="https://user:pass@example.test/pic.jpg",
                label="A credentialed picture",
            ),
        }
    )
    plan = plan_for([entry_of("missing"), entry_of("unsafe"), entry_of("credential")])
    markup = linear_edition_html(plan, by_id(missing, unsafe, credential))
    document = parse(markup)
    assert not document.images
    roles = [value for name, value in document.attrs if name == "role"]
    assert roles.count("img") == 3
    text = "".join(document.text)
    assert "The pier at dawn" in text
    assert text.count("Picture unavailable in this edition.") == 3
    assert "Photo credit" in text and "Unsafe credit" in text
    assert "A credentialed picture" in text
    assert "user:pass@" not in markup
    assert "broken" not in "".join(str(value) for _, value in document.attrs if value)

    epub = linear_edition_epub(plan, by_id(missing, unsafe, credential))
    root = _opf(epub)
    assert _meta(root, "schema:accessMode") == ["textual"]
    assert _meta(root, "schema:accessibilityFeature") == [
        "structuralNavigation",
        "tableOfContents",
        "readingOrder",
        "alternativeText",
    ]
    summary = " ".join(_meta(root, "schema:accessibilitySummary"))
    assert "unavailable" in summary.lower()
    assert "no pictures" not in summary.lower()
    assert "image bytes are not embedded" in summary
    assert "No EPUB Accessibility 1.1 conformance is claimed" in summary
    assert not any(
        item.attrib.get("properties") == "remote-resources"
        for item in root.findall(f".//{{{OPF}}}item")
    )


def test_every_real_fixture_edition_is_complete_in_plan_order() -> None:
    facts_by_id = fixture_facts()
    editions = fixture_editions()
    assert len(editions) >= 8
    for plan in editions:
        markup = linear_edition_html(plan, facts_by_id)
        document = parse(markup)
        order = linear_item_order(plan)
        assert document.entries == list(order), plan.edition_id
        assert len(order) == len(set(order)), plan.edition_id
        text = "".join(document.text)
        edition_title = plan.label.strip() or plan.date.isoformat()
        assert document.headings[0] == (1, edition_title)
        feature_titles = {facts_by_id[feature.item_id].title for feature in plan.features}
        assert feature_titles <= {title for level, title in document.headings if level == 2}
        for item_id in order:
            assert facts_by_id[item_id].title in text
            assert item_id in document.entries
        for image in document.images:
            assert (image.get("alt") or "").strip()
        assert "script" not in document.tags
        hrefs = {str(link.get("href")) for link in document.links if link.get("href")}
        for href in hrefs:
            if href.startswith("#"):
                assert href[1:] in document.ids
        if plan.features:
            for feature in plan.features:
                item = facts_by_id[feature.item_id]
                assert item.creator.name in text
                if item.deck:
                    assert item.deck in text


def test_epub_package_is_structured_well_formed_and_deterministic() -> None:
    facts_by_id = fixture_facts()
    plan = next(one for one in fixture_editions() if one.edition_id == "material-weekend")
    first = linear_edition_epub(plan, facts_by_id)
    second = linear_edition_epub(plan, facts_by_id)
    assert first == second
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        infos = archive.infolist()
        names = archive.namelist()
        assert names[0] == "mimetype"
        assert infos[0].compress_type == zipfile.ZIP_STORED
        assert archive.read("mimetype") == b"application/epub+zip"
        assert set(names) == {
            "mimetype",
            "META-INF/container.xml",
            "OEBPS/content.opf",
            "OEBPS/edition.xhtml",
            "OEBPS/nav.xhtml",
        }
        assert archive.testzip() is None
        container = ElementTree.fromstring(archive.read("META-INF/container.xml"))  # noqa: S314
        rootfile = container.find(f".//{CONTAINER}")
        assert rootfile is not None
        assert rootfile.attrib["full-path"] == "OEBPS/content.opf"
        content = archive.read("OEBPS/edition.xhtml")
        nav = archive.read("OEBPS/nav.xhtml")
        ElementTree.fromstring(content)  # noqa: S314
        nav_root = ElementTree.fromstring(nav)  # noqa: S314
        root = ElementTree.fromstring(archive.read("OEBPS/content.opf"))  # noqa: S314
        assert root.attrib["version"] == "3.0"
        assert root.find(f".//{{{DC_ELEMENTS}}}language") is not None
        assert root.find(f".//{{{DC_ELEMENTS}}}title") is not None
        assert root.find(f".//{{{DC_ELEMENTS}}}identifier") is not None
        assert root.find(f".//{{{DC_ELEMENTS}}}date") is not None
        assert _meta(root, "dcterms:modified")
        assert _meta(root, "schema:accessibilitySummary")
        assert _meta(root, "schema:accessibilityHazard")
        assert not _meta(root, "dcterms:conformsTo")
        manifest = {item.attrib["id"]: item for item in root.findall(f".//{{{OPF}}}item")}
        assert manifest["nav"].attrib.get("properties") == "nav"
        assert manifest["edition"].attrib["media-type"] == "application/xhtml+xml"
        spine = root.find(f".//{{{OPF}}}spine")
        assert spine is not None
        assert [ref.attrib["idref"] for ref in spine] == ["edition", "nav"]
        assert [ref.attrib.get("linear") for ref in spine] == [None, "no"]
        nav_ids = {element.attrib["id"] for element in nav_root.iter() if "id" in element.attrib}
        content_root = ElementTree.fromstring(content)  # noqa: S314
        content_ids = {
            element.attrib["id"] for element in content_root.iter() if "id" in element.attrib
        }
        for anchor in nav_root.iter(f"{{{XC}}}a"):
            href = anchor.attrib.get("href", "")
            target, _, fragment = href.partition("#")
            if target == "edition.xhtml":
                assert fragment in content_ids
            elif target == "nav.xhtml":
                assert fragment in nav_ids
            else:
                assert target == ""
        toc = nav_root.find(f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='toc']")
        assert toc is not None
        assert len(list(toc.iter(f"{{{XC}}}a"))) == len(linear_item_order(plan))
        landmarks = nav_root.find(f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='landmarks']")
        assert landmarks is not None
        landmark_types = {a.attrib.get(f"{{{EPUB_NS}}}type") for a in landmarks.iter(f"{{{XC}}}a")}
        assert {"toc", "bodymatter"} <= landmark_types


def test_epub_colophon_and_provenance_report_frozen_edition_metadata() -> None:
    a = facts("a", title="Alpha story", minutes=4)
    extra = facts("extra", title="Hidden extra story", minutes=4)
    plan = plan_for([entry_of("a")], label="Morning tea")
    epub = linear_edition_epub(plan, by_id(a, extra), provenance=PROVENANCE)
    content = _epub_member(epub, "OEBPS/edition.xhtml").decode("utf-8")
    document = parse(content)
    assert "colophon" in document.ids
    text = "".join(document.text)
    assert "Colophon" in text
    assert PROVENANCE.manifest_digest in text
    assert "No. 12" in text
    assert "2026-11-15" in text
    assert "2026-11-15T07:30:00Z" in text
    assert "curated/14" in text
    assert "smart_clean" in text
    assert "2" in text
    assert "not a facsimile" in text.lower()
    assert "No EPUB Accessibility 1.1 conformance is claimed" in text
    assert "Hidden extra story" not in text
    root = _opf(epub)
    assert _meta(root, "dcterms:modified") == [PROVENANCE.composed_at]
    assert [one.text for one in root.findall(f".//{{{DC_ELEMENTS}}}creator")] == ["Ana Ruiz"]
    nav = ElementTree.fromstring(_epub_member(epub, "OEBPS/nav.xhtml"))  # noqa: S314
    landmarks = nav.find(f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='landmarks']")
    assert landmarks is not None
    landmark_hrefs = {a.attrib.get("href") for a in landmarks.iter(f"{{{XC}}}a")}
    assert "edition.xhtml#colophon" in landmark_hrefs


def test_epub_metadata_states_creator_and_accessibility_from_facts() -> None:
    first = facts("first", title="First story", minutes=4, creator="Ana Ruiz")
    second = facts("second", title="Second story", minutes=4, creator="Bo Li")
    third = facts("third", title="Third story", minutes=4, creator="Ana Ruiz")
    hidden = facts("hidden", title="Hidden story", minutes=4, creator="Hidden Person")
    plan = plan_for(
        [entry_of("first"), entry_of("second")],
        order=["second", "first"],
        rundown=[{"group_id": "read", "item_ids": ["third"], "features": ["first", "second"]}],
    )
    epub = linear_edition_epub(plan, by_id(first, second, third, hidden))
    root = _opf(epub)
    creators = [one.text for one in root.findall(f".//{{{DC_ELEMENTS}}}creator")]
    assert creators == ["Bo Li", "Ana Ruiz"]
    assert _meta(root, "schema:accessMode") == ["textual"]
    assert _meta(root, "schema:accessModeSufficient") == ["textual"]
    assert _meta(root, "schema:accessibilityFeature") == [
        "structuralNavigation",
        "tableOfContents",
        "readingOrder",
    ]
    assert _meta(root, "schema:accessibilityHazard") == ["none"]
    summary = " ".join(_meta(root, "schema:accessibilitySummary"))
    assert "no pictures" in summary.lower()
    assert "not retained" in summary.lower()
    assert "No EPUB Accessibility 1.1 conformance is claimed" in summary

    pictured = facts("pictured", title="Pictured story", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="https://example.test/p.jpg",
                label="A pier",
            )
        }
    )
    pictured_plan = plan_for([entry_of("pictured")])
    pictured_root = _opf(linear_edition_epub(pictured_plan, by_id(pictured)))
    assert _meta(pictured_root, "schema:accessMode") == ["textual"]
    assert "alternativeText" in _meta(pictured_root, "schema:accessibilityFeature")
    assert _meta(pictured_root, "schema:accessibilityHazard") == ["none"]
    summary = " ".join(_meta(pictured_root, "schema:accessibilitySummary"))
    assert "outbound links only" in summary
    assert "image bytes are not embedded" in summary
    assert "no pictures" not in summary.lower()
    item = next(
        one for one in pictured_root.findall(f".//{{{OPF}}}item") if one.attrib["id"] == "edition"
    )
    assert item.attrib.get("properties") is None


def test_uppercase_remote_scheme_normalizes_and_links_picture_in_epub() -> None:
    pictured = facts("upper", title="Upper scheme", minutes=4).model_copy(
        update={
            "picture": drawn_picture(
                kind="photograph",
                url="HTTPS://example.test/Upper.JPG?x=1&y=2",
                label="Upper",
            )
        }
    )
    plan = plan_for([entry_of("upper")])
    markup = linear_edition_html(plan, by_id(pictured))
    assert parse(markup).images[0]["src"] == "https://example.test/Upper.JPG?x=1&y=2"
    epub = linear_edition_epub(plan, by_id(pictured))
    content = _epub_member(epub, "OEBPS/edition.xhtml").decode("utf-8")
    links = [link["href"] for link in parse(content).links]
    assert "https://example.test/Upper.JPG?x=1&y=2" in links
    assert 'src="HTTPS://' not in content and 'src="https://' not in content
    root = _opf(epub)
    item = next(one for one in root.findall(f".//{{{OPF}}}item") if one.attrib["id"] == "edition")
    assert item.attrib.get("properties") is None


def test_xml_illegal_control_characters_are_removed_from_html_and_epub() -> None:
    controls = "".join(chr(code) for code in range(32) if chr(code) not in "\t\n\r")
    item = facts("controls", title=f"Control{controls} story", minutes=4)
    item = item.model_copy(
        update={
            "creator": item.creator.model_copy(update={"name": f"Ana{controls} Ruiz"}),
            "outlet": f"Notes{controls}",
            "deck": f"Deck\tkept\nnewline{controls}",
            "body": (BodyBlock(kind="paragraph", text=f"Body{controls} text\r\nkept"),),
            "picture": drawn_picture(
                kind="photograph",
                url="https://example.test/control.jpg",
                label=f"Label{controls}",
                caption=f"Caption{controls}",
                credit=f"Credit{controls}",
            ),
        }
    )
    plan = plan_for([entry_of("controls")])
    markup = linear_edition_html(plan, by_id(item))
    ElementTree.fromstring(markup)  # noqa: S314
    for code in range(32):
        if chr(code) not in "\t\n\r":
            assert chr(code) not in markup
    document = parse(markup)
    text = "".join(document.text)
    assert "Deck\tkept" in text
    assert "Control story" in text
    epub = linear_edition_epub(plan, by_id(item))
    with zipfile.ZipFile(io.BytesIO(epub)) as archive:
        for name in (
            "META-INF/container.xml",
            "OEBPS/content.opf",
            "OEBPS/edition.xhtml",
            "OEBPS/nav.xhtml",
        ):
            data = archive.read(name)
            root = ElementTree.fromstring(data)  # noqa: S314
            rendered = "".join(root.itertext())
            for code in range(32):
                if chr(code) not in "\t\n\r":
                    assert chr(code) not in rendered
                    assert chr(code) not in data.decode("utf-8")
            if name == "OEBPS/edition.xhtml":
                assert "Deck\tkept" in rendered
