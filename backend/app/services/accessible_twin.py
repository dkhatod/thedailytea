"""Linear accessible XHTML built from Facts and an EditorialPlan.

The twin is read-only and derived: it takes one edition's editorial plan and the facts of the
items the plan accounts for, follows the plan's reading order, and prints one reflowable XHTML
document. It never reads a PagePlan, geometry or a style and stores nothing.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from app.curated.contracts.blocks import BodyBlock, Picture
from app.curated.contracts.editorial import EditorialPlan, Feature, Pairing
from app.curated.contracts.facts import ItemFacts, printed_source_name

_EPUB_TYPE = "http://www.idpf.org/2007/ops"
_XHTML_NS = "http://www.w3.org/1999/xhtml"
_UNAVAILABLE = "Picture unavailable in this edition."


class TwinExportError(ValueError):
    """The plan or facts cannot be exported honestly as one linear twin."""

    def __init__(self, code: str, item_id: str | None = None) -> None:
        self.code = code
        self.item_id = item_id
        super().__init__(f"{code}: {item_id}" if item_id else code)


@dataclass(frozen=True)
class TwinProvenance:
    """Stable edition metadata printed in the colophon and the package document."""

    edition_number: int
    local_date: str
    composed_at: str
    manifest_digest: str
    composition_version: str
    plan_schema_version: int
    retention_mode: str
    frozen_layout_sha256: str
    frozen_sources_sha256: str
    omitted_count: int = 0


def _required_order(plan: EditorialPlan) -> tuple[str, ...]:
    features = {feature.item_id: feature for feature in plan.features}
    ordered: list[str] = []
    seen_features: set[str] = set()
    for feature_id in plan.order:
        feature = features.get(feature_id)
        if feature is None:
            raise TwinExportError("plan.order_mismatch", feature_id)
        seen_features.add(feature_id)
        ordered.append(feature.item_id)
        ordered.extend(line.item_id for line in feature.also)
        for pairing in plan.pairings:
            if pairing.feature_id == feature_id:
                ordered.extend(pairing.item_ids)
    for feature in plan.features:
        if feature.item_id not in seen_features:
            raise TwinExportError("plan.order_mismatch", feature.item_id)
    for group in plan.rundown:
        ordered.extend(group.item_ids)
    ordered.extend(plan.coming_up)
    return tuple(ordered)


def linear_item_order(plan: EditorialPlan) -> tuple[str, ...]:
    """Every item id the plan accounts for, in the order the twin prints them."""
    ordered = list(_required_order(plan))
    for entry in plan.rundown_more:
        ordered.extend(entry.item_ids)
    return tuple(ordered)


def _ordered_facts(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> tuple[tuple[str, ...], dict[str, ItemFacts]]:
    full = linear_item_order(plan)
    required_count = len(_required_order(plan))
    ordered: list[str] = []
    selected: dict[str, ItemFacts] = {}
    for position, item_id in enumerate(full):
        item = facts.get(item_id)
        if item is None:
            if position < required_count:
                raise TwinExportError("missing_facts", item_id)
            continue
        if item.item_id != item_id:
            raise TwinExportError("facts_id_mismatch", item_id)
        ordered.append(item_id)
        selected[item_id] = item
    return tuple(ordered), selected


def _xml_safe(value: object) -> str:
    return "".join(
        ch
        for ch in str(value)
        if ch in "\t\n\r"
        or "\x20" <= ch <= "\ud7ff"
        or "\ue000" <= ch <= "\ufffd"
        or "\U00010000" <= ch <= "\U0010ffff"
    )


def _esc(value: object) -> str:
    return html.escape(_xml_safe(value), quote=True)


def _safe_url(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return None
    if (
        parts.scheme.lower() in ("http", "https")
        and parts.netloc
        and parts.username is None
        and parts.password is None
    ):
        return urlunsplit(
            (parts.scheme.lower(), parts.netloc, parts.path, parts.query, parts.fragment)
        )
    return None


def _title_link(title: str, url: str | None) -> str:
    href = _safe_url(url)
    if href is None:
        return _esc(title)
    return f'<a href="{_esc(href)}">{_esc(title)}</a>'


def _language(selected: Mapping[str, ItemFacts], ordered: Sequence[str]) -> str:
    for item_id in ordered:
        language = selected[item_id].language
        if language:
            return language
    return "und"


def _anchors(ordered: Sequence[str]) -> dict[str, str]:
    return {item_id: f"entry-{index}" for index, item_id in enumerate(ordered, start=1)}


def _entry_titles(
    plan: EditorialPlan, selected: Mapping[str, ItemFacts], ordered: Sequence[str]
) -> dict[str, str]:
    titles = {item_id: selected[item_id].title for item_id in ordered}
    for feature in plan.features:
        for line in feature.also:
            titles[line.item_id] = line.headline
    return titles


def _edition_title(plan: EditorialPlan) -> str:
    label = plan.label.strip()
    return label or plan.date.isoformat()


def _byline(item: ItemFacts) -> str:
    parts = [item.creator.name]
    for value in (item.outlet, printed_source_name(item)):
        if value and value not in parts:
            parts.append(value)
    return " · ".join(parts)


def _compact_meta(item: ItemFacts) -> str:
    parts = [item.creator.name]
    source = printed_source_name(item) or item.outlet
    if source and source not in parts:
        parts.append(source)
    if item.length is not None:
        parts.append(f"{item.length.value} {item.length.unit}")
    return " · ".join(parts)


def _picture_alt(picture: Picture, fallback: str, caption: str | None = None) -> str:
    for value in (picture.label, caption, picture.caption, fallback):
        if value and value.strip():
            return value.strip()
    return fallback


def _picture_missing(picture: Picture) -> bool:
    affordance = picture.facts.affordance
    return affordance.refusal == "missing_file" or affordance.unmeasured_reason == "absent"


def _figure(
    picture: Picture,
    fallback_alt: str,
    *,
    caption: str | None = None,
    embed_images: bool = True,
) -> str:
    alt = _picture_alt(picture, fallback_alt, caption)
    href = _safe_url(picture.url)
    link = ""
    if href is not None and not _picture_missing(picture):
        if embed_images:
            media = f'<img src="{_esc(href)}" alt="{_esc(alt)}"/>'
            state = "remote"
        else:
            media = f'<span role="img" aria-label="{_esc(alt)}">{_esc(alt)}</span>'
            state = "linked"
            link = f'<a class="picture-link" href="{_esc(href)}">Picture link</a>'
    else:
        media = f'<span role="img" aria-label="{_esc(alt)}">{_esc(alt)}</span>'
        state = "unavailable"
    shown = caption or picture.caption
    caption_parts: list[str] = []
    if shown and shown.strip():
        caption_parts.append(_esc(shown))
    if picture.credit and picture.credit.strip():
        caption_parts.append(f'<span class="credit">{_esc(picture.credit)}</span>')
    if link:
        caption_parts.append(link)
    if state == "unavailable":
        caption_parts.append(f'<span class="picture-note">{_UNAVAILABLE}</span>')
    figcaption = f"<figcaption>{' '.join(caption_parts)}</figcaption>" if caption_parts else ""
    return f'<figure class="picture" data-picture-state="{state}">{media}{figcaption}</figure>'


def _table(block: BodyBlock) -> str:
    caption = f"<caption>{_esc(block.caption)}</caption>" if block.caption else ""
    columns = len(block.header) or max((len(row.cells) for row in block.rows), default=1)
    head = ""
    if block.header:
        cells = "".join(f'<th scope="col">{_esc(cell)}</th>' for cell in block.header)
        head = f"<thead><tr>{cells}</tr></thead>"
    rows: list[str] = []
    for row in block.rows:
        if row.band and len(row.cells) == 1:
            span = f' colspan="{columns}"' if columns > 1 else ""
            cells = f"<td{span}>{_esc(row.cells[0])}</td>"
        else:
            cells = "".join(f"<td>{_esc(cell)}</td>" for cell in row.cells)
        rows.append(f"<tr>{cells}</tr>")
    return f"<table>{caption}{head}<tbody>{''.join(rows)}</tbody></table>"


def _body_blocks(
    blocks: Sequence[BodyBlock], item: ItemFacts, *, embed_images: bool = True
) -> list[str]:
    lines: list[str] = []
    for block in blocks:
        if block.kind == "paragraph":
            lines.append(f"<p>{_esc(block.text)}</p>")
        elif block.kind == "heading":
            level = min(6, max(3, block.level or 3))
            lines.append(f"<h{level}>{_esc(block.text)}</h{level}>")
        elif block.kind == "quote":
            byline = f"<footer>{_esc(block.by)}</footer>" if block.by else ""
            lines.append(f"<blockquote><p>{_esc(block.text)}</p>{byline}</blockquote>")
        elif block.kind == "list":
            items = "".join(f"<li>{_esc(one)}</li>" for one in block.items)
            lines.append(f"<ul>{items}</ul>")
        elif block.kind == "image":
            if block.picture is None:
                raise TwinExportError("body.missing_picture", item.item_id)
            lines.append(
                _figure(block.picture, item.title, caption=block.caption, embed_images=embed_images)
            )
        elif block.kind == "code":
            lines.append(f"<pre><code>{_esc(block.text)}</code></pre>")
        elif block.kind == "divider":
            lines.append("<hr/>")
        elif block.kind == "table":
            lines.append(_table(block))
        else:
            raise TwinExportError("body.unsupported_block", item.item_id)
    return lines


def _compact_item(
    item: ItemFacts,
    anchor: str,
    *,
    title: str | None = None,
    meta: str | None = None,
) -> str:
    shown_title = title if title is not None else item.title
    shown_meta = meta if meta is not None else _compact_meta(item)
    meta_html = f'<p class="line-meta">{_esc(shown_meta)}</p>' if shown_meta else ""
    return (
        f'<li id="{anchor}" data-item-id="{_esc(item.item_id)}">'
        f'<p class="line-title">{_title_link(shown_title, item.url)}</p>'
        f"{meta_html}</li>"
    )


def _row_article(item: ItemFacts, anchor: str, level: int, *, embed_images: bool = True) -> str:
    title_id = f"title-{anchor}"
    lines = [
        f'<article id="{anchor}" data-item-id="{_esc(item.item_id)}" aria-labelledby="{title_id}">',
        "<header>",
        f'<h{level} id="{title_id}">{_title_link(item.title, item.url)}</h{level}>',
        f'<p class="byline">{_esc(_byline(item))}</p>',
    ]
    summary = item.deck or item.brief
    if summary and summary.strip() and summary.strip() != item.title.strip():
        lines.append(f'<p class="summary">{_esc(summary)}</p>')
    lines.append("</header>")
    if item.picture is not None:
        lines.append(_figure(item.picture, item.title, embed_images=embed_images))
    lines.append("</article>")
    return "\n".join(lines)


def _feature_article(
    feature: Feature,
    item: ItemFacts,
    selected: Mapping[str, ItemFacts],
    anchors: Mapping[str, str],
    pairings: Sequence[Pairing],
    *,
    embed_images: bool = True,
) -> str:
    anchor = anchors[feature.item_id]
    title_id = f"title-{anchor}"
    lines = [
        f'<article id="{anchor}" data-item-id="{_esc(item.item_id)}" aria-labelledby="{title_id}">',
        "<header>",
        f'<h2 id="{title_id}">{_title_link(item.title, item.url)}</h2>',
        f'<p class="byline">{_esc(_byline(item))}</p>',
    ]
    if item.deck:
        lines.append(f'<p class="deck">{_esc(item.deck)}</p>')
    lines.append("</header>")
    if item.picture is not None:
        lines.append(_figure(item.picture, item.title, embed_images=embed_images))
    if feature.mode == "full":
        blocks = feature.cut.blocks if feature.cut is not None else item.body
        lines.extend(_body_blocks(blocks, item, embed_images=embed_images))
    elif item.brief and item.brief.strip() and item.brief.strip() != (item.deck or "").strip():
        lines.append(f'<p class="brief">{_esc(item.brief)}</p>')
    if feature.also or feature.also_more:
        lines.append('<aside class="also" aria-label="Also">')
        if feature.also:
            lines.append("<ul>")
            for line in feature.also:
                linked = selected[line.item_id]
                meta_parts = [line.source or linked.creator.name]
                if line.length:
                    meta_parts.append(line.length)
                lines.append(
                    _compact_item(
                        linked,
                        anchors[line.item_id],
                        title=line.headline,
                        meta=" · ".join(meta_parts),
                    )
                )
            lines.append("</ul>")
        if feature.also_more:
            count = feature.also_more
            lines.append(f'<p class="also-more" data-count="{count}">{count} more</p>')
        lines.append("</aside>")
    for pairing in pairings:
        lines.append(f'<ul class="pairing" data-heading-kind="{_esc(pairing.heading_kind)}">')
        for item_id in pairing.item_ids:
            lines.append(_compact_item(selected[item_id], anchors[item_id]))
        lines.append("</ul>")
    lines.append("</article>")
    return "\n".join(lines)


def _toc_entries(
    ordered: Sequence[str], anchors: Mapping[str, str], titles: Mapping[str, str]
) -> list[tuple[str, str]]:
    return [(anchors[item_id], titles[item_id]) for item_id in ordered]


def _toc_nav(
    entries: Sequence[tuple[str, str]], *, href_prefix: str, heading: str = "h2"
) -> list[str]:
    lines = [
        '<nav id="toc" epub:type="toc" role="doc-toc" title="Contents">',
        f"<{heading}>Contents</{heading}>",
        "<ol>",
    ]
    for anchor, title in entries:
        lines.append(f'<li><a href="{href_prefix}{anchor}">{_esc(title)}</a></li>')
    lines.extend(["</ol>", "</nav>"])
    return lines


def _colophon(
    plan: EditorialPlan,
    ordered: Sequence[str],
    provenance: TwinProvenance | None,
) -> list[str]:
    lines = [
        '<section id="colophon" epub:type="colophon" role="doc-colophon" '
        'aria-labelledby="colophon-title">',
        '<h2 id="colophon-title">Colophon</h2>',
        "<p>Linear reflowable edition derived read-only from the editorial plan and frozen "
        "item versions. It is not a facsimile of the printed pages.</p>",
        "<dl>",
    ]
    if provenance is not None:
        lines.extend(
            [
                f"<dt>Edition</dt><dd>No. {provenance.edition_number} · "
                f'<time datetime="{_esc(provenance.local_date)}">'
                f"{_esc(provenance.local_date)}</time></dd>",
                f'<dt>Composed</dt><dd><time datetime="{_esc(provenance.composed_at)}">'
                f"{_esc(provenance.composed_at)}</time></dd>",
                f"<dt>Manifest digest</dt><dd><code>{_esc(provenance.manifest_digest)}</code></dd>",
                f"<dt>Composition</dt><dd>{_esc(provenance.composition_version)} · plan schema "
                f"{provenance.plan_schema_version}</dd>",
                f"<dt>Retention</dt><dd>{_esc(provenance.retention_mode)}</dd>",
                f"<dt>Snapshots</dt><dd><code>{_esc(provenance.frozen_layout_sha256)}</code> "
                f"<code>{_esc(provenance.frozen_sources_sha256)}</code></dd>",
                f"<dt>Omitted items</dt><dd>{provenance.omitted_count}</dd>",
            ]
        )
    else:
        lines.append(
            f"<dt>Edition</dt><dd>{_esc(plan.edition_id)} · "
            f'<time datetime="{_esc(plan.date.isoformat())}">'
            f"{_esc(plan.date.isoformat())}</time></dd>"
        )
    lines.extend(
        [
            f"<dt>Reading order</dt><dd>{len(ordered)} items</dd>",
            "</dl>",
            "<p>Pictures are references to their published addresses only; image bytes are "
            "never embedded. Text alternatives come from picture facts (label, caption or "
            "story title); publisher alt text is not retained. No EPUB Accessibility 1.1 "
            "conformance is claimed or externally validated.</p>",
            "</section>",
        ]
    )
    return lines


def _content_document(
    plan: EditorialPlan,
    selected: Mapping[str, ItemFacts],
    ordered: Sequence[str],
    anchors: Mapping[str, str],
    titles: Mapping[str, str],
    language: str,
    provenance: TwinProvenance | None,
    *,
    include_toc: bool,
    embed_images: bool = True,
) -> str:
    edition_title = _edition_title(plan)
    lines = [
        "<!DOCTYPE html>",
        f'<html xmlns="{_XHTML_NS}" xmlns:epub="{_EPUB_TYPE}" '
        f'xml:lang="{_esc(language)}" lang="{_esc(language)}">',
        "<head>",
        '<meta charset="utf-8"/>',
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
        f"<title>{_esc(edition_title)}</title>",
        "</head>",
        "<body>",
        "<header>",
        f'<h1 id="edition-title">{_esc(edition_title)}</h1>',
    ]
    if provenance is not None:
        lines.append(
            f'<p class="edition-meta">No. {provenance.edition_number} · '
            f'<time datetime="{_esc(provenance.local_date)}">'
            f"{_esc(provenance.local_date)}</time></p>"
        )
    elif plan.label.strip():
        lines.append(
            f'<p class="edition-date"><time datetime="{_esc(plan.date.isoformat())}">'
            f"{_esc(plan.date.isoformat())}</time></p>"
        )
    lines.append("</header>")
    if include_toc:
        lines.extend(_toc_nav(_toc_entries(ordered, anchors, titles), href_prefix="#"))
    lines.append('<main id="edition" epub:type="bodymatter">')
    features = {feature.item_id: feature for feature in plan.features}
    pairings: dict[str, list[Pairing]] = {}
    for pairing in plan.pairings:
        pairings.setdefault(pairing.feature_id, []).append(pairing)
    for feature_id in plan.order:
        feature = features[feature_id]
        lines.append(
            _feature_article(
                feature,
                selected[feature.item_id],
                selected,
                anchors,
                pairings.get(feature_id, ()),
                embed_images=embed_images,
            )
        )
    for index, group in enumerate(plan.rundown):
        if not group.item_ids:
            continue
        lines.append(f'<section id="section-{index}" data-group-id="{_esc(group.group_id)}">')
        lines.append(f"<h2>{_esc(group.group_id)}</h2>")
        for item_id in group.item_ids:
            lines.append(
                _row_article(selected[item_id], anchors[item_id], 3, embed_images=embed_images)
            )
        lines.append("</section>")
    if plan.coming_up:
        lines.append('<section id="section-coming-up">')
        lines.append("<h2>Coming up</h2>")
        for item_id in plan.coming_up:
            lines.append(
                _row_article(selected[item_id], anchors[item_id], 3, embed_images=embed_images)
            )
        lines.append("</section>")
    if plan.rundown_more:
        lines.append('<section id="section-more">')
        lines.append("<h2>More</h2>")
        for entry in plan.rundown_more:
            lines.append(f'<section data-source-id="{_esc(entry.source_id)}">')
            lines.append(f"<h3>{_esc(entry.source_name)}</h3>")
            lines.append(
                f'<p class="more-count" data-count="{entry.count}" '
                f'data-capped="{entry.capped_count}">{entry.count} more</p>'
            )
            listed = [item_id for item_id in entry.item_ids if item_id in selected]
            if listed:
                lines.append("<ul>")
                for item_id in listed:
                    lines.append(_compact_item(selected[item_id], anchors[item_id]))
                lines.append("</ul>")
            lines.append("</section>")
        lines.append("</section>")
    lines.extend(_colophon(plan, ordered, provenance))
    lines.extend(["</main>", "</body>", "</html>"])
    return "\n".join(lines) + "\n"


def _nav_document(
    plan: EditorialPlan,
    ordered: Sequence[str],
    anchors: Mapping[str, str],
    titles: Mapping[str, str],
    language: str,
) -> str:
    edition_title = _edition_title(plan)
    lines = [
        "<!DOCTYPE html>",
        f'<html xmlns="{_XHTML_NS}" xmlns:epub="{_EPUB_TYPE}" '
        f'xml:lang="{_esc(language)}" lang="{_esc(language)}">',
        "<head>",
        '<meta charset="utf-8"/>',
        f"<title>{_esc(edition_title)} — Contents</title>",
        "</head>",
        "<body>",
    ]
    lines.extend(
        _toc_nav(
            _toc_entries(ordered, anchors, titles),
            href_prefix="edition.xhtml#",
            heading="h1",
        )
    )
    lines.extend(
        [
            '<nav id="landmarks" epub:type="landmarks" title="Landmarks">',
            "<h2>Landmarks</h2>",
            "<ol>",
            '<li><a epub:type="toc" href="nav.xhtml#toc">Contents</a></li>',
            '<li><a epub:type="bodymatter" href="edition.xhtml#edition">Begin reading</a></li>',
            '<li><a epub:type="colophon" href="edition.xhtml#colophon">Colophon</a></li>',
            "</ol>",
            "</nav>",
            "</body>",
            "</html>",
        ]
    )
    return "\n".join(lines) + "\n"


def linear_edition_html(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    *,
    provenance: TwinProvenance | None = None,
) -> str:
    """One edition as a standalone linear XHTML document, in the plan's reading order."""
    ordered, selected = _ordered_facts(plan, facts)
    anchors = _anchors(ordered)
    titles = _entry_titles(plan, selected, ordered)
    return _content_document(
        plan,
        selected,
        ordered,
        anchors,
        titles,
        _language(selected, ordered),
        provenance,
        include_toc=True,
    )
