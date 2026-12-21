"""The edition's own Mincho: a kanji title is one hand, never a seam of two.

`docs/art-direction.md` §8 and the poster study (`evidence/foundations/EXIT-F1.md`) state the
rule: a Japanese title is set in one Mincho. The kana cut the movement ships draws の and は;
it cannot draw 君 or 名, so the platform's own face draws them beside it and the seam is
visible at 100 %. The answer is per edition, decided in D14: at compose time the movement's
Mincho is cut to exactly the glyphs of that edition's native titles, on top of the kana the
base cut already draws. A title with no kanji cuts nothing.

The face adds glyphs; it replaces nothing. `base` names the shipped cut it extends, one
generation of the same file, so a reader stacks the edition's face first and the base behind
it: the same design either way, which is what "one hand" means.

Refusals:

- `native.no_face`: the scope states no native cut, so there is nothing to extend.
- `native.no_source`: the cut states no source file, so no edition's face can be struck.
- `native.source_missing`: the source the row names is not in `typeset/sources/`.
- `native.glyph_missing`: the source cannot draw a character of a title. A refusal, never a
  silent second hand; a future rarer source (or a second movement's face) is data.
"""

from __future__ import annotations

import base64
import hashlib
from collections.abc import Iterable
from io import BytesIO
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.faces import HOUSE_SCOPE, FaceError, face_cut
from app.curated.contracts.page_plan import NativeFace
from app.curated.contracts.style import Style

from . import glyph_coverage

#: The build inputs a face is struck from, beside the module that reads them. A source is
#: not served: it is the parent file of the cut that ships (`faces.json` `source`).
SOURCES = Path(__file__).resolve().parent / "sources"

#: Every codepoint the shipped kana cut already draws, so the edition's face adds the rest.
KANA = glyph_coverage.codepoints("kana")


def _refuse(code: str, params: dict[str, JsonScalar], body: str) -> FaceError:
    """A refusal whose message starts with its code, so a compose log carries the reason."""
    return FaceError(Reason(kind="faces", code=code, params=params), f"{code}: {body}")


def extra_glyphs(titles: Iterable[str | None]) -> str:
    """The characters the kana cut cannot draw, in code-point order: what this face adds."""
    seen = {char for title in titles if title for char in title if ord(char) not in KANA}
    return "".join(sorted(seen))


def _hash(glyphs: str) -> str:
    """The glyph set's hash: the cache key, stable across title order and editions."""
    return hashlib.sha256(glyphs.encode("utf-8")).hexdigest()[:12]


def _subset(source: TTFont, codepoints: Iterable[int]) -> bytes:
    """One woff2 holding exactly the given codepoints of the source face."""
    options = Options(
        notdef_outline=True,
        recalc_timestamp=False,
        # The face is a title's: keep the outlines and advances, drop nothing the reader
        # draws. Hints and names are kept whole so a kanji is drawn as its designer cut it.
        hinting=True,
    )
    subsetter = Subsetter(options=options)
    subsetter.populate(unicodes=list(codepoints))
    subsetter.subset(source)
    # A face is content-addressed: the same glyphs must yield the same bytes, so the file
    # carries no compile timestamp (`TTFont.recalcTimestamp` stamps `head.modified`).
    source.recalcTimestamp = False
    buffer = BytesIO()
    source.flavor = "woff2"
    source.save(buffer)
    return buffer.getvalue()


def native_face(
    style: Style, titles: Iterable[str | None], scope: str = HOUSE_SCOPE
) -> NativeFace | None:
    """The cut to this edition's native titles, or `None` when every title is kana.

    `scope` is the movement whose `native` role the titles print in: the face extends that
    cut. A style that ships no native cut for the scope, or a title character its source
    cannot draw, is refused with a structured reason.
    """
    glyphs = extra_glyphs(titles)
    if not glyphs:
        return None
    base = face_cut(style.faces, "native", scope)
    if base is None:
        raise _refuse(
            "native.no_face",
            {"scope": scope},
            f"styles/magazine/faces.json: faces.roles.{scope}.native names no cut, so a "
            f"kanji title has no Mincho to extend; Fix: give the movement a native face, "
            f"or print the title in its stated display script.",
        )
    row = style.fonts[base]
    if not row.source:
        raise _refuse(
            "native.no_source",
            {"cut": base},
            f"styles/magazine/faces.json: fonts.{base} names no source; Fix: state the "
            f"file the cut is struck from, under typeset/sources/.",
        )
    source = SOURCES / row.source
    if not source.exists():
        raise _refuse(
            "native.source_missing",
            {"cut": base, "source": row.source},
            f"typeset/sources/{row.source} is missing; Fix: restore the source the "
            f"`{base}` cut is struck from.",
        )
    face = TTFont(source)
    drawn = face.getBestCmap() or {}
    for char in glyphs:
        if ord(char) not in drawn:
            raise _refuse(
                "native.glyph_missing",
                {"glyph": char, "codepoint": f"U+{ord(char):04X}", "cut": base},
                f"the {row.typeface or base} source cannot draw {char!r} "
                f"(U+{ord(char):04X}); Fix: a source that draws it, or set the title in "
                f"the script the source states.",
            )
    data = _subset(face, (ord(char) for char in glyphs))
    digest = _hash(glyphs)
    return NativeFace(
        hash=digest,
        family=f"curated-native-{digest}",
        base=base,
        glyphs=glyphs,
        bytes=len(data),
        woff2_b64=base64.b64encode(data).decode("ascii"),
    )


__all__ = ["KANA", "SOURCES", "extra_glyphs", "native_face"]
