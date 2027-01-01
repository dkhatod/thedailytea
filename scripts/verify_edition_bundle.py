"""Independently verify a portable edition bundle without the product server.

The verifier uses only the Python standard library: it reads manifest.json, recomputes
the RFC 8785 JCS manifest digest and every plan, wire, font, CSS and licence descriptor
from the bundled bytes, checks wire slices against their stored plans, checks native
fonts inside plans, and rejects a reading copy with active or external content.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
import zipfile
import zlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote

MAX_ENTRY_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
PLAN_MEDIA_TYPE = "application/vnd.thedailytea.page-plan+json"
WIRE_MEDIA_TYPE = "application/vnd.thedailytea.plan-wire+gzip"
FONT_CSS_MEDIA_TYPE = "text/css; charset=utf-8"
FONT_CSS_ENTRY = "assets/curated-fonts.css"
FORBIDDEN_HTML = re.compile(
    r"<\s*(script|link|iframe|object|embed|base|form|svg)\b|@import|"
    r"javascript:|\son[a-z]+\s*=|url\(\s*['\"]?\s*(?:https?:)?//|"
    r"(?:src|href)\s*=\s*['\"]\s*(?:https?:)?//",
    re.IGNORECASE,
)
PICTURE_IMG = re.compile(r"<\s*img\b([^>]*)>", re.IGNORECASE)
PICTURE_ATTR = re.compile(r'([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*"([^"]*)"')


class CanonicalError(ValueError):
    pass


def _escape_string(value: str) -> str:
    pieces = ['"']
    for character in value:
        codepoint = ord(character)
        if character == '"':
            pieces.append('\\"')
        elif character == "\\":
            pieces.append("\\\\")
        elif character == "\b":
            pieces.append("\\b")
        elif character == "\f":
            pieces.append("\\f")
        elif character == "\n":
            pieces.append("\\n")
        elif character == "\r":
            pieces.append("\\r")
        elif character == "\t":
            pieces.append("\\t")
        elif codepoint < 0x20:
            pieces.append(f"\\u{codepoint:04x}")
        elif 0xD800 <= codepoint <= 0xDFFF:
            raise CanonicalError("lone surrogate")
        else:
            pieces.append(character)
    pieces.append('"')
    return "".join(pieces)


def _es_number(value: float) -> str:
    if value == 0:
        return "0"
    sign = "-" if value < 0 else ""
    text = repr(abs(value)).lower()
    if "e" in text:
        mantissa, exponent_text = text.split("e")
        exponent = int(exponent_text)
    else:
        mantissa, exponent = text, 0
    if "." in mantissa:
        whole, fraction = mantissa.split(".")
        digits = whole + fraction
        point = len(whole) + exponent
    else:
        digits = mantissa
        point = len(mantissa) + exponent
    start = 0
    while start < len(digits) and digits[start] == "0":
        start += 1
    digits = digits[start:]
    point -= start
    digits = digits.rstrip("0")
    if not digits:
        return "0"
    count = len(digits)
    if count <= point <= 21:
        return sign + digits + "0" * (point - count)
    if 0 < point <= 21:
        return sign + digits[:point] + "." + digits[point:]
    if -6 < point <= 0:
        return sign + "0." + "0" * (-point) + digits
    exponent_value = point - 1
    exponent_out = f"+{exponent_value}" if exponent_value >= 0 else str(exponent_value)
    if count == 1:
        return f"{sign}{digits}e{exponent_out}"
    return f"{sign}{digits[0]}.{digits[1:]}e{exponent_out}"


def _number(value: int | float, reject_floats: bool) -> str:
    if isinstance(value, float):
        if reject_floats:
            raise CanonicalError("float")
        if not math.isfinite(value):
            raise CanonicalError("non-finite")
        return _es_number(value)
    if abs(value) > 2**53 - 1:
        raise CanonicalError("unsafe integer")
    return str(value)


def _serialize(value: object, reject_floats: bool, out: list[str]) -> None:
    if value is None:
        out.append("null")
    elif isinstance(value, bool):
        out.append("true" if value else "false")
    elif isinstance(value, (int, float)):
        out.append(_number(value, reject_floats))
    elif isinstance(value, str):
        out.append(_escape_string(value))
    elif isinstance(value, Mapping):
        keys = sorted(value, key=lambda key: str(key).encode("utf-16-be"))
        if not all(isinstance(key, str) for key in value):
            raise CanonicalError("non-string key")
        out.append("{")
        for index, key in enumerate(keys):
            if index:
                out.append(",")
            out.append(_escape_string(key))
            out.append(":")
            _serialize(value[key], reject_floats, out)
        out.append("}")
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _serialize(item, reject_floats, out)
        out.append("]")
    else:
        raise CanonicalError("unsupported")


def canonical(value: object, *, reject_floats: bool = False) -> bytes:
    pieces: list[str] = []
    _serialize(value, reject_floats, pieces)
    return "".join(pieces).encode("utf-8")


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _safe_member(name: str) -> bool:
    if not name or name.startswith("/") or "\\" in name:
        return False
    parts = name.split("/")
    return all(part not in {"", ".", ".."} for part in parts)


def _asset_file(value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    if "/" in value or "\\" in value or value in {".", ".."}:
        return None
    return value


def _frame_segment(frame: str) -> str:
    return quote(frame, safe="")


def _read_entries(path: Path, failures: list[dict[str, object]]) -> dict[str, bytes] | None:
    entries: dict[str, bytes] = {}
    total = 0
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as error:
        failures.append({"code": "zip_invalid", "entry": str(path), "detail": str(error)})
        return None
    with archive:
        seen: set[str] = set()
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if not _safe_member(name):
                failures.append({"code": "unsafe_entry", "entry": name})
                continue
            if name in seen:
                failures.append({"code": "duplicate_entry", "entry": name})
                continue
            seen.add(name)
            if info.file_size > MAX_ENTRY_BYTES:
                failures.append({"code": "entry_too_large", "entry": name})
                continue
            try:
                with archive.open(info) as handle:
                    body = handle.read(MAX_ENTRY_BYTES + 1)
            except (OSError, zipfile.BadZipFile, zlib.error) as error:
                failures.append({"code": "zip_invalid", "entry": name, "detail": str(error)})
                continue
            if len(body) > MAX_ENTRY_BYTES:
                failures.append({"code": "entry_too_large", "entry": name})
                continue
            total += len(body)
            if total > MAX_TOTAL_BYTES:
                failures.append({"code": "bundle_too_large", "entry": name})
                return None
            entries[name] = body
    return entries


def _describe_descriptor(
    descriptor: object, expected_media: str | None, failures: list[dict[str, object]], entry: str
) -> tuple[str, int] | None:
    if not isinstance(descriptor, Mapping):
        failures.append({"code": "manifest_invalid", "entry": entry})
        return None
    digest = descriptor.get("digest")
    size = descriptor.get("size")
    if not isinstance(digest, str) or not DIGEST_PATTERN.fullmatch(digest):
        failures.append({"code": "manifest_invalid", "entry": entry})
        return None
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        failures.append({"code": "manifest_invalid", "entry": entry})
        return None
    if expected_media is not None and descriptor.get("mediaType") != expected_media:
        failures.append({"code": "manifest_invalid", "entry": entry})
        return None
    return digest, size


def _inflate_wire(payload: bytes) -> bytes | None:
    decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        body = decompressor.decompress(payload, MAX_ENTRY_BYTES + 1)
        if len(body) > MAX_ENTRY_BYTES or decompressor.unconsumed_tail:
            return None
        if not decompressor.eof or decompressor.unused_data:
            return None
        tail = decompressor.flush()
    except zlib.error:
        return None
    if len(body) + len(tail) > MAX_ENTRY_BYTES:
        return None
    return body + tail


def _page_map(plan: Mapping[str, Any]) -> dict[int, Mapping[str, Any]]:
    pages = plan.get("pages")
    mapped: dict[int, Mapping[str, Any]] = {}
    if isinstance(pages, list):
        for page in pages:
            if isinstance(page, Mapping) and isinstance(page.get("n"), int):
                mapped[page["n"]] = page
    return mapped


def _image_src(tag_body: str) -> str | None:
    """The img tag's one double-quoted src value, or None when malformed/obfuscated."""
    body = tag_body.strip()
    if body.endswith("/"):
        body = body[:-1].rstrip()
    position = 0
    attributes: list[tuple[str, str]] = []
    while position < len(body):
        if attributes and not body[position].isspace():
            return None
        while position < len(body) and body[position].isspace():
            position += 1
        if position >= len(body):
            break
        match = PICTURE_ATTR.match(body, position)
        if match is None:
            return None
        attributes.append((match.group(1).lower(), match.group(2)))
        position = match.end()
    sources = [value for name, value in attributes if name == "src"]
    if len(sources) != 1:
        return None
    if any(name != "src" and "src" in name for name, _ in attributes):
        return None
    return sources[0]


