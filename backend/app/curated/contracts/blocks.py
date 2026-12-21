"""The body contract: the blocks a source wrote and the pictures in them.

An item's body is a list of blocks in the source's order (`BodyBlock`), and a
block may carry its own picture (`Picture`). Facts state what the page needs to
place a picture without decoding the file; ingest fills the measurements.

`ItemFacts` holds these; import the names from here when a module works on the
body itself (`docs/archive/curated-edition-implementation-plan-2026-11.md` §2.10, page kit §5a).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from .breaks import divider_block_problem
from .common import BlockKind, CuratedModel, HexColour
from .picture_facts import (
    ASPECT as ASPECT,
)
from .picture_facts import (
    MIN_PICTURE_PX,
    PictureCapacity,
    PictureFacts,
    PicturePalette,
    UnmeasuredReason,
    facts_for,
    of,
    shape_of,
    unmeasured,
)
from .picture_shape import PictureShape

#: What a picture is, which decides how far it may stretch (page kit §5a). The first six
#: are stated by a source or an adapter; the last three are measured at ingest from the
#: file and its own address, so the opener can refuse an avatar as a lead and a title card
#: can stay away from its own headline. `None` is a picture whose facts cannot say: never
#: guessed into `photograph`.
PictureKind = Literal[
    "photograph",
    "key art",
    "video still",
    "sleeve",
    "screenshot",
    "illustration",
    "avatar_or_logo",
    "title_card",
    "animated",
]

#: The word a caption puts before its credit, as a closed set. A source that writes "Photo:" states
#: the medium; a copyright line states a right. The essay's rule reads `photo` and `photograph` as
#: a stated photograph, never as an inference from the pixels.
CreditLabel = Literal[
    "photo", "photograph", "image", "illustration", "video", "credit", "copyright"
]

#: The flat keys a payload or a hand-built fixture may still state. They are lifted into
#: `Picture.facts` once, at construction; the stored model has no second authority.
LEGACY_FACT_KEYS = (
    "aspect",
    "px_w",
    "px_h",
    "colour",
    "palette",
    "missing",
    "sharpness",
    "focus_x",
    "focus_y",
    "contrast",
    "ink",
    "flat",
    "edge",
    "shape",
)


def _legacy_capacity(values: dict[str, Any]) -> PictureCapacity:
    focus = (
        (values["focus_x"], values["focus_y"])
        if values.get("focus_x") is not None and values.get("focus_y") is not None
        else None
    )
    return PictureCapacity(
        px_w=values.get("px_w"),
        px_h=values.get("px_h"),
        aspect_label=values.get("aspect"),
        shape=values.get("shape"),
        focus=focus,
        sharpness=values.get("sharpness"),
        contrast=values.get("contrast"),
        ink=values.get("ink"),
        flat=values.get("flat"),
        edge=values.get("edge"),
    )


class Picture(CuratedModel):
    """A picture's identity and the one fact record measured from its own pixels.

    An item's lead picture states what it is and where it came from. Everything a layout
    needs to place it — pixels, shape, focus, tones, palette and the first refusal — lives in
    `facts`. The flat keys are accepted at the boundary so a stored payload or an older test
    fixture states the same fact once; they are not stored on the model.
    """

    kind: PictureKind | None = None
    url: str | None = None
    label: str | None = Field(default=None, description="The placeholder's own words.")
    credit: str | None = Field(
        default=None,
        description="The picture's stated credit. An alt never supplies one.",
    )
    caption: str | None = Field(
        default=None,
        description="The page's own words beside the picture, its credit removed (`GAP 10`).",
    )
    credit_label: CreditLabel | None = Field(
        default=None,
        description="The word the caption put before the credit: a stated medium, not a guess.",
    )
    facts: PictureFacts = Field(default_factory=unmeasured)

    @model_validator(mode="before")
    @classmethod
    def _lift_facts(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if "facts" in data:
            return data
        legacy = {key: data[key] for key in LEGACY_FACT_KEYS if key in data}
        if not legacy:
            return {**data, "facts": facts_for(url=data.get("url")).model_dump()}
        palette = legacy.get("palette")
        if isinstance(palette, dict):
            palette = PicturePalette.model_validate(palette)
        kept = {key: value for key, value in data.items() if key not in legacy}
        return {
            **kept,
            "facts": facts_for(
                url=data.get("url"),
                capacity=_legacy_capacity(legacy),
                palette=palette,
                colour=legacy.get("colour"),
                missing=bool(legacy.get("missing")),
            ).model_dump(),
        }

    def model_copy(self, *, update: Mapping[str, Any] | None = None, deep: bool = False) -> Picture:
        """Keep a copied picture's facts authoritative when a flat key is updated.

        A frozen model cannot recompute its facts on a plain field update. Test fixtures and
        stored payload copies use this boundary; product code writes a whole `PictureFacts`.
        """
        if not update:
            return super().model_copy(update=update, deep=deep)
        changed = set(update) & (set(LEGACY_FACT_KEYS) | {"url", "facts"})
        if not changed or "facts" in update:
            return super().model_copy(update=update, deep=deep)
        data: dict[str, Any] = {
            "kind": self.kind,
            "url": self.url,
            "label": self.label,
            "credit": self.credit,
            "caption": self.caption,
            "credit_label": self.credit_label,
            "facts": self.facts.model_dump(),
        }
        capacity = dict(data["facts"]["capacity"])
        for key, value in update.items():
            if key in LEGACY_FACT_KEYS:
                if key in ("px_w", "px_h", "sharpness", "contrast", "ink", "flat", "edge", "shape"):
                    capacity[key] = value
                elif key == "aspect":
                    capacity["aspect_label"] = value
                elif key in ("focus_x", "focus_y"):
                    focus = list(capacity.get("focus") or (None, None))
                    focus[0 if key == "focus_x" else 1] = value
                    capacity["focus"] = tuple(focus) if all(v is not None for v in focus) else None
                elif key == "missing":
                    data["missing"] = value
                elif key in ("palette", "colour"):
                    data["facts"][key] = value
            elif key in ("kind", "url", "label", "credit", "caption", "credit_label", "facts"):
                data[key] = value
        data["facts"]["capacity"] = capacity
        facts = PictureFacts.model_validate(data["facts"])
        prior = facts.affordance.refusal
        # A chrome refusal is stated by the JSON rules; every measured one is recomputed.
        chrome = prior if prior in ("author_image", "source_chrome") else None
        palette = facts.palette
        if isinstance(palette, dict):
            palette = PicturePalette.model_validate(palette)
        stated = facts_for(
            url=data.get("url"),
            capacity=PictureCapacity.model_validate(capacity),
            palette=palette,
            colour=facts.colour,
            missing=bool(update.get("missing", prior == "missing_file")),
            refusal=chrome,
        )
        return Picture.model_validate(
            {
                **{
                    key: data[key]
                    for key in ("kind", "url", "label", "credit", "caption", "credit_label")
                },
                "facts": stated.model_dump(),
            }
        )

    @property
    def aspect(self) -> str | None:
        return self.facts.capacity.aspect_label

    @property
    def px_w(self) -> int | None:
        return self.facts.capacity.px_w

    @property
    def px_h(self) -> int | None:
        return self.facts.capacity.px_h

    @property
    def colour(self) -> HexColour | None:
        return self.facts.colour

    @property
    def palette(self) -> PicturePalette | None:
        return self.facts.palette

    @property
    def missing(self) -> bool:
        return self.facts.affordance.refusal == "missing_file"

    @property
    def sharpness(self) -> float | None:
        return self.facts.capacity.sharpness

    @property
    def focus_x(self) -> float | None:
        return self.facts.capacity.focus[0] if self.facts.capacity.focus else None

    @property
    def focus_y(self) -> float | None:
        return self.facts.capacity.focus[1] if self.facts.capacity.focus else None

    @property
    def contrast(self) -> float | None:
        return self.facts.capacity.contrast

    @property
    def ink(self) -> float | None:
        return self.facts.capacity.ink

    @property
    def flat(self) -> float | None:
        return self.facts.capacity.flat

    @property
    def edge(self) -> float | None:
        return self.facts.capacity.edge

    @property
    def shape(self) -> PictureShape:
        return shape_of(self.facts.capacity)

    @property
    def min_px(self) -> int:
        """The body floor is the one a stored picture states; a card uses its own rule."""
        return MIN_PICTURE_PX


class BodyPicture(CuratedModel):
    """One picture in a story's body, with the words a page prints beside it.

    The record reads the picture's own facts (`of(picture)`); it states no second measurement.
    A body picture that repeats the lead or an earlier copy, and a refused one, is not here:
    the body's own edits state that, so one rule decides what prints (`docs/picture-facts.md`).
    """

    picture: Picture
    caption: str | None = Field(
        default=None, description="The figure's words with the credit removed."
    )
    credit: str | None = Field(
        default=None, description="The credit the caption states, without its label."
    )
    credit_label: CreditLabel | None = Field(
        default=None,
        description="The word the caption put before the credit: a stated medium, not a guess.",
    )
    position: int = Field(ge=0, description="The picture block's index in the story body.")
    dedupe_key: str = Field(
        min_length=1,
        description="One photograph's identity, without its size token (a CDN's two sizes agree).",
    )

    @property
    def unmeasured_reason(self) -> UnmeasuredReason | None:
        """Why the picture states no pixels: a cost decision, a read already spent, or absence."""
        return of(self.picture).affordance.unmeasured_reason


class TableRow(CuratedModel):
    """One grid row of a table block: its cells, and whether it is a band.

    A band row carries one cell, drawn full-width; every other row carries
    the table's width in cells (ragged rows padded with "" at parse).
    """

    cells: list[str]
    band: bool = False


class BodyBlock(CuratedModel):
    """One block of a source's body, in the source's order.

    A quote keeps its attribution. A heading keeps its level. A list keeps its
    items. A picture block keeps its own picture and, when the source wrote one,
    the figure's caption beside it.
    """

    kind: BlockKind
    text: str = ""
    by: str | None = Field(default=None, description="A quote's attribution.")
    level: int | None = Field(default=None, ge=1, le=6)
    items: list[str] = Field(default_factory=list)
    picture: Picture | None = None
    caption: str | None = Field(
        default=None,
        description="A figure's own words beside its picture, as the source wrote them.",
    )
    words: int | None = Field(
        default=None,
        ge=0,
        description="The block's own word count, so a preview is priced from facts.",
    )
    divider_copies: int | None = Field(default=None, ge=1, description="Marks collapsed into one.")
    header: list[str] = Field(default_factory=list, description="A table block's header cells.")
    rows: list[TableRow] = Field(default_factory=list, description="A table block's rows.")

    @model_validator(mode="after")
    def _holds_what_its_kind_needs(self) -> Self:
        """One rule: a block kind prints only with the fields that kind uses."""
        needs: dict[str, tuple[str, ...]] = {
            "paragraph": ("text",),
            "heading": ("text", "level"),
            "quote": ("text",),
            "list": ("items",),
            "image": ("picture",),
            "code": ("text",),
            "divider": (),
            "table": ("rows",),
        }
        for name in needs[self.kind]:
            if getattr(self, name) in (None, "", []):
                raise ValueError(f"a {self.kind} block needs `{name}`")
        if problem := divider_block_problem(self):
            raise ValueError(problem)
        if self.kind != "heading" and self.level is not None:
            raise ValueError("only a heading block carries a level")
        if self.kind != "list" and self.items:
            raise ValueError(f"only a list block carries items, not a {self.kind}")
        if self.kind != "quote" and self.by is not None:
            raise ValueError("only a quote block carries an attribution")
        if self.kind != "image" and self.kind != "table" and self.caption is not None:
            raise ValueError(f"only an image or table block carries a caption, not a {self.kind}")
        if self.kind != "table" and (self.header or self.rows):
            raise ValueError(f"only a table block carries header/rows, not a {self.kind}")
        if self.kind == "table" and self.text:
            raise ValueError("a table block carries its words in header/rows, not text")
        return self

    def word_texts(self) -> tuple[str, ...]:
        """Every reading word-string of this block, compound kinds included.

        The one traversal word counting uses: a future compound kind adds
        its payload here (and only here) and the counters follow.
        """
        texts: list[str] = []
        if self.text:
            texts.append(self.text)
        texts.extend(self.items)
        texts.extend(self.header)
        for row in self.rows:
            texts.extend(row.cells)
        if self.kind == "table" and self.caption:
            texts.append(self.caption)
        return tuple(text for text in texts if text)

    def extra_word_texts(self) -> tuple[str, ...]:
        """The compound payload beyond text/items, for `block_words`.

        A table's words live in header/rows/caption; counting them here,
        once, is what `breaks.block_words` adds to its text/items count.
        """
        texts = list(self.header)
        for row in self.rows:
            texts.extend(row.cells)
        if self.kind == "table" and self.caption:
            texts.append(self.caption)
        return tuple(text for text in texts if text)


def without_edge_dividers(blocks: Sequence[BodyBlock]) -> list[BodyBlock]:
    """One author break per run, and none where a body starts or ends.

    A break at the first or last block separates nothing: it is ornament at a column
    edge, not a section the author made. Consecutive pictures become one break.

    The rule belongs to the body, not to a layer: the facts keep a built body this way
    (`facts.body`), and a page that derives a body from facts — the page end's tail, a
    read's cut — keeps it the same way rather than resting on a second copy. `BodyBlock`
    lives here, and the flow may import the contracts and not the facts.
    """
    kept: list[BodyBlock] = []
    for block in blocks:
        if block.kind != "divider":
            kept.append(block)
            continue
        if not kept:
            continue
        if kept[-1].kind == "divider":
            previous = kept[-1]
            kept[-1] = previous.model_copy(
                update={
                    "divider_copies": (previous.divider_copies or 1) + (block.divider_copies or 1)
                }
            )
        else:
            kept.append(block)
    while kept and kept[-1].kind == "divider":
        kept.pop()
    return kept
