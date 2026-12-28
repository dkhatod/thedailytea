"""Content fingerprints for the bounded render-receipt cache."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

from app.services.artifact_contract import shipped_assets


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plans_content_digest(rows: Sequence[tuple[str, str]]) -> str:
    ordered = sorted(rows, key=lambda row: row[0])
    lines = [f"{frame}:{_sha_text(plan_text)}" for frame, plan_text in ordered]
    return _sha_text("\n".join(lines))


def wires_content_digest(rows: Sequence[tuple[str, int, bytes, str]]) -> str:
    ordered = sorted(rows, key=lambda row: (row[0], row[1]))
    lines = [
        f"{frame}:{page_n}:{hashlib.sha256(bytes(gzip)).hexdigest()}:{etag}"
        for frame, page_n, gzip, etag in ordered
    ]
    return _sha_text("\n".join(lines))


def inclusions_content_digest(rows: Sequence[tuple[str, str, str, str, int, str]]) -> str:
    lines: list[tuple[tuple[str, int, str, str, str], str]] = []
    for item_version, item, source, group, position, reasons_text in rows:
        line = f"{item_version}:{item}:{source}:{group}:{position}:{_sha_text(reasons_text)}"
        lines.append(((group, int(position), item_version, item, source), line))
    lines.sort(key=lambda item: item[0])
    return _sha_text("\n".join(line for _key, line in lines))


def content_digest_of(plans: str, wires: str, inclusions: str) -> str:
    return _sha_text(f"{plans}\n{wires}\n{inclusions}")


def _file_digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return "missing"


def shipped_assets_digest() -> str:
    assets = shipped_assets()
    root = assets.root
    records: list[tuple[str, str]] = [("css", _file_digest(assets.font_css))]
    seen: set[Path] = set()
    files: list[tuple[str, str]] = []
    for directory in (assets.fonts_dir, *assets.licence_dirs):
        try:
            entries = sorted(directory.iterdir(), key=lambda path: path.name)
        except OSError:
            continue
        for path in entries:
            if not path.is_file() or path in seen:
                continue
            seen.add(path)
            try:
                label = str(path.relative_to(root))
            except ValueError:
                label = str(path)
            files.append((label, _file_digest(path)))
    records.extend(sorted(files))
    digest = hashlib.sha256()
    digest.update(str(root).encode("utf-8", "surrogatepass"))
    for label, value in records:
        digest.update(b"\0")
        digest.update(label.encode("utf-8", "surrogatepass"))
        digest.update(b"\0")
        digest.update(value.encode("ascii"))
    return digest.hexdigest()
