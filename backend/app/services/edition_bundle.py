"""One frozen edition as a portable, offline-readable zip bundle.

The bundle is derived on demand from the stored manifest, plans, wire slices and
pinned shipped bytes; nothing new is stored. Verification and reopen use the same
manifest-bound bytes the reader serves, and index.html is a script-free reading
copy with embedded fonts and the full manifest.
"""

from __future__ import annotations

import base64
import html
import io
import json
import re
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.artifact_contract import (
    ArtifactUnavailable,
    ShippedAssets,
    sha256_digest,
    shipped_assets,
)
from app.services.artifact_verify import (
    verify_inclusions,
    verify_native_fonts,
    verify_publish_parts,
)
from app.services.edition_artifacts import (
    EditionArtifactUnavailable,
    open_edition,
)
from app.services.jcs import jcs_bytes
from app.services.reader_plan import reader_plan

_PLANS = text(
    "SELECT frame_id, page_plan FROM edition_page_plans"
    " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id"
)
_WIRES = text(
    "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
    " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id, page_n"
)
_INCLUSIONS = text(
    "SELECT ei.item_version_id, v.item_id, i.source_id, ei.rundown_group,"
    " ei.position, ei.reasons FROM edition_items ei"
    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
    " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
    " WHERE ei.edition_id = :e AND ei.user_id = :u"
)
_FONT_CSS_ENTRY = "assets/curated-fonts.css"
_READING_CSS = (
    "body{font:17px/1.55 Georgia,serif;margin:2rem auto;max-width:46rem;"
    "color:#1b1814;background:#fbf7ee;padding:0 1rem}"
    "header{border-bottom:2px solid #1b1814;margin-bottom:1.5rem}"
    "h1{font-size:2.4rem;margin:0 0 .35rem}"
    "h2{font-size:1.35rem;margin:2rem 0 .6rem}"
    "h3{font-size:1.05rem;margin:1.4rem 0 .5rem;color:#5a5144}"
    ".meta,.credit,.locator,.picture-note{font:13px/1.45 system-ui,sans-serif;color:#5a5144}"
    ".page{border-top:1px solid #b8aa92;padding-top:.6rem}"
    ".text{margin:.45rem 0}.text[data-role='title']{font-size:1.6em;font-weight:700}"
    ".text[data-role='deck']{font-size:1.15em;font-style:italic}"
    ".text[data-role='masthead']{font-size:2em;font-weight:700}"
    ".rows{margin:.45rem 0}.row{display:block}"
    "figure{margin:1rem 0;padding:1rem;border:1px solid #b8aa92}"
    "figure.picture img{display:block;max-width:100%;height:auto;margin:0 0 .6rem}"
    "hr{border:0;border-top:1px solid #b8aa92;margin:1.2rem 0}"
    ".decorative{display:none}"
    ".unsupported{font:13px/1.4 system-ui,sans-serif;color:#8a2b1c}"
    "details.manifest{margin-top:2rem;border-top:2px solid #1b1814;padding-top:1rem}"
    "pre{white-space:pre-wrap;word-break:break-word;font:12px/1.45 ui-monospace,monospace}"
)


@dataclass(frozen=True)
class EditionBundle:
    filename: str
    body: bytes


def _asset_name(value: object) -> str:
    if not isinstance(value, str) or not value or Path(value).name != value:
        raise EditionArtifactUnavailable()
    if value in {".", ".."} or "/" in value or "\\" in value:
        raise EditionArtifactUnavailable()
    return value


def _frame_segment(frame: str) -> str:
    return quote(frame, safe="")


def _safe_date(value: object) -> str:
    text_value = str(value) if value is not None else "edition"
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", text_value).strip("._-")
    return cleaned[:48] or "edition"


def _verified_asset(path: Path, descriptor: Mapping[str, Any]) -> bytes:
    try:
        body = path.read_bytes()
    except OSError as error:
        raise EditionArtifactUnavailable() from error
    if descriptor.get("digest") != sha256_digest(body) or descriptor.get("size") != len(body):
        raise EditionArtifactUnavailable()
    return body


def _add_asset(entries: dict[str, bytes], name: str, body: bytes) -> None:
    existing = entries.get(name)
    if existing is not None and existing != body:
        raise EditionArtifactUnavailable()
    entries[name] = body


