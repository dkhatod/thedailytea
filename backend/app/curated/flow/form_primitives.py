"""Measured parts for the routed watch form: typed text, pictures and ground."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import cache
from typing import Any, cast

from app.curated.contracts.common import Box
from app.curated.contracts.facts import Entry, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import FactPath, RouteSelection
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_provenance import source_digest
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.style import Style
from app.curated.typeset.lines import balance_lines, break_lines
from app.curated.typeset.table import load_cut

from .pick_and_crop import whole_fit_scale
from .picture_width import negotiated

#: The display cut tracks tighter than the composer's default (r7's -0.7px).
DISPLAY_TRACKING = -0.7
#: The masthead tracks tighter still (r7's -1px).
MAST_TRACKING = -1.0
PAPER_NAME = "paper.name"


def _value(path: FactPath | None, entry: Entry) -> object:
    """Resolve one allowlisted entry fact; absence stays absence."""
    if path is None or not path.startswith("entry."):
        return None
    return getattr(entry, path.partition(".")[2], None)


def _label(style: Style, code: str) -> str | None:
    """A reader word from the style's form tokens, never a built-in sentence."""
    for token in style.tokens.form.root.values():
        if code in token.labels:
            return token.labels[code]
    return None


def _groups(route: RouteSelection, entries: Sequence[Entry]) -> list[tuple[str, list[Entry]]]:
    """One band per canonical franchise, in the editor's stated order."""
    by_id = {entry.entry_id: entry for entry in entries}
    for entry in entries:
        if entry.series_id:
            # A band is keyed by its franchise; the editor's stated ids may name
            # its episodes instead. Both must resolve to the same one band.
            by_id.setdefault(entry.series_id, entry)
    out: list[tuple[str, list[Entry]]] = []
    known: set[str] = set()
    for key, ids in route.franchise_bands:
        rows = [by_id[item_id] for item_id in ids if item_id in by_id]
        if rows:
            out.append((key, rows))
            known.update(entry.series_id or entry.entry_id for entry in rows)
    for entry in entries:
        key = entry.series_id or entry.entry_id
        if key not in known:
            out.append((key, [entry]))
            known.add(key)
    return out


def band_height(rows: Sequence[Entry], floors: Mapping[str, int], *, narrow: bool = False) -> int:
    """The band's height from the style's batch-size rows, never a Python threshold.

    A one-episode band is one banner at its own aspect: 794 by 400 of 1900 on A4
    and 390 by 400 of 1900 on phone, so the page ends with the credit, not a field.
    """
    count = max((entry.batch.count if entry.batch else 1) for entry in rows)
    tiers = sorted(
        (int(key[6:-3]), int(value), key)
        for key, value in floors.items()
        if key.startswith("batch_") and key.endswith("_px") and key[6:-3].isdigit()
    )
    _size, px, key = max(
        ((size, value, name) for size, value, name in tiers if size <= count),
        default=(0, int(floors.get("band", 160)), "band_px"),
    )
    base = key.removesuffix("_px")
    if narrow and f"{base}_phone" in floors:
        return int(floors[f"{base}_phone"])
    return px


def _floors(direction: FormDirection, route: RouteSelection) -> dict[str, int]:
    """The plane token owns art geometry; the rung owns band and title floors."""
    return {
        **{key: int(value) for key, value in route.floor_px.items()},
        **{key: int(value) for key, value in direction.plane.floor_px.items()},
    }


@cache
def _cut(cut: str):
    """The measured cut, read once: the same advances the reader's font draws."""
    return load_cut(cut)


def _width(text: str, cut: str, size: float, tracking: float = 0.0) -> int:
    """Drawn width of one line, from the shipped font's own advances."""
    face = _cut(cut)
    return round(sum(face.advance(char) for char in text) * size / face.upem + tracking * len(text))


def _lines(
    text: str,
    width_px: int,
    size_px: int,
    cut: str,
    tracking: float = 0.0,
    limit: int | None = None,
    ellipsis: bool = False,
    balanced: bool = False,
) -> list[TextLine]:
    """Break on the font's metrics, never on a guessed character share.

    A `limit` that cuts the text ends the last line on "…" when `ellipsis` is set, so a cut
    never reads as the author's own full stop (GAP-60: the other callers still cut silently).
    """
    lines = (
        balance_lines(text, _cut(cut), size_px, width_px, tracking_px=tracking)
        if balanced
        else break_lines(text, _cut(cut), size_px, width_px, tracking_px=tracking)
    )
    cut_here = limit is not None and len(lines) > limit
    if limit is not None:
        lines = lines[:limit]
    out = [TextLine(text=line.text, width_px=min(width_px, round(line.width_px))) for line in lines]
    if ellipsis and cut_here and out:
        words = out[-1].text.rstrip().split(" ")
        while len(words) > 1 and _width(" ".join(words) + "…", cut, size_px, tracking) > width_px:
            words.pop()
        shown = " ".join(words).rstrip(",;:. ") + "…"
        out[-1] = TextLine(
            text=shown, width_px=min(width_px, _width(shown, cut, size_px, tracking))
        )
    return out