def _primitive_counts(page: Mapping[str, Any]) -> tuple[int, list[object]]:
    primitives = page.get("primitives")
    if not isinstance(primitives, list):
        return 0, []
    return len(primitives), [
        primitive.get("type") if isinstance(primitive, Mapping) else None
        for primitive in primitives
    ]


def verify_bundle(path: Path) -> dict[str, Any]:
    failures: list[dict[str, object]] = []
    entries = _read_entries(path, failures)
    report: dict[str, Any] = {
        "verified": False,
        "manifest_digest": None,
        "edition_id": None,
        "number": None,
        "frames": 0,
        "pages": 0,
        "primitives": 0,
        "parts": 0,
        "assets": 0,
        "reading_copy_bytes": 0,
        "failures": failures,
    }
    if entries is None:
        return report
    manifest_body = entries.get("manifest.json")
    if manifest_body is None:
        failures.append({"code": "missing_entry", "entry": "manifest.json"})
        return report
    try:
        manifest = json.loads(manifest_body)
    except (UnicodeDecodeError, ValueError):
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
        return report
    if not isinstance(manifest, dict):
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
        return report
    try:
        if canonical(manifest, reject_floats=True) != manifest_body:
            failures.append({"code": "manifest_not_canonical", "entry": "manifest.json"})
    except CanonicalError:
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
        return report
    manifest_digest = manifest.get("manifest_digest")
    if not isinstance(manifest_digest, str) or not DIGEST_PATTERN.fullmatch(manifest_digest):
        failures.append({"code": "manifest_digest_invalid", "entry": "manifest.json"})
    else:
        report["manifest_digest"] = manifest_digest
        body = {key: value for key, value in manifest.items() if key != "manifest_digest"}
        try:
            recomputed = _digest(canonical(body, reject_floats=True))
        except CanonicalError:
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
        else:
            if recomputed != manifest_digest:
                failures.append({"code": "manifest_digest_mismatch", "entry": "manifest.json"})
    if manifest.get("manifest_version") != 1 or isinstance(manifest.get("manifest_version"), bool):
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
    edition = manifest.get("edition")
    if isinstance(edition, Mapping):
        report["edition_id"] = edition.get("id")
        report["number"] = edition.get("number")
    parts = manifest.get("parts")
    style_assets = manifest.get("style_assets")
    fonts = manifest.get("fonts")
    if (
        not isinstance(parts, list)
        or not isinstance(style_assets, list)
        or not isinstance(fonts, list)
    ):
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
        return report
    if not isinstance(manifest.get("assets"), list) or not isinstance(
        manifest.get("inclusions"), list
    ):
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
    expected: dict[str, tuple[str, int]] = {}
    picture_entries: set[str] = set()
    plan_parts: dict[str, tuple[str, str, int]] = {}
    wire_parts: list[tuple[str, str, int, str, int]] = []
    for part in parts:
        if not isinstance(part, Mapping):
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        role = part.get("role")
        frame = part.get("frame")
        if not isinstance(frame, str) or not frame:
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        segment = _frame_segment(frame)
        if role == "plan":
            described = _describe_descriptor(part, PLAN_MEDIA_TYPE, failures, "manifest.json")
            if described is None:
                continue
            entry = f"plans/frame-{segment}.json"
            if entry in expected:
                failures.append({"code": "duplicate_descriptor", "entry": entry})
            expected[entry] = described
            plan_parts[frame] = (entry, described[0], described[1])
        elif role == "wire":
            described = _describe_descriptor(part, WIRE_MEDIA_TYPE, failures, "manifest.json")
            page_n = part.get("page_n")
            if described is None:
                continue
            if not isinstance(page_n, int) or isinstance(page_n, bool) or page_n < 0:
                failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
                continue
            entry = f"wire/frame-{segment}/{page_n}.gz"
            if entry in expected:
                failures.append({"code": "duplicate_descriptor", "entry": entry})
            expected[entry] = described
            wire_parts.append((entry, frame, page_n, described[0], described[1]))
        else:
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
    expected["manifest.json"] = ("", 0)
    expected["index.html"] = ("", 0)
    font_css_seen = False
    for asset in style_assets:
        if not isinstance(asset, Mapping):
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        role = asset.get("role")
        if role == "font_css":
            entry = FONT_CSS_ENTRY
            font_css_seen = True
        else:
            annotations = asset.get("annotations")
            relative = (
                annotations.get("org.thedailytea.asset")
                if isinstance(annotations, Mapping)
                else None
            )
            if not isinstance(relative, str) or not _safe_member(relative):
                failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
                continue
            entry = f"assets/{relative}"
        described = _describe_descriptor(
            asset, FONT_CSS_MEDIA_TYPE if role == "font_css" else None, failures, "manifest.json"
        )
        if described is not None:
            expected[entry] = described
    if not font_css_seen:
        failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
    native_fonts: list[tuple[str, str, int]] = []
    for font in fonts:
        if not isinstance(font, Mapping):
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        if font.get("face") == "native":
            frame = font.get("frame")
            described = _describe_descriptor(font, "font/woff2", failures, "manifest.json")
            if described is None or not isinstance(frame, str):
                failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            else:
                native_fonts.append((frame, described[0], described[1]))
            continue
        file_name = _asset_file(font.get("file"))
        described = _describe_descriptor(font, "font/woff2", failures, "manifest.json")
        if file_name is None or described is None:
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        expected[f"assets/fonts/{file_name}"] = described
        licence = font.get("licence")
        licence_name = _asset_file(licence.get("file")) if isinstance(licence, Mapping) else None
        licence_described = (
            _describe_descriptor(licence, "text/plain; charset=utf-8", failures, "manifest.json")
            if isinstance(licence, Mapping)
            else None
        )
        if licence_name is None or licence_described is None:
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        expected[f"assets/licenses/{licence_name}"] = licence_described
    for asset in manifest.get("assets") if isinstance(manifest.get("assets"), list) else []:
        if not isinstance(asset, Mapping) or asset.get("reference_only") is not False:
            continue
        described = _describe_descriptor(asset, "image/webp", failures, "manifest.json")
        digest = asset.get("digest")
        if described is None or not isinstance(digest, str) or not digest.startswith("sha256:"):
            failures.append({"code": "manifest_invalid", "entry": "manifest.json"})
            continue
        hex_digest = digest.removeprefix("sha256:")
        entry = f"assets/pictures/{hex_digest}.webp"
        expected[entry] = described
        picture_entries.add(entry)
    asset_paths = (
        set(expected)
        - {"manifest.json", "index.html"}
        - {entry for entry, _, _, _, _ in wire_parts}
        - {entry for entry, _, _ in plan_parts.values()}
    )
    report["assets"] = len(asset_paths)
    for name in sorted(set(expected) - set(entries)):
        failures.append({"code": "missing_entry", "entry": name})
    for name in sorted(set(entries) - set(expected)):
        failures.append({"code": "unexpected_entry", "entry": name})
    plan_docs: dict[str, Mapping[str, Any]] = {}
    pages_total = 0
    primitives_total = 0
    for frame, (entry, digest, size) in plan_parts.items():
        body = entries.get(entry)
        if body is None:
            continue
        try:
            document = json.loads(body)
        except (UnicodeDecodeError, ValueError):
            failures.append({"code": "part_invalid", "entry": entry})
            continue
        if not isinstance(document, Mapping):
            failures.append({"code": "part_invalid", "entry": entry})
            continue
        try:
            encodes = canonical(document)
        except CanonicalError:
            failures.append({"code": "part_invalid", "entry": entry})
            continue
        if _digest(encodes) != digest:
            failures.append({"code": "part_digest_mismatch", "entry": entry})
        if len(encodes) != size:
            failures.append({"code": "part_size_mismatch", "entry": entry})
        plan_docs[frame] = document
        pages = document.get("pages")
        if isinstance(pages, list):
            pages_total += len(pages)
            for page in pages:
                if isinstance(page, Mapping):
                    primitives_total += _primitive_counts(page)[0]
        bind_edition = edition.get("id") if isinstance(edition, Mapping) else None
        if bind_edition is not None and str(document.get("edition_id")) != str(bind_edition):
            failures.append({"code": "part_binding_mismatch", "entry": entry})
        if str(document.get("frame_id")) != frame:
            failures.append({"code": "part_binding_mismatch", "entry": entry})
    report["frames"] = len(plan_docs)
    report["pages"] = pages_total
    report["primitives"] = primitives_total
    report["parts"] = len(plan_parts) + len(wire_parts)
    for entry, frame, page_n, digest, size in wire_parts:
        body = entries.get(entry)
        if body is None:
            continue
        if _digest(body) != digest:
            failures.append({"code": "part_digest_mismatch", "entry": entry})
        if len(body) != size:
            failures.append({"code": "part_size_mismatch", "entry": entry})
        raw = _inflate_wire(body)
        if raw is None:
            failures.append({"code": "wire_invalid", "entry": entry})
            continue
        try:
            document = json.loads(raw)
        except (UnicodeDecodeError, ValueError):
            failures.append({"code": "wire_invalid", "entry": entry})
            continue
        if not isinstance(document, Mapping):
            failures.append({"code": "wire_invalid", "entry": entry})
            continue
        try:
            canonical_wire = json.dumps(
                document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        except (TypeError, ValueError):
            failures.append({"code": "wire_invalid", "entry": entry})
            continue
        if raw != canonical_wire:
            failures.append({"code": "wire_invalid", "entry": entry})
        plan = plan_docs.get(frame)
        if not isinstance(plan, Mapping):
            failures.append({"code": "wire_invalid", "entry": entry})
            continue
        plan_pages = _page_map(plan)
        wire_pages = document.get("pages")
        if not isinstance(wire_pages, list):
            failures.append({"code": "wire_invalid", "entry": entry})
            continue
        if document.get("page_count") != len(plan_pages):
            failures.append({"code": "wire_invalid", "entry": entry})
        if page_n == 0:
            if [
                page.get("n") if isinstance(page, Mapping) else None for page in wire_pages
            ] != list(plan_pages):
                failures.append({"code": "wire_invalid", "entry": entry})
                continue
            expected_pages = plan_pages
        else:
            if len(wire_pages) != 1 or not isinstance(wire_pages[0], Mapping):
                failures.append({"code": "wire_invalid", "entry": entry})
                continue
            if wire_pages[0].get("n") != page_n or page_n not in plan_pages:
                failures.append({"code": "wire_invalid", "entry": entry})
                continue
            expected_pages = {page_n: plan_pages[page_n]}
        for wire_page in wire_pages:
            if not isinstance(wire_page, Mapping):
                failures.append({"code": "wire_invalid", "entry": entry})
                continue
            wire_n = wire_page.get("n")
            if not isinstance(wire_n, int) or isinstance(wire_n, bool):
                failures.append({"code": "wire_invalid", "entry": entry})
                continue
            plan_page = expected_pages.get(wire_n)
            if plan_page is None:
                failures.append({"code": "wire_invalid", "entry": entry})
                continue
            if _primitive_counts(wire_page) != _primitive_counts(plan_page):
                failures.append({"code": "wire_invalid", "entry": entry})
    for entry, (digest, size) in expected.items():
        if entry in {"manifest.json", "index.html"}:
            continue
        if entry.endswith(".gz") and any(entry == item[0] for item in wire_parts):
            continue
        if any(entry == item[0] for item in plan_parts.values()):
            continue
        body = entries.get(entry)
        if body is None:
            continue
        if _digest(body) != digest:
            failures.append({"code": "asset_digest_mismatch", "entry": entry})
        if len(body) != size:
            failures.append({"code": "asset_size_mismatch", "entry": entry})
    for frame, digest, size in native_fonts:
        plan = plan_docs.get(frame)
        native = plan.get("native_face") if isinstance(plan, Mapping) else None
        encoded = native.get("woff2_b64") if isinstance(native, Mapping) else None
        if not isinstance(encoded, str):
            failures.append({"code": "native_font_missing", "entry": f"native:{frame}"})
            continue
        try:
            body = base64.b64decode(encoded, validate=True)
        except ValueError:
            failures.append({"code": "native_font_invalid", "entry": f"native:{frame}"})
            continue
        if _digest(body) != digest:
            failures.append({"code": "asset_digest_mismatch", "entry": f"native:{frame}"})
        if len(body) != size:
            failures.append({"code": "asset_size_mismatch", "entry": f"native:{frame}"})
    html_body = entries.get("index.html")
    if html_body is not None:
        report["reading_copy_bytes"] = len(html_body)
        try:
            html_text = html_body.decode("utf-8")
        except UnicodeDecodeError:
            failures.append({"code": "reading_copy_unsafe", "entry": "index.html"})
        else:
            image_tags = PICTURE_IMG.findall(html_text)
            unsafe_images = False
            for tag_body in image_tags:
                src = _image_src(tag_body)
                if src is None or src not in picture_entries or src not in entries:
                    unsafe_images = True
                    break
            if (
                not html_text.lower().startswith("<!doctype html>")
                or FORBIDDEN_HTML.search(html_text)
                or unsafe_images
                or "default-src 'none'" not in html_text
                or (image_tags and "img-src 'self'" not in html_text)
                or "data:font/woff2;base64," not in html_text
            ):
                failures.append({"code": "reading_copy_unsafe", "entry": "index.html"})
    report["verified"] = not failures
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a portable edition bundle offline.")
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    report = verify_bundle(args.bundle)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        status = "verified" if report["verified"] else "FAILED"
        print(
            f"{status}: {report['edition_id']} frames={report['frames']} pages={report['pages']} "
            f"parts={report['parts']} assets={report['assets']} "
            f"digest={report['manifest_digest']}"
        )
        for failure in report["failures"]:
            print(f"  {failure['code']}: {failure.get('entry', '')}")
    return 0 if report["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