async def _stored_picture_entries(
    session: AsyncSession,
    *,
    user_id: Any,
    edition_id: Any,
    manifest: Mapping[str, Any],
) -> dict[str, bytes]:
    from app.repositories.edition_pictures import EditionPictureRepo

    rows = manifest.get("assets")
    declared = {
        str(asset.get("digest")).removeprefix("sha256:")
        for asset in (rows if isinstance(rows, list) else [])
        if isinstance(asset, Mapping)
        and asset.get("reference_only") is False
        and isinstance(asset.get("digest"), str)
        and str(asset.get("digest")).startswith("sha256:")
    }
    if not declared:
        return {}
    stored = await EditionPictureRepo(session, user_id=user_id).list(edition_id=edition_id)
    found: dict[str, bytes] = {}
    for row in stored:
        digest = str(row["digest"])
        if digest not in declared:
            continue
        raw = row.get("bytes")
        if not isinstance(raw, (bytes, bytearray)):
            raise EditionArtifactUnavailable()
        body = bytes(raw)
        if sha256_digest(body) != "sha256:" + digest:
            raise EditionArtifactUnavailable()
        found[f"assets/pictures/{digest}.webp"] = body
    if set(found) != {f"assets/pictures/{digest}.webp" for digest in declared}:
        raise EditionArtifactUnavailable()
    return found


def _asset_entries(
    manifest: Mapping[str, Any],
    assets: ShippedAssets,
    pictures: Mapping[str, bytes] | None = None,
) -> dict[str, bytes]:
    entries: dict[str, bytes] = {}
    style_assets = manifest.get("style_assets")
    if not isinstance(style_assets, list):
        raise EditionArtifactUnavailable()
    for asset in style_assets:
        if not isinstance(asset, Mapping):
            raise EditionArtifactUnavailable()
        role = str(asset.get("role"))
        if role == "font_css":
            path = assets.font_css
            entry = _FONT_CSS_ENTRY
        else:
            annotations = asset.get("annotations")
            relative = (
                annotations.get("org.thedailytea.asset")
                if isinstance(annotations, Mapping)
                else None
            )
            if (
                not isinstance(relative, str)
                or Path(relative).is_absolute()
                or ".." in Path(relative).parts
            ):
                raise EditionArtifactUnavailable()
            path = assets.root / relative
            entry = f"assets/{relative}"
        _add_asset(entries, entry, _verified_asset(path, asset))
    fonts = manifest.get("fonts")
    if not isinstance(fonts, list):
        raise EditionArtifactUnavailable()
    for font in fonts:
        if not isinstance(font, Mapping) or font.get("face") == "native":
            continue
        file_name = _asset_name(font.get("file"))
        _add_asset(
            entries,
            f"assets/fonts/{file_name}",
            _verified_asset(assets.fonts_dir / file_name, font),
        )
        licence = font.get("licence")
        if not isinstance(licence, Mapping):
            raise EditionArtifactUnavailable()
        licence_name = _asset_name(licence.get("file"))
        licence_path = next(
            (
                directory / licence_name
                for directory in assets.licence_dirs
                if (directory / licence_name).is_file()
            ),
            None,
        )
        if licence_path is None:
            raise EditionArtifactUnavailable()
        _add_asset(
            entries,
            f"assets/licenses/{licence_name}",
            _verified_asset(licence_path, licence),
        )
    for name, body in (pictures or {}).items():
        _add_asset(entries, name, body)
    return entries


def _inline_font_css(manifest: Mapping[str, Any], asset_entries: Mapping[str, bytes]) -> str:
    css = asset_entries.get(_FONT_CSS_ENTRY, b"").decode("utf-8")
    fonts = manifest.get("fonts")
    font_rows = (
        [row for row in fonts if isinstance(row, Mapping)] if isinstance(fonts, list) else []
    )
    for row in font_rows:
        if row.get("face") == "native":
            continue
        file_name = row.get("file")
        if not isinstance(file_name, str):
            continue
        body = asset_entries.get(f"assets/fonts/{file_name}")
        if body is None:
            continue
        data_url = "data:font/woff2;base64," + base64.b64encode(body).decode("ascii")
        for quoted in (
            f"'/fonts/curated/{file_name}'",
            f'"/fonts/curated/{file_name}"',
            f"/fonts/curated/{file_name}",
        ):
            css = css.replace(quoted, data_url)
    for match in re.finditer(r"url\(\s*['\"]?([^)'\"]*)", css):
        target = match.group(1).strip()
        if not target.startswith("data:"):
            raise EditionArtifactUnavailable()
    return css


def _native_font_css(plans: Mapping[str, Mapping[str, Any]]) -> str:
    rules: list[str] = []
    for frame_id in sorted(plans):
        native = plans[frame_id].get("native_face")
        if not isinstance(native, Mapping):
            continue
        encoded = native.get("woff2_b64")
        family = native.get("family")
        if not isinstance(encoded, str) or not isinstance(family, str) or not family:
            continue
        try:
            base64.b64decode(encoded, validate=True)
        except ValueError as error:
            raise EditionArtifactUnavailable() from error
        rules.append(
            "@font-face{font-family:"
            + json.dumps(family)
            + ";src:url(data:font/woff2;base64,"
            + encoded
            + ") format('woff2');font-weight:400;font-style:normal}"
        )
    return "".join(rules)


