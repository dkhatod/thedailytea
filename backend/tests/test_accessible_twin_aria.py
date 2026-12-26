"""ARIA roles and unique landmark names for the accessible twin EPUB/HTML."""

from __future__ import annotations

from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.services.accessible_twin import linear_edition_html
from app.services.accessible_twin_epub import linear_edition_epub
from tests.test_accessible_twin import EPUB_NS, XC

PLAN = next(one for one in fixture_editions() if one.edition_id == "material-weekend")


def _member(epub: bytes, name: str) -> bytes:
    with ZipFile(BytesIO(epub)) as archive:
        return archive.read(name)


def _attrs(root: ElementTree.Element, xpath: str) -> dict[str, str]:
    found = root.find(xpath)
    assert found is not None
    return found.attrib


def test_epub_toc_and_colophon_roles_and_unique_nav_titles() -> None:
    epub = linear_edition_epub(PLAN, fixture_facts())
    content = ElementTree.fromstring(_member(epub, "OEBPS/edition.xhtml"))  # noqa: S314
    colophon = _attrs(content, f".//{{{XC}}}section[@id='colophon']")
    assert colophon.get("role") == "doc-colophon"
    assert colophon.get("aria-labelledby") == "colophon-title"
    nav = ElementTree.fromstring(_member(epub, "OEBPS/nav.xhtml"))  # noqa: S314
    toc = _attrs(nav, f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='toc']")
    landmarks = _attrs(nav, f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='landmarks']")
    assert toc.get("role") == "doc-toc" and toc.get("title") == "Contents"
    assert landmarks.get("title") == "Landmarks" and landmarks.get("role") is None
    for element in (toc, landmarks):
        assert "aria-label" not in element and "aria-labelledby" not in element


def test_standalone_html_toc_nav_and_colophon_carry_roles_and_names() -> None:
    document = ElementTree.fromstring(linear_edition_html(PLAN, fixture_facts()))  # noqa: S314
    toc = _attrs(document, f".//{{{XC}}}nav[@id='toc']")
    assert toc.get("role") == "doc-toc" and toc.get("title") == "Contents"
    assert "aria-label" not in toc and "aria-labelledby" not in toc
    colophon = _attrs(document, f".//{{{XC}}}section[@id='colophon']")
    assert colophon.get("role") == "doc-colophon"
