from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from app.core.music_follows import MBID_PATTERN, normalize_mbid

MAX_IMPORT_CHARS = 20_000
MAX_IMPORT_LINES = 25


@dataclass(frozen=True)
class ImportLine:
    line: int
    raw: str
    name: str
    mbid: str | None
    error: str | None = None


def _name_error(name: str) -> str | None:
    if not name:
        return None
    if len(name) > 300 or any(ord(char) < 32 for char in name) or not name.strip():
        return "invalid_name"
    return None


def _line(raw: str, *, line: int, name: str, mbid_text: str | None) -> ImportLine | None:
    clean_name = name.strip()
    clean_mbid = (mbid_text or "").strip()
    if not clean_name and not clean_mbid:
        return None
    error = _name_error(clean_name)
    mbid: str | None = None
    if clean_mbid:
        mbid = normalize_mbid(clean_mbid)
        if mbid is None:
            error = error or "invalid_mbid"
    if not clean_name and mbid is None and error is None:
        error = "invalid_name"
    return ImportLine(line=line, raw=raw, name=clean_name, mbid=mbid, error=error)


def _bounded(rows: list[ImportLine]) -> list[ImportLine]:
    if not rows:
        raise ValueError("import contains no artists")
    if len(rows) > MAX_IMPORT_LINES:
        raise ValueError(f"import exceeds {MAX_IMPORT_LINES} lines")
    return rows


def _parse_text(text: str) -> list[ImportLine]:
    rows: list[ImportLine] = []
    for number, source in enumerate(text.splitlines(), start=1):
        raw = source.strip()
        if not raw or raw.startswith("#"):
            continue
        if "|" in raw:
            name, mbid_text = raw.split("|", 1)
        elif MBID_PATTERN.fullmatch(raw.lower()):
            name, mbid_text = "", raw
        else:
            name, mbid_text = raw, ""
        row = _line(raw, line=number, name=name, mbid_text=mbid_text)
        if row is not None:
            rows.append(row)
    return _bounded(rows)


def _parse_csv(text: str) -> list[ImportLine]:
    rows: list[ImportLine] = []
    reader = csv.reader(io.StringIO(text))
    name_index = 0
    mbid_index = 1
    header_seen = False
    for cells in reader:
        line = reader.line_num
        raw = ",".join(cells).strip()
        if not raw:
            continue
        stripped = [cell.strip() for cell in cells]
        if not header_seen and any(cell.lower() in ("name", "mbid") for cell in stripped):
            header_seen = True
            lowered = [cell.lower() for cell in stripped]
            if "name" in lowered:
                name_index = lowered.index("name")
            mbid_index = lowered.index("mbid") if "mbid" in lowered else -1
            continue
        header_seen = True
        if len(stripped) > 2:
            rows.append(
                ImportLine(
                    line=line,
                    raw=raw,
                    name=stripped[0] if stripped else "",
                    mbid=None,
                    error="too_many_columns",
                )
            )
            continue
        name = stripped[name_index] if name_index < len(stripped) else ""
        mbid_text = stripped[mbid_index] if 0 <= mbid_index < len(stripped) else ""
        row = _line(raw, line=line, name=name, mbid_text=mbid_text)
        if row is not None:
            rows.append(row)
    return _bounded(rows)


def parse_import_text(text: str, format: str) -> list[ImportLine]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("import text is empty")
    if len(text) > MAX_IMPORT_CHARS:
        raise ValueError(f"import exceeds {MAX_IMPORT_CHARS} characters")
    if format == "text":
        return _parse_text(text)
    if format == "csv":
        return _parse_csv(text)
    raise ValueError("format must be text or csv")