def _primitive_text(primitive: Mapping[str, Any]) -> str:
    lines = primitive.get("lines")
    pieces: list[str] = []
    if isinstance(lines, list):
        for line in lines:
            if isinstance(line, Mapping) and isinstance(line.get("text"), str):
                pieces.append(line["text"])
    text = " ".join(piece for piece in pieces if piece).strip()
    if text:
        return text
    for key in ("initial_text", "text"):
        value = primitive.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _render_primitive(
    primitive: Mapping[str, Any], pictures: Mapping[str, str] | None = None
) -> str:
    kind = primitive.get("type")
    kind_text = kind if isinstance(kind, str) and kind else "unknown"
    escaped_kind = html.escape(kind_text, quote=True)
    role = primitive.get("role")
    escaped_role = html.escape(role if isinstance(role, str) else "", quote=True)
    if kind_text == "text":
        text = _primitive_text(primitive)
        if not text:
            return ""
        return (
            f'<p class="text" data-primitive="text" data-role="{escaped_role}">'
            f"{html.escape(text)}</p>"
        )
    if kind_text == "rows":
        lines = primitive.get("lines")
        row_parts: list[str] = []
        if isinstance(lines, list):
            for line in lines:
                if isinstance(line, Mapping) and isinstance(line.get("text"), str):
                    row_parts.append(f'<span class="row">{html.escape(line["text"])}</span>')
        text = _primitive_text(primitive)
        if not row_parts and text:
            row_parts = [f'<span class="row">{html.escape(text)}</span>']
        if not row_parts:
            return ""
        return (
            f'<p class="rows" data-primitive="rows" data-role="{escaped_role}">'
            + "".join(row_parts)
            + "</p>"
        )
    if kind_text == "picture":
        alt = primitive.get("alt")
        credit = primitive.get("credit")
        parts = ['<figure class="picture" data-primitive="picture">']
        rendition = primitive.get("picture_rendition")
        digest = rendition.get("digest") if isinstance(rendition, Mapping) else None
        stored = (
            isinstance(rendition, Mapping)
            and rendition.get("state") == "stored"
            and isinstance(digest, str)
            and pictures is not None
            and digest in pictures
        )
        if stored:
            alt_text = html.escape(alt if isinstance(alt, str) else "", quote=True)
            parts.append(
                f'<img src="assets/pictures/{digest}.webp" alt="{alt_text}" loading="lazy">'
            )
        if isinstance(alt, str) and alt:
            parts.append(f"<figcaption>{html.escape(alt)}</figcaption>")
        if isinstance(credit, str) and credit:
            parts.append(f'<p class="credit">{html.escape(credit)}</p>')
        if not stored:
            parts.append(
                '<p class="picture-note">Picture reference only; not stored in this copy.</p>'
            )
        parts.append("</figure>")
        return "".join(parts)
    if kind_text in {"rule", "line"}:
        return f'<hr class="rule" data-primitive="{escaped_kind}">'
    if kind_text in {"shape", "marks"}:
        return (
            f'<span class="decorative" data-primitive="{escaped_kind}" aria-hidden="true"></span>'
        )
    alt = primitive.get("alt")
    detail = html.escape(alt) if isinstance(alt, str) and alt else ""
    return f'<p class="unsupported" data-primitive="{escaped_kind}">[{escaped_kind}] {detail}</p>'