def _meta(rows: Sequence[Entry], *, studio: bool = False, style: Style | None = None) -> str:
    """One band line from the typed batch, with the style's own words."""
    first = rows[0]
    labels = style.labels if style is not None else {}
    batch = next((entry.batch for entry in rows if entry.batch is not None), None)
    episodes = sorted(entry.episode for entry in rows if entry.episode is not None)
    single = batch is None or batch.count == 1
    word = labels.get("watch.episode.one" if single else "watch.episode.range")
    label = (
        word.format(episode=batch.last if batch else episodes[0])
        if single and word and (batch or episodes)
        else word.format(first=batch.first, last=batch.last, count=batch.count)
        if batch and word
        else ""
    )
    at = batch.aired_to if batch and batch.aired_to else first.airs_at
    when_word = labels.get("watch.when")
    when = (
        when_word.format(
            weekday=at.strftime("%a"),
            day=at.day,
            month=at.strftime("%b"),
            hour=at.hour,
            minute=at.minute,
        )
        if at is not None and when_word
        else ""
    )
    parts = [label, when]
    if studio and first.studio:
        parts.append(first.studio)
    join = labels.get("watch.meta.join", " \u00b7 ")
    return join.join(part for part in parts if part)


def _native(rows: Sequence[Entry]) -> str | None:
    """The source's own title in its own language, never a translation."""
    return rows[0].titles.native or None


def _desk(
    rows: Sequence[Entry],
    total: int,
    *,
    route: RouteSelection | None = None,
    style: Style | None = None,
    episodes: int | None = None,
) -> str:
    """The dept line counts shows and aired episodes from the typed batches.

    `episodes` is the whole desk's count when the caller knows it (a page states the
    paper's true figures, never only its own rows').
    """
    if episodes is None:
        episodes = sum(
            entry.batch.count if entry.batch is not None else 1
            for entry in rows
            if entry.episode is not None
        )
    label = style.labels.get(route.desk_label) if route and route.desk_label and style else None
    if label:
        words = style.labels if style is not None else {}
        return label.format(
            total=total,
            shows=total,
            episodes=episodes,
            show_word=words.get(
                "watch.desk.show.one" if total == 1 else "watch.desk.show.many", ""
            ),
            episode_word=words.get(
                "watch.desk.episode.one" if episodes == 1 else "watch.desk.episode.many", ""
            ),
        )
    return ""  # a line without a style word prints nothing


def _credit(style: Style) -> str:
    """The page's art credit: what the pictures are and where they came from, never the maker.

    The studio the record states prints once, under the show's own title
    (`diptych.credit`); a credit that stands under a second name made the Anime page say
    "OLM" three times (the owner's rule, 1 Dec: one name prints once).
    """
    return style.labels.get("watch.credit.art", "")


def _nested(rows: Sequence[Entry], *, style: Style | None = None) -> str | None:
    if len(rows) < 2:
        return None
    rest = sorted(entry.episode for entry in rows[1:] if entry.episode is not None)
    if not rest:
        return None
    word = (style.labels if style is not None else {}).get("watch.nested")
    return word.format(episode=rest[-1]) if word else f"+ Shorts: Ep {rest[-1]:02d}"


def _kicker(direction: FormDirection, style: Style, _rows: Sequence[Entry]) -> str | None:
    code = direction.kicker.code
    for token in style.tokens.form.root.values():
        if code in token.labels:
            return token.labels[code]
    return None


def line_px_for(role: str, size: float) -> float:
    """The line box a text primitive draws for this role, one owner for box and placement."""
    return size + 4 if role in ("title", "masthead") else size + 2


def _text(
    role: str,
    text: str,
    *,
    x: int,
    y: int,
    w: int,
    h: int,
    size: float,
    cut: str,
    tone: str = "chalk",
    slot: str | None = None,
    franchise: str | None = None,
    group: str | None = None,
    caps: bool = False,
    lines: list[TextLine] | None = None,
    src: str | None = None,
    tracking: float | None = None,
    align: str = "left",
) -> Primitive:
    return Primitive(
        type="text",
        role=cast(Any, role),
        x_px=max(0, int(x)),
        y_px=max(0, int(y)),
        w_px=max(1, int(w)),
        h_px=max(1, int(h)),
        cut=cut,
        size_px=size,
        line_px=line_px_for(role, size),
        caps=caps,
        lines=(
            lines
            if lines is not None
            else [TextLine(text=text, width_px=min(w, _width(text, cut, size, tracking or 0)))]
        ),
        src=src,
        tracking_px=tracking,
        align=cast(Any, align),
        tone=cast(Any, tone),
        slot=slot,  # type: ignore[arg-type]
        franchise_id=franchise or None,
        group_id=group,
    )


def _picture(
    entry: Entry,
    picture: Picture,
    *,
    x: int,
    y: int,
    w: int,
    h: int,
    role: str,
    slot: str,
    franchise: str,
    group: str,
    fit: str = "cover",
    treatment: str = "none",
    density: float = 1.0,
) -> Primitive:
    """One picture a form places, with the rectangle a whole-fit picture prints in."""
    measured = picture
    picture = negotiated(picture, Box(int(x), int(y), int(w), int(h)), density=density)
    scale = stated(
        (of(picture).capacity.px_w, of(picture).capacity.px_h),
        (int(w), int(h)),
        fit=fit,  # type: ignore[arg-type]
        role="ground" if role == "ground" else "detail",
        treatment=treatment,  # type: ignore[arg-type]
    )
    box, scale = whole_fit_scale(picture, Box(int(x), int(y), int(w), int(h)), scale)
    x, y, w, h = box.x, box.y, box.w, box.h
    return Primitive(
        type="picture",
        role=cast(Any, role),
        x_px=max(0, x),
        y_px=max(0, y),
        w_px=max(1, w),
        h_px=max(1, h),
        src=picture.url,
        alt=picture.label or entry.series or "",
        credit=picture.credit,
        picture_digest=source_digest(picture.url, measured),
        picture_scale=scale,
        picture_item_id=entry.entry_id,
        slot=slot,  # type: ignore[arg-type]
        franchise_id=franchise or None,
        group_id=group,
    )
