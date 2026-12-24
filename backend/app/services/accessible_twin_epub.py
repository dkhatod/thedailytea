"""EPUB 3 packaging for the linear accessible twin.

The package wraps the XHTML document from `app.services.accessible_twin` in a deterministic
EPUB 3 container: stored mimetype, container.xml, package metadata, navigation and spine.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.services.accessible_twin import (
    TwinProvenance,
    _anchors,
    _content_document,
    _edition_title,
    _entry_titles,
    _esc,
    _language,
    _nav_document,
    _ordered_facts,
)

_OPF_NS = "http://www.idpf.org/2007/opf"
_DC_NS = "http://purl.org/dc/elements/1.1/"
_CONTAINER_NS = "urn:oasis:names:tc:opendocument:xmlns:container"
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


def _container_xml() -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<container version="1.0" xmlns="{_CONTAINER_NS}">\n'
        " <rootfiles>\n"
        '  <rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/>\n'
        " </rootfiles>\n"
        "</container>\n"
    )


def _creators(selected: Mapping[str, ItemFacts], ordered: Sequence[str]) -> tuple[str, ...]:
    names: list[str] = []
    for item_id in ordered:
        name = selected[item_id].creator.name
        if name.strip() and name not in names:
            names.append(name)
    return tuple(names)


def _accessibility_summary(*, has_images: bool, has_unavailable: bool) -> str:
    if has_images and has_unavailable:
        pictures = (
            "Pictures are URL references only and image bytes are not embedded; some pictures "
            "are unavailable and described in text with their picture facts. "
        )
    elif has_images:
        pictures = "Pictures are URL references only and image bytes are not embedded. "
    elif has_unavailable:
        pictures = (
            "No pictures are rendered; unavailable pictures are described in text with their "
            "picture facts. "
        )
    else:
        pictures = "This edition has no pictures. "
    return (
        "Reflowable linear XHTML in the edition reading order with headings, a table of "
        "contents and lists. Text alternatives for rendered pictures come from picture facts "
        "(label, caption or story title); source alt text is not retained. "
        + pictures
        + "No EPUB Accessibility 1.1 conformance is claimed or externally validated."
    )


def _accessibility_meta(*, has_images: bool, has_unavailable: bool) -> list[str]:
    modes = ["textual", *(["visual"] if has_images else [])]
    features = ["structuralNavigation", "tableOfContents", "readingOrder"]
    if has_images:
        features.append("alternativeText")
    hazard = "unknown" if has_images else "none"
    lines = [f'<meta property="schema:accessMode">{_esc(mode)}</meta>' for mode in modes]
    lines.append('<meta property="schema:accessModeSufficient">textual</meta>')
    lines.extend(
        f'<meta property="schema:accessibilityFeature">{_esc(feature)}</meta>'
        for feature in features
    )
    lines.append(f'<meta property="schema:accessibilityHazard">{hazard}</meta>')
    summary = _accessibility_summary(has_images=has_images, has_unavailable=has_unavailable)
    lines.append(f'<meta property="schema:accessibilitySummary">{_esc(summary)}</meta>')
    return lines


def _opf_document(
    plan: EditorialPlan,
    language: str,
    creators: Sequence[str],
    *,
    remote_resources: bool,
    has_images: bool,
    has_unavailable: bool,
    provenance: TwinProvenance | None,
) -> str:
    edition_title = _edition_title(plan)
    identifier = f"urn:the-daily-tea:edition:{plan.edition_id}:{plan.date.isoformat()}"
    modified = (
        provenance.composed_at if provenance is not None else f"{plan.date.isoformat()}T00:00:00Z"
    )
    edition_properties = ' properties="remote-resources"' if remote_resources else ""
    creator_lines = "".join(f"  <dc:creator>{_esc(name)}</dc:creator>\n" for name in creators)
    accessibility_lines = "".join(
        f"  {line}\n"
        for line in _accessibility_meta(has_images=has_images, has_unavailable=has_unavailable)
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<package xmlns="{_OPF_NS}" version="3.0" unique-identifier="pub-id" '
        f'xml:lang="{_esc(language)}">\n'
        f' <metadata xmlns:dc="{_DC_NS}">\n'
        f'  <dc:identifier id="pub-id">{_esc(identifier)}</dc:identifier>\n'
        f"  <dc:title>{_esc(edition_title)}</dc:title>\n"
        f"{creator_lines}"
        f"  <dc:language>{_esc(language)}</dc:language>\n"
        f"  <dc:date>{_esc(plan.date.isoformat())}</dc:date>\n"
        f'  <meta property="dcterms:modified">{_esc(modified)}</meta>\n'
        f"{accessibility_lines}"
        " </metadata>\n"
        " <manifest>\n"
        '  <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" '
        'properties="nav"/>\n'
        f'  <item id="edition" href="edition.xhtml" '
        f'media-type="application/xhtml+xml"{edition_properties}/>\n'
        " </manifest>\n"
        " <spine>\n"
        '  <itemref idref="edition"/>\n'
        " </spine>\n"
        "</package>\n"
    )


def _epub_files(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    provenance: TwinProvenance | None,
) -> dict[str, bytes]:
    ordered, selected = _ordered_facts(plan, facts)
    anchors = _anchors(ordered)
    titles = _entry_titles(plan, selected, ordered)
    language = _language(selected, ordered)
    content = _content_document(
        plan,
        selected,
        ordered,
        anchors,
        titles,
        language,
        provenance,
        include_toc=False,
    )
    nav = _nav_document(plan, ordered, anchors, titles, language)
    has_images = bool(re.search(r"<img\b", content))
    has_unavailable = 'data-picture-state="unavailable"' in content
    opf = _opf_document(
        plan,
        language,
        _creators(selected, ordered),
        remote_resources=bool(re.search(r'src="https?://', content, re.IGNORECASE)),
        has_images=has_images,
        has_unavailable=has_unavailable,
        provenance=provenance,
    )
    return {
        "META-INF/container.xml": _container_xml().encode("utf-8"),
        "OEBPS/content.opf": opf.encode("utf-8"),
        "OEBPS/edition.xhtml": content.encode("utf-8"),
        "OEBPS/nav.xhtml": nav.encode("utf-8"),
    }


def _zip_entry(name: str, data: bytes) -> tuple[zipfile.ZipInfo, bytes]:
    return zipfile.ZipInfo(name, date_time=_ZIP_TIME), data


def linear_edition_epub(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    *,
    provenance: TwinProvenance | None = None,
) -> bytes:
    """One edition as a minimal deterministic EPUB 3 container, without stored state."""
    files = _epub_files(plan, facts, provenance)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        mimetype = zipfile.ZipInfo("mimetype", date_time=_ZIP_TIME)
        archive.writestr(mimetype, b"application/epub+zip")
        for name in sorted(files):
            info, data = _zip_entry(name, files[name])
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()
