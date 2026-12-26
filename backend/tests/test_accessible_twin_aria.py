"""ARIA roles and unique landmark names for the accessible twin EPUB/HTML."""

from __future__ import annotations

from xml.etree import ElementTree

from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.services.accessible_twin import linear_edition_html
from app.services.accessible_twin_epub import linear_edition_epub
from tests.test_accessible_twin import EPUB_NS, XC, _epub_member

PLAN = next(one for one in fixture_editions() if one.edition_id == "material-weekend")


def test_epub_colophon_and_navs_have_matching_roles_and_unique_names() -> None:
    epub = linear_edition_epub(PLAN, fixture_facts())
    content = ElementTree.fromstring(_epub_member(epub, "OEBPS/edition.xhtml"))  # noqa: S314
    colophon = content.find(f".//{{{XC}}}section[@id='colophon']")
    assert colophon is not None
    assert colophon.attrib.get("role") == "doc-colophon"
    nav = ElementTree.fromstring(_epub_member(epub, "OEBPS/nav.xhtml"))  # noqa: S314
    toc = nav.find(f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='toc']")
    landmarks = nav.find(f".//{{{XC}}}nav[@{{{EPUB_NS}}}type='landmarks']")
    assert toc is not None and landmarks is not None
    assert toc.attrib.get("role") == "doc-toc"
    assert toc.attrib.get("title") == "Contents"
    assert landmarks.attrib.get("title") == "Landmarks"
    for element in (toc, landmarks):
        assert "aria-label" not in element.attrib
        assert "aria-labelledby" not in element.attrib


def test_standalone_html_toc_nav_and_colophon_carry_roles_and_names() -> None:
    html = linear_edition_html(PLAN, fixture_facts())
    document = ElementTree.fromstring(html)  # noqa: S314
    toc = document.find(f".//{{{XC}}}nav[@id='toc']")
    assert toc is not None
    assert toc.attrib.get("role") == "doc-toc"
    assert toc.attrib.get("title") == "Contents"
    colophon = document.find(f".//{{{XC}}}section[@id='colophon']")
    assert colophon is not None
    assert colophon.attrib.get("role") == "doc-colophon"
