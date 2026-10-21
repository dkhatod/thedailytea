#!/usr/bin/env python3
"""Generate the bundled font metric tables the composer measures text with.

The composer must know how many lines a block needs *before* a browser draws
it (docs/composer-design.md §11). Browser measurement depends on platform
fonts, so the numbers are generated once, committed, and read at compose time.

Input is the WOFF file `@fontsource` already ships to the frontend, so the
closed typeface set costs no new dependency and no new licence.

Usage:
    uv run python scripts/gen_font_metrics.py

Output: backend/app/composition/metrics/<family>-<weight>[-<style>].json

Widths are stored in thousandths of an em (integers), so all measurement is
integer arithmetic and the same on every host.
"""

from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "frontend" / "node_modules" / "@fontsource"
OUT = ROOT / "backend" / "app" / "composition" / "metrics"

# The closed set we measure. Display faces are added when a slice sets body
# type in them; today only the body and UI faces carry running text. The
# brief rail body prints italic, so the body face ships its italic cut too
# (frontend/src/routes/layout.css already imports the 400-italic webfont).
FACES = [
    ("source-serif-4", 400, "normal"),
    ("source-serif-4", 400, "italic"),
    ("source-serif-4", 700, "normal"),
    ("inter", 400, "normal"),
]


def _tables(data: bytes) -> dict[str, bytes]:
    """Decompress the WOFF table directory into a tag -> bytes map."""
    if data[:4] != b"wOFF":
        raise ValueError("not a WOFF file")
    (num_tables,) = struct.unpack(">H", data[12:14])
    tables: dict[str, bytes] = {}
    for i in range(num_tables):
        base = 44 + i * 20
        tag, offset, comp_len, orig_len, _ = struct.unpack(">4sIIII", data[base : base + 20])
        body = data[offset : offset + comp_len]
        tables[tag.decode("latin-1")] = zlib.decompress(body) if comp_len < orig_len else body
    return tables


def _cmap_subtable(cmap: bytes) -> tuple[int, bytes]:
    """Pick the best character map: format 12 first, then format 4."""
    _, num = struct.unpack(">HH", cmap[:4])
    candidates: list[tuple[int, int, int]] = []
    for i in range(num):
        _platform, _encoding, offset = struct.unpack(">HHI", cmap[4 + i * 8 : 12 + i * 8])
        fmt = struct.unpack(">H", cmap[offset : offset + 2])[0]
        # Prefer Unicode full repertoire, then BMP.
        rank = 0 if (fmt == 12 and _platform in (0, 3)) else 1 if fmt == 4 else 9
        candidates.append((rank, fmt, offset))
    rank, fmt, offset = min(candidates)
    if rank == 9:
        raise ValueError("no usable cmap subtable")
    return fmt, cmap[offset:]


def _map_format_12(table: bytes) -> dict[int, int]:
    (num_groups,) = struct.unpack(">I", table[12:16])
    mapping: dict[int, int] = {}
    for i in range(num_groups):
        start, end, gid = struct.unpack(">III", table[16 + i * 12 : 28 + i * 12])
        for cp in range(start, end + 1):
            mapping[cp] = gid + (cp - start)
    return mapping


def _map_format_4(table: bytes) -> dict[int, int]:
    seg_x2 = struct.unpack(">H", table[6:8])[0]
    segs = seg_x2 // 2
    ends_at = 14
    starts_at = ends_at + seg_x2 + 2
    deltas_at = starts_at + seg_x2
    ranges_at = deltas_at + seg_x2

    ends = struct.unpack(f">{segs}H", table[ends_at : ends_at + seg_x2])
    starts = struct.unpack(f">{segs}H", table[starts_at : starts_at + seg_x2])
    deltas = struct.unpack(f">{segs}h", table[deltas_at : deltas_at + seg_x2])
    offsets = struct.unpack(f">{segs}H", table[ranges_at : ranges_at + seg_x2])

    mapping: dict[int, int] = {}
    for i in range(segs):
        if starts[i] == 0xFFFF:
            continue
        for cp in range(starts[i], ends[i] + 1):
            if offsets[i] == 0:
                gid = (cp + deltas[i]) & 0xFFFF
            else:
                addr = ranges_at + i * 2 + offsets[i] + 2 * (cp - starts[i])
                (raw,) = struct.unpack(">H", table[addr : addr + 2])
                gid = (raw + deltas[i]) & 0xFFFF if raw else 0
            if gid:
                mapping[cp] = gid
    return mapping


def _widths(woff: Path) -> tuple[int, dict[int, int]]:
    tables = _tables(woff.read_bytes())
    units_per_em = struct.unpack(">H", tables["head"][18:20])[0]
    num_hmetrics = struct.unpack(">H", tables["hhea"][34:36])[0]
    hmtx = tables["hmtx"]
    advances = [struct.unpack(">H", hmtx[i * 4 : i * 4 + 2])[0] for i in range(num_hmetrics)]
    fmt, sub = _cmap_subtable(tables["cmap"])
    cmap = _map_format_12(sub) if fmt == 12 else _map_format_4(sub)

    widths: dict[int, int] = {}
    for cp, gid in cmap.items():
        if cp < 0x20 or cp == 0x7F:
            continue
        raw = advances[gid] if gid < num_hmetrics else advances[-1]
        # Thousandths of an em, rounded once, so measurement stays integer.
        widths[cp] = round(raw * 1000 / units_per_em)
    return units_per_em, widths


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    wrote = 0
    for family, weight, style in FACES:
        woff = FONTS / family / "files" / f"{family}-latin-{weight}-{style}.woff"
        if not woff.exists():
            print(f"missing {woff}", file=sys.stderr)
            return 1
        units_per_em, widths = _widths(woff)
        payload = {
            "family": family,
            "weight": weight,
            "style": style,
            "units_per_em": units_per_em,
            "source": woff.name,
            "counting": "widths are thousandths of an em",
            "widths": {str(cp): w for cp, w in sorted(widths.items())},
        }
        name = f"{family}-{weight}" if style == "normal" else f"{family}-{weight}-{style}"
        target = OUT / f"{name}.json"
        target.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
        print(f"{target.relative_to(ROOT)}: {len(widths)} codepoints")
        wrote += 1
    print(f"wrote {wrote} metric tables")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
