"""The modified Playfair Display and UnifrakturMaguntia subsets carry Tea names, not OFL RFNs."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "frontend" / "static" / "fonts"
SUBSET = FONTS / "subset"
CSS = ROOT / "frontend" / "src" / "lib" / "fonts" / "fonts.css"
SRC = ROOT / "frontend" / "src"

TARGETS = {
    "playfair-display": {
        "licence": "OFL-playfairdisplay.txt",
        "family": "TDT Playfair",
        "postscript": "TDTPlayfair",
        "copyright": "Playfair Display Project Authors",
    },
    "unifrakturmaguntia": {
        "licence": "OFL-unifrakturmaguntia.txt",
        "family": "TDT Maguntia",
        "postscript": "TDTMaguntia",
        "copyright": "j. 'mach' wust",
    },
}

NAME_IDS = {1, 3, 4, 6, 16, 17, 18, 21, 22}

METRICS = {
    "playfair-display/400-italic-core.woff2": (
        "f9f4ad31179efe43cca5ff420e8715f8e4cbba8fbdf58d9c13f31569ed748a05"
    ),
    "playfair-display/400-italic-ext-latin1.woff2": (
        "24d97576678a79af984fbf1f498cbf0aae552765aa2c72e5f21530400677a950"
    ),
    "playfair-display/400-italic-ext-latina.woff2": (
        "fe7c3c26f033030837976a5f9d58c63bc56c651c1a75cbcd22c0f801dbe945de"
    ),
    "playfair-display/400-normal-core.woff2": (
        "20580d8c15c706df72026b16dc4abc9aab92accf1349b15b9e3016feddac8389"
    ),
    "playfair-display/400-normal-ext-latin1.woff2": (
        "e028282adf9526876fefe9d12c557e89b34a1bdcb6dd19f9aff3dbec27ca610a"
    ),
    "playfair-display/400-normal-ext-latina.woff2": (
        "f1b495436fe47d45ca5672ef1953eb7bb52b8543df30b2d7ddfc7f5cc02dd84c"
    ),
    "playfair-display/600-normal-core.woff2": (
        "d745b429a2613bc78771b5f4ea1a412720d2b38006502822a874dab07d4783a3"
    ),
    "playfair-display/600-normal-ext-latin1.woff2": (
        "526691796defd46ac348450b691d320667a1ee2dfc795ef82ac87ef72332f110"
    ),
    "playfair-display/600-normal-ext-latina.woff2": (
        "ecf1353e0178f316ef6bd3437c4a3bd8f17937053af37539acd59decebea5ea9"
    ),
    "playfair-display/700-normal-core.woff2": (
        "8b483084e2962e8dd19e1e27a60e25a32b0e16fa951ab8bd2c59bd1a91cbb1a2"
    ),
    "playfair-display/700-normal-ext-latin1.woff2": (
        "4ac7925179447f5d6e994e9070eb58d9f742195ab92fd7aac5da9922f5dda832"
    ),
    "playfair-display/700-normal-ext-latina.woff2": (
        "bee1e5ea3b90f0e715c6145630efce3f3f6891774873c2b9e36e2944fc7e7add"
    ),
    "playfair-display/800-normal-core.woff2": (
        "6f3019e749b9c507845d57fdb758c8930424145bffbaf702a3e6ebbe32dddcc6"
    ),
    "playfair-display/800-normal-ext-latin1.woff2": (
        "b010c0ae8eeddfa3f39c9e3453474975a9ced0fabb4cdad87a18d9a502acb807"
    ),
    "playfair-display/800-normal-ext-latina.woff2": (
        "42985932d704c186fb7be725f142d7e0e762b34a07aaed7752a03e1e3024a8b1"
    ),
    "playfair-display/900-normal-core.woff2": (
        "0f61c99b11f208054603b9245f046ccf6a6f0ef32f39ea71a3bc07fe42119b1b"
    ),
    "playfair-display/900-normal-ext-latin1.woff2": (
        "86145c836a58c7b3ed70e7caf0be43c2bd16fae16c4137084d84ce32a3d252a9"
    ),
    "playfair-display/900-normal-ext-latina.woff2": (
        "377e8075fcc067bdf56bbeed04d3e769ee35e32d5d4527c97a1ad38a0ed1858c"
    ),
    "unifrakturmaguntia/400-normal-core.woff2": (
        "21166db26b705c36b56a36d424a883c03084c00b23831c53034eae8cc7034df9"
    ),
    "unifrakturmaguntia/400-normal-ext-latin1.woff2": (
        "770f17807a1375561e45c1f40f6265d5c6643c61369b4f1638c9382d45546e79"
    ),
}


def _reserved_names(licence: str) -> list[str]:
    return re.findall(r'with Reserved Font Name[s]?\s+["\']?([^"\'\n.]+)', licence, re.IGNORECASE)


def _font_rules() -> list[tuple[str, str]]:
    return re.findall(
        r"@font-face\s*\{.*?font-family:\s*'([^']+)'.*?src:\s*url\('([^']+)'\)",
        CSS.read_text(),
        re.DOTALL,
    )


def _metrics_digest(path: Path) -> str:
    font = TTFont(path)
    digest = hashlib.sha256()
    for tag in sorted(set(font.keys()) - {"GlyphOrder", "name", "head"}):
        digest.update(tag.encode())
        digest.update(font.getTableData(tag))
    head = font["head"]
    fields = (
        "unitsPerEm",
        "xMin",
        "yMin",
        "xMax",
        "yMax",
        "macStyle",
        "indexToLocFormat",
        "flags",
        "lowestRecPPEM",
    )
    for field in fields:
        digest.update(f"{field}={getattr(head, field)};".encode())
    return digest.hexdigest()


def test_modified_subset_name_tables_drop_reserved_font_names() -> None:
    for slug, expected in TARGETS.items():
        licence = (FONTS / "licenses" / expected["licence"]).read_text()
        reserved = _reserved_names(licence)
        assert reserved, f"{expected['licence']} declares no reserved font name"
        paths = sorted((SUBSET / slug).glob("*.woff2"))
        assert paths, f"no subset fonts under {slug}"
        for path in paths:
            font = TTFont(path)
            for record in font["name"].names:
                value = record.toUnicode()
                if record.nameID in NAME_IDS:
                    for rfn in reserved:
                        assert rfn.casefold() not in value.casefold(), (
                            f"{path.name} nameID {record.nameID} still uses RFN {rfn!r}: {value!r}"
                        )
                assert value, f"{path.name} nameID {record.nameID} is empty"
            family = font["name"].getDebugName(1) or ""
            typographic_family = font["name"].getDebugName(16) or family
            postscript = font["name"].getDebugName(6)
            full = font["name"].getDebugName(4)
            unique = font["name"].getDebugName(3)
            assert family.startswith(expected["family"]), (path.name, family)
            assert typographic_family == expected["family"], (path.name, typographic_family)
            assert full and full.startswith(expected["family"]), (path.name, full)
            assert postscript and postscript.startswith(expected["postscript"]), (
                path.name,
                postscript,
            )
            assert " " not in postscript, (path.name, postscript)
            assert unique and (expected["family"] in unique or expected["postscript"] in unique), (
                path.name,
                unique,
            )
            copyright_notice = font["name"].getDebugName(0) or ""
            assert "Reserved Font Name" in copyright_notice, (path.name, copyright_notice)
            assert expected["copyright"] in copyright_notice, (path.name, copyright_notice)
            licence_url = font["name"].getDebugName(14) or ""
            assert "scripts.sil.org/OFL" in licence_url, (path.name, licence_url)


def test_subset_metrics_and_outlines_are_unchanged() -> None:
    for relative, expected in METRICS.items():
        assert _metrics_digest(SUBSET / relative) == expected, relative


def test_style_and_font_references_resolve_to_the_renamed_subsets() -> None:
    rules = _font_rules()
    static = ROOT / "frontend" / "static"
    for _family, url in rules:
        assert (static / url.lstrip("/")).is_file(), url
    declared = {url: family for family, url in rules}
    for slug, expected in TARGETS.items():
        paths = {f"/fonts/subset/{slug}/{path.name}" for path in (SUBSET / slug).glob("*.woff2")}
        assert paths <= set(declared), f"fonts.css misses {sorted(paths - set(declared))}"
        for url in paths:
            assert declared[url] == expected["family"], (url, declared[url])
            name = TTFont(static / url.lstrip("/"))["name"]
            assert (name.getDebugName(16) or name.getDebugName(1)) == expected["family"]
    for path in SRC.rglob("*"):
        if path.is_file() and path.suffix in {".svelte", ".css", ".ts", ".html"}:
            text = path.read_text()
            for expected in TARGETS.values():
                licence = (FONTS / "licenses" / expected["licence"]).read_text()
                for rfn in _reserved_names(licence):
                    assert rfn not in text, f"{path.relative_to(ROOT)} still names {rfn!r}"