def _reading_copy_html(
    manifest: Mapping[str, Any],
    plans: Mapping[str, Mapping[str, Any]],
    asset_entries: Mapping[str, bytes],
) -> bytes:
    edition = manifest.get("edition")
    header = edition if isinstance(edition, Mapping) else {}
    title = f"The Daily Tea — No. {header.get('number')} — {header.get('local_date')}"
    css = _inline_font_css(manifest, asset_entries) + _native_font_css(plans) + _READING_CSS
    pictures = {
        name.removeprefix("assets/pictures/").removesuffix(".webp"): name
        for name in asset_entries
        if name.startswith("assets/pictures/")
    }
    parts = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'; font-src data:; img-src 'self'; base-uri 'none'; "
        "form-action 'none'\">",
        f"<title>{html.escape(title)}</title>",
        f"<style>{css}</style>",
        "</head>",
        "<body>",
        "<header>",
        "<h1>The Daily Tea</h1>",
        f'<p class="meta">No. {html.escape(str(header.get("number")))} · '
        f"{html.escape(str(header.get('local_date')))} · composed "
        f"{html.escape(str(header.get('composed_at')))}</p>",
        "</header>",
    ]
    for frame_id in sorted(plans):
        projected = reader_plan(plans[frame_id])
        pages = projected.get("pages")
        page_rows = (
            [page for page in pages if isinstance(page, Mapping)] if isinstance(pages, list) else []
        )
        parts.append(f'<section class="frame" data-frame="{html.escape(frame_id, quote=True)}">')
        plural = "" if len(page_rows) == 1 else "s"
        parts.append(f"<h2>Frame {html.escape(frame_id)} — {len(page_rows)} page{plural}</h2>")
        for page in sorted(page_rows, key=_page_number):
            page_n = page.get("n")
            parts.append(
                f'<section class="page" data-page="{html.escape(str(page_n), quote=True)}">'
            )
            heading = f"Page {html.escape(str(page_n))}"
            section = page.get("section")
            if isinstance(section, str) and section:
                heading += f" · {html.escape(section)}"
            parts.append(f"<h3>{heading}</h3>")
            primitives = page.get("primitives")
            for primitive in primitives if isinstance(primitives, list) else []:
                if isinstance(primitive, Mapping):
                    parts.append(_render_primitive(primitive, pictures))
            parts.append("</section>")
        parts.append("</section>")
    manifest_text = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False)
    parts.extend(
        [
            '<details class="manifest"><summary>Artifact manifest (v1)</summary><pre>'
            f"{html.escape(manifest_text)}</pre></details>",
            f'<footer class="meta"><p>Manifest digest '
            f"<code>{html.escape(str(manifest.get('manifest_digest')))}</code></p></footer>",
            "</body>",
            "</html>",
        ]
    )
    return "".join(parts).encode("utf-8")


def _page_number(page: Mapping[str, Any]) -> int:
    value = page.get("n")
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _zip_bytes(entries: Mapping[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            archive.writestr(
                info, entries[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9
            )
    return out.getvalue()


async def export_edition_bundle(
    session: AsyncSession,
    *,
    user_id: Any,
    edition_id: Any,
    assets_root: ShippedAssets | None = None,
) -> EditionBundle | None:
    assets = assets_root or shipped_assets()
    opened = await open_edition(session, user_id=user_id, edition_id=edition_id, assets_root=assets)
    if opened is None:
        return None
    manifest = opened.manifest
    params = {"e": edition_id, "u": user_id}
    plan_rows = (await session.execute(_PLANS, params)).mappings()
    plans: dict[str, Mapping[str, Any]] = {}
    for row in plan_rows:
        if isinstance(row["page_plan"], Mapping):
            plans[str(row["frame_id"])] = row["page_plan"]
    wire_rows = cast(
        "Sequence[Mapping[str, object]]",
        [dict(row) for row in (await session.execute(_WIRES, params)).mappings()],
    )
    inclusion_rows = cast(
        "Sequence[Mapping[str, object]]",
        [dict(row) for row in (await session.execute(_INCLUSIONS, params)).mappings()],
    )
    failures = verify_publish_parts(manifest, plans, wire_rows)
    failures.extend(verify_native_fonts(manifest, plans))
    try:
        failures.extend(verify_inclusions(manifest, inclusion_rows))
    except ArtifactUnavailable as error:
        raise EditionArtifactUnavailable() from error
    if failures:
        raise EditionArtifactUnavailable()
    wires: dict[tuple[str, int], bytes] = {}
    for row in wire_rows:
        payload = row.get("gzip")
        page_n = row.get("page_n")
        if (
            not isinstance(payload, (bytes, bytearray))
            or not isinstance(page_n, int)
            or isinstance(page_n, bool)
        ):
            raise EditionArtifactUnavailable()
        wires[(str(row["frame_id"]), page_n)] = bytes(payload)
    picture_entries = await _stored_picture_entries(
        session, user_id=user_id, edition_id=edition_id, manifest=manifest
    )
    asset_entries = _asset_entries(manifest, assets, picture_entries)
    entries: dict[str, bytes] = {
        "manifest.json": jcs_bytes(manifest, reject_floats=True),
        "index.html": _reading_copy_html(manifest, plans, asset_entries),
    }
    for frame_id, plan in sorted(plans.items()):
        entries[f"plans/frame-{_frame_segment(frame_id)}.json"] = jcs_bytes(plan)
    for (frame_id, page_n), payload in sorted(wires.items()):
        entries[f"wire/frame-{_frame_segment(frame_id)}/{page_n}.gz"] = payload
    for name, body in asset_entries.items():
        entries[name] = body
    edition = manifest.get("edition")
    header = edition if isinstance(edition, Mapping) else {}
    filename = f"the-daily-tea-{_safe_date(header.get('local_date'))}-no-{header.get('number')}.zip"
    return EditionBundle(filename=filename, body=_zip_bytes(entries))
