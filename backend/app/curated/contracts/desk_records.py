"""Typed desk records: the section vocabulary an art director edits as style.

One row in `styles/magazine/desks.json` says which typed facts a desk claims, how it
prints and where it sits. The editor resolves one claim and emits one structured
reason. A bad row is refused here with the file, key, allowed set and a fix; no prose
rule and no expression language are part of the contract.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Literal, Self

from pydantic import Field, model_validator

from .block_language import Primitive
from .common import CODE, CuratedModel, Reason
from .form_route import FACT_PATHS, ROW_PATHS, FormPredicate

DESK_FILE = "styles/magazine/desks.json"
FORMAT_IDS = ("feature", "briefing", "agenda", "watch_grid", "digest")
#: The rule that claimed an item, one code per rung of ADR-0100 §2's ladder. `desk.shape` and
#: `desk.topic` are the two rungs that needed a typed fact to exist before they could print
#: (ADR-0134 §1.1-§1.2): the shape a source declares, and the topic word it states.
CLAIM_CODES = (
    "desk.kind",
    "desk.length",
    "desk.shape",
    "desk.topic",
    "desk.claim",
    "desk.fallback",
)


#: The page shapes a format's items print in. A new format picks one; it never branches.
BODY_SHAPES = ("program", "rows")


class FormatSpec(CuratedModel):
    """One printed form: the blocks, the words and the cost it uses.

    A field here replaces a branch the composer used to take on the format's name: the
    body shape, the module block, whether the rows group under a head and what the head
    says. A new format is a row, never a new `if`.
    """

    row_block: str = Field(min_length=1)
    group_block: str | None = None
    detail_key: str = Field(min_length=1)
    costs_minutes: bool = False
    rows_across: int = Field(default=2, ge=1)
    printed_minutes: bool = False
    #: The page the format's items print on: the shared row composer, or the programme slate.
    body_shape: str = Field(default="rows")
    #: The block that opens a department with its dominant piece, and its narrow-frame form.
    module_block: str = Field(default="second-module")
    module_block_narrow: str = Field(default="second-module-narrow")
    #: A typed fact path the rows group under, with the words its head prints. Absent means
    #: the rows keep the order the plan already gave them.
    group_by: str | None = None
    group_label: str | None = None
    group_label_none: str | None = None
    #: Whether a group's head states how many rows it holds.
    group_count: bool = True
    #: How far a listing reaches, in days from the edition's own day. A format that states it
    #: prints its desk's claimed items as a listing of its own: the items whose group fact falls
    #: from the edition's day to this many days after it, in that fact's own clock, and no other.
    #: An item outside the window stays in More, where the reader still meets it. Absent, the
    #: format prints no listing and its items reach the paper only as rundown rows.
    listing_days: int | None = Field(default=None, ge=1)
    #: How far past the window the material may be asked for. The editor cannot know how much
    #: room the page will have, so it offers the dated rows between the window and this reach and
    #: the pour prints whole days of them into the room the last page leaves (ADR-0121: the
    #: material offers, the layout asks). Absent, the window is the whole listing.
    listing_reach_days: int | None = Field(default=None, ge=1)
    #: Whether the desk prints every item it claims, as rows, in the order `rank_by` states (a
    #: typed fact, larger first). A wire's story is a headline and its outlets: it earns no
    #: reading minutes, so the rundown cap that keeps 24 rows for the whole paper by reading
    #: weight would send all of it to More. The page asks how many it can hold.
    prints_all: bool = False
    rank_by: str | None = None
    #: Where the desk's row ids land in the plan: its briefs (a briefing) or its rows. The
    #: form states it, so a desk's name never chooses which list its items are read from.
    list_form: Literal["briefs", "rows"] = "rows"


class WallSpec(CuratedModel):
    """A wall of screens sized by one fact: the procedure's whole vocabulary, as data.

    One procedure draws every wall (`flow/wall.py`); a desk states what sizes its screens, the
    narrowest a screen may print, the mullion between two, and the furniture a cell carries.
    A moodboard sizes by colour, an anime desk by episodes, a video desk by running time.
    """

    #: The typed fact whose value sizes a screen, larger is bigger. Never a field name in code.
    weight: str = Field(min_length=1)
    #: The narrowest a screen may print on each frame, in px: an item under it leaves the wall.
    floor_px: dict[str, int] = Field(default_factory=lambda: {"a4": 160, "phone": 120})
    #: The gap between two screens, in px: a wall's mullion.
    mullion_px: int = Field(default=3, ge=0, le=24)
    #: What a cell carries: a broadcast lower-third, its title alone, or nothing.
    caption: Literal["lower_third", "title_only", "none"] = "lower_third"
    #: Whether the running time prints in the screen's corner.
    timecode: bool = True
    #: The most a screen may draw of its still's own pixels (1.0 today: no upscale).
    max_factor: float = Field(default=1.0, ge=0.5, le=4.0)
    #: The room the crop envelope keeps around a trusted subject, as a share of the frame.
    #: The envelope is the smallest box a still must survive in; a wider margin makes the
    #: pictures demand squarer cells, so the same wall assigns them differently (the parameter).
    envelope_margin: float = Field(default=0.12, ge=0.0, le=0.5)
    #: How far a cell's shape may differ from its picture's envelope before the picture prints
    #: whole on a mat instead (1.0 = the envelope's own shape only).
    envelope_tolerance: float = Field(default=1.6, ge=1.0, le=3.0)
    #: How a picture earns the feature print: its measured sharpness and its desk rank.
    sharpness_weight: float = Field(default=0.6, ge=0.0, le=1.0)
    rank_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    #: The word a lower-third prints over a channel's number: `CH 03 · NAME`.
    channel_word: str = "CH {number:02d} · {name}"
    #: The type rows a screen's words set in (a token row's name, never a face in code): the
    #: caption's title, its channel, its corner timecode, and the wall's running head.
    title_type: str = "screen-title"
    meta_type: str = "screen-meta"
    timecode_type: str = "screen-timecode"
    head_type: str = "wall-head"
    #: The pages the wall needs: a board of thirty screens states two, and the screens are dealt
    #: across them in the desk's own order. The desk's `page_cap` is the budget every one of
    #: them is counted against, so a form never prints more pages than its desk's row allows.
    pages: int = Field(default=1, ge=1, le=6)
    #: How small the least-watched screen may print beside the most-watched, as a share of the
    #: most-watched one's height. A wall of near-equal screens reads as a contact sheet; a
    #: floor near 0 lets a one-minute clip become a stamp.
    size_floor: float = Field(default=0.62, gt=0.1, le=1.0)
    #: The height of the short-clips strip under the wall: the screens the sheet had no room
    #: for, one frame each, so a clip under the floor still prints on the page.
    strip_px: int = Field(default=44, ge=24, le=120)
    #: The height of the words under each screen. A caption stands on the page's ground under
    #: its picture, never over the still: a thumbnail's own burned-in title is its art.
    caption_px: int = Field(default=52, ge=24, le=160)
    #: The share of a caption's measure a line may fill. The reader's face draws wider than the
    #: committed metrics (the same gap the film title hits), so a line fitted to 100 % runs
    #: past its box; the share keeps every caption inside its frame.
    caption_fit_share: float = Field(default=0.86, gt=0.4, le=1.0)


class FeatureSpec(CuratedModel):
    """A desk's first page as a feature presentation: a full-bleed still and a film title."""

    #: The form plane whose floors and cuts the page reads (a token id, not a desk).
    plane: str = Field(min_length=1)
    #: The type rows the page sets its words in (a token row's name, never a face in code): the
    #: film title, the on-screen time as a display, and the channel line under it.
    title_type: str = Field(default="film-title")
    osd_type: str = Field(default="film-osd")
    meta_type: str = Field(default="film-meta")
    #: The kicker above the title, from the style's words.
    kicker: str = "feature.kicker"
    #: The channel as a screen states it: `CH 03 · NAME`.
    channel_word: str = "CH {number:02d} · {name}"
    #: The share of the measure a film title may fill. The reader's face draws wider than the
    #: committed metrics measure (a cut states advances, a woff2 states outlines), so a title
    #: fitted to 100 % clips at the right edge; the share keeps it inside its box.
    title_fit_share: float = Field(default=0.70, gt=0.5, le=1.0)
    #: The smallest a film title may set, and the most lines it may take. Below the floor the
    #: page sets the display smaller than a display reads, so the floor is the style's own.
    title_floor_px: int = Field(default=44, ge=24, le=96)
    title_max_lines: int = Field(default=4, ge=1, le=6)
    #: The tape strip's share of the page's height, at its foot.
    strip_share: float = Field(default=0.26, gt=0.0, le=0.5)
    #: The most the framed card may take of the measure, so the title stays the one dominant.
    card_max_share: float = Field(default=0.72, gt=0.2, le=1.0)
    #: A type-led page prints its still across the sheet, trim to trim at its own shape (a cinema
    #: card), when the title can still hold its whole phrase at its floor in the room left. Off
    #: keeps the framed card of `card_max_share`; the refusal states `feature.card_bleed_refused`.
    card_trim_bleed: bool = False
    #: The house density a rendition is offered at (CSS px per source px). None reads the style.
    density: float | None = Field(default=None, ge=1.0, le=4.0)
    #: The rest of the tape, as one strip: how many frames and how wide each prints.
    strip_frames: int = Field(default=8, ge=0, le=16)
    strip_fraction: float = Field(default=0.32, gt=0.0, le=0.6)
    #: The plane's own floor for the strip's frames, and its mullion.
    strip_floor_px: dict[str, int] = Field(default_factory=lambda: {"a4": 120, "phone": 96})


class PlatePart(CuratedModel):
    """One measured box of a plate, and the style primitives it pours: FD1's own definition.

    `box` is the page-space rectangle per frame — `{"a4": [74, 104, 646, 14], "phone": ...}` —
    which is exactly the shape `evidence/foundation/showcases/atelier.json` states, so the
    owner's atelier comp becomes a style row without being redrawn. `primitives` are
    `contracts/block_language.py::Primitive` rows: the whole drawing vocabulary (`clip`,
    `filter`, `stroke_only`, `writing_mode`, `z`, `transform`), so a designer writes the page
    the way every other block is written.
    """

    box: dict[str, tuple[int, int, int, int]] = Field(min_length=1)
    primitives: tuple[Primitive, ...] = Field(min_length=1)


class PlateSpec(CuratedModel):
    """A page drawn from boxes of style primitives: the page a designer writes.

    The plate pours each part at its frame's own box through the composer's own functions
    (`flow/block_layout.render_primitives` + `flow/composition_effects.compile_effects`), so a
    page a designer wrote prints as the desk's page and no engine line names it. This is the
    half the atelier lacked: FD1's definition printed only from the lane tool
    `scripts/showcase_png.py`.
    """

    #: The page's boxes and their primitives, in drawing order.
    parts: tuple[PlatePart, ...] = Field(min_length=1)
    #: Which of the desk's items lends the plate its words (the desk's own order).
    item_index: int = Field(default=0, ge=0)


class RoomTier(CuratedModel):
    """One scale of a room: how large its words set when the lead is this broad (ADR-0121).

    A quiet night and a busy night are different forms, not one form with fewer rows: a lead two
    newsrooms filed sets its headline huge and prints a summary under every row, a lead fourteen
    filed sets it smaller and lists thirteen more. The tier is chosen by the lead's weight, and
    the plan states it (`room.tier`) with the parameter that chose it.
    """

    name: str = Field(pattern=CODE)
    #: The lead's weight at which this tier begins (inclusive). The last tier states 0.
    min_weight: int = Field(ge=0)
    #: Type rows (token names, never a face in code): the lead's headline and each row's title.
    headline_type: str = Field(min_length=1)
    row_type: str = Field(min_length=1)
    #: Whether a row prints its summary and its outlets line. A busy night has no room for them.
    row_summary: bool = False
    row_meta: bool = False
    #: A type row that sets the lead's breadth as a monument: one numeral at display scale with
    #: one tall tick per newsroom beside it. None keeps the small gauge (a quiet night's headline
    #: is the poster; a numeral would shout over it).
    numeral_type: str | None = None


class PhotoSpec(CuratedModel):
    """When a room's ground may be a photograph, and how it is treated (DK0554 M3).

    A picture takes the sheet only when it passes every gate: not refused, wide enough for the
    sheet (`min_density` pixels per printed pixel), a subject read with confidence when one was
    read (no focus stated: the centre, and the reason says so), and, after
    the duotone and the scrim, every text keeping `floor` contrast. A night that passes none
    keeps the topic's word, and the plan says which gate refused.
    """

    min_density: float = Field(default=1.2, gt=0.0, le=4.0)
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    #: The duotone: shadows are the stock, highlights are the stock stepped toward the accent.
    light_share: float = Field(default=0.45, ge=0.0, le=1.0)
    #: Which of the Look's inks the highlights step toward: its accent, or its chalk (neutral).
    light_ink: Literal["accent", "chalk"] = "accent"
    #: The veil: the stock laid over the picture, strip by strip. `scrim_open` where no text
    #: stands; where text stands, the thinnest veil (raised by `scrim_step`, up to `scrim_max`)
    #: that keeps `floor` for small type and `floor_large` for type of `large_px` and up.
    scrim_open: float = Field(default=0.2, ge=0.0, le=1.0)
    scrim_max: float = Field(default=0.9, ge=0.0, le=1.0)
    scrim_step: float = Field(default=0.05, gt=0.0, le=0.2)
    floor: float = Field(default=4.5, ge=3.0, le=21.0)
    floor_large: float = Field(default=3.0, ge=3.0, le=21.0)
    large_px: float = Field(default=24.0, ge=12.0, le=200.0)
    #: How many strips the veil is cut in, and how fast it thins away from a text strip.
    strips: int = Field(default=24, ge=4, le=64)
    falloff: float = Field(default=0.06, ge=0.0, le=0.5)
    #: A measured picture flatter than this is refused (`flat`); an unmeasured one passes.
    min_contrast: float = Field(default=0.1, ge=0.0, le=1.0)


class RoomSpec(CuratedModel):
    """A followed topic as a room: a headline, a counted gauge, ranked rows and a dated axis.

    One procedure draws every room (`flow/topic_room.py`); a desk states which fact ranks a story,
    the tiers a night's breadth can take, the type rows its words set in, and the ground its
    sheet stands on. Breadth ranks and sizes the tier; it never headlines (a fact that ranks is
    not a fact that headlines), so the gauge and the outlets line are small by design.
    """

    #: `room` is the opening sheet; `ledger` is its books: the stories the desk's earlier pages
    #: did not seat, ranked on, at the largest tier whose list fits the page.
    mode: Literal["room", "ledger"] = "room"
    #: The ink the sheet prints on: the desk's Look, or the paper's daylight.
    ink: Literal["look", "paper"] = "look"
    #: The typed fact that ranks the stories and picks the tier (larger first): a count.
    weight: str = Field(default="facts.coverage.count", min_length=1)
    #: The tiers, widest first. The last states `min_weight` 0, so every night has one.
    tiers: tuple[RoomTier, ...] = Field(min_length=1)
    #: Type rows for the running head, the small labels, the summary and the outlets line.
    head_type: str = "room-head"
    label_type: str = "room-label"
    summary_type: str = "room-summary"
    meta_type: str = "room-meta"
    ground_type: str = "room-ground"
    #: The gauge: one tick per newsroom, its width, the air between two, and its height.
    tick_px: int = Field(default=3, ge=1, le=12)
    tick_gap_px: int = Field(default=4, ge=1, le=12)
    gauge_px: int = Field(default=20, ge=6, le=48)
    #: The monument (a tier's `numeral_type`): the ticks stand as tall as the numeral's ink,
    #: each `monument_bar_share` of its pitch wide; the air between numeral and ticks; and the
    #: narrowest pitch a tick may have (a numeral that leaves less is dropped, and says so).
    monument_bar_share: float = Field(default=0.45, ge=0.1, le=0.9)
    monument_gap_px: int = Field(default=28, ge=0, le=120)
    monument_min_pitch_px: int = Field(default=6, ge=2, le=80)
    #: The widest a tick's pitch may grow: a few newsrooms stay ticks beside the numeral instead
    #: of stretching into slabs across the sheet.
    monument_max_pitch_px: int = Field(default=24, ge=4, le=80)
    #: The arrangements the monument may take, most preferred first; the first that fits prints
    #: and is stated. `beside`: ticks stand right of the numeral. `stacked`: the numeral, then
    #: a row of ticks `monument_stack_px` tall across the measure (a narrow frame's answer).
    monument_arrangements: tuple[Literal["beside", "stacked"], ...] = Field(
        default=("beside", "stacked"), min_length=1
    )
    monument_stack_px: int = Field(default=36, ge=8, le=120)
    #: The rows: how many a room keeps at least before it gives anything else up.
    min_rows: int = Field(default=3, ge=1)
    #: The dated axis: whether the room asks for one, how few stories justify it and its height.
    axis: bool = True
    axis_min_items: int = Field(default=3, ge=2)
    axis_px: int = Field(default=84, ge=40, le=200)
    #: The ground: the topic's word set across the sheet, faint. `none` leaves the stock bare.
    ground: Literal["word", "none"] = "word"
    #: A photograph may take the ground when it passes the gates; none states the word only.
    photo: PhotoSpec | None = None
    ground_opacity: float = Field(default=0.05, ge=0.0, le=0.3)
    #: The most of the word's ink that text may cover. Above it the word steps down in size
    #: (`ground_steps`, each a share of the last) to find a clear band; no band, no word.
    ground_max_cover: float = Field(default=0.12, ge=0.0, le=1.0)
    ground_steps: tuple[float, ...] = (1.0, 0.8, 0.64, 0.5)
    #: The air between blocks, in px.
    gap_px: int = Field(default=26, ge=4, le=80)

    @model_validator(mode="after")
    def _tiers_cover_every_night(self) -> Self:
        """One rule: tiers run widest first and the last one begins at 0 (a ledger's run by fit)."""
        weights = [one.min_weight for one in self.tiers]
        if self.mode == "room" and (weights != sorted(weights, reverse=True) or weights[-1] != 0):
            raise ValueError("room tiers run widest first and the last states min_weight 0")
        return self


class DeskComposition(CuratedModel):
    """One candidate page composition a desk states (ADR-0114: a count band holds several forms).

    The desk's page is a candidate, not a branch: the row states what the composition needs from
    the night (typed fact predicates, and a count band), which procedure draws it, how many pages
    it asks for, and how much the desk prefers it. `flow/desk_compositions.py` picks one and
    states why; `flow/desk_forms.py` gives it the pages the desk's `page_cap` pays for.
    """

    #: The id the plan, the colophon and the critic state for this composition.
    name: str = Field(pattern=CODE)
    #: Which page procedure draws it: the row that names the spec below.
    form: Literal["feature", "wall", "plate", "room"]
    #: The pages it asks for, counted against the desk's `page_cap`.
    pages: int = Field(default=1, ge=1, le=6)
    #: ADR-0114 needs: typed facts the night must hold for this composition to print.
    needs: tuple[FormPredicate, ...] = ()
    #: The count band's own edges, in the desk's items (ADR-0114 §3: a form holds a range).
    min_items: int = Field(default=1, ge=1)
    max_items: int | None = Field(default=None, ge=1)
    #: Among the candidates whose needs hold, the highest prints (ADR-0114 §2).
    preference: int = 0
    feature: FeatureSpec | None = None
    wall: WallSpec | None = None
    plate: PlateSpec | None = None
    room: RoomSpec | None = None

    def spec(self) -> FeatureSpec | WallSpec | PlateSpec | RoomSpec | None:
        """The drawing row this composition states: the one its `form` names."""
        return {
            "feature": self.feature,
            "wall": self.wall,
            "plate": self.plate,
            "room": self.room,
        }[self.form]

    @model_validator(mode="after")
    def _states_its_own_spec(self) -> Self:
        """A composition states the drawing row its `form` names, and only that one."""
        stated = {
            "feature": self.feature,
            "wall": self.wall,
            "plate": self.plate,
            "room": self.room,
        }
        if stated[self.form] is None:
            raise ValueError(f"a `{self.form}` composition must state `{self.form}`")
        extra = sorted(
            name for name, row in stated.items() if name != self.form and row is not None
        )
        if extra:
            raise ValueError(
                f"a `{self.form}` composition states another form's row too: {', '.join(extra)}"
            )
        if self.max_items is not None and self.max_items < self.min_items:
            raise ValueError("a composition's max_items is smaller than its min_items")
        return self


class DeskRecordError(ValueError):
    """A style row that cannot be honoured; the message is for the designer."""

    def __init__(self, *, key: str, problem: str, allowed: Collection[str], fix: str) -> None:
        self.key = key
        self.problem = problem
        self.allowed = tuple(allowed)
        self.fix = fix
        choices = ", ".join(str(one) for one in self.allowed) or "none"
        super().__init__(f"{DESK_FILE}: {key}: {problem}. Allowed: {choices}. Fix: {fix}")


class DeskRecord(CuratedModel):
    """One section a paper prints, with an ordered set of claim predicates."""

    id: str = Field(pattern=CODE)
    name: str = Field(min_length=1)
    claim: tuple[FormPredicate, ...] = ()
    parent: str | None = None
    format: str = Field(min_length=1)
    position: int = Field(ge=1)
    templates: tuple[str, ...] = ()
    arrangements: tuple[str, ...] = ()
    #: The pages one of this desk's reading pieces may print, counted on the print frame — the
    #: style's first frame, the one the edition counts its pages on (ruling D128/D131). None
    #: states no cap: a long read keeps its length. The composer cuts the body at the last of
    #: the editor's legal endings that lands inside the cap, never mid-paragraph, and the
    #: reading floor wins where the two disagree (`flow.compose_settle`). It is also the budget
    #: the desk's **stated forms** draw on (`flow.desk_forms`): a desk that states a feature page
    #: and a wall prints two pages when it states two, and one page plus a stated refusal
    #: otherwise. One number, so a designer tunes the desk and the paper's page count follows.
    page_cap: int | None = Field(default=None, ge=1)
    form_routes: tuple[str, ...] = ()
    #: Opt-in: the paper leaves this desk out until the reader states a room for it
    #: (`Edition.desk_rooms`, ADR-0100). An unasked opt-in desk claims nothing and takes no
    #: share, so its items fall to an open desk (ruling D131). A desk with no row is never
    #: opt-in, and the fallback desk is always open.
    hidden: bool = False
    #: A desk that is empty today is not named on the "quiet today" line. For a room the reader
    #: did not ask for by name (a wire topic): eight empty topic rooms would bury the line.
    mute_when_quiet: bool = False
    length_min_minutes: int | None = Field(default=None, ge=1)
    priority: int = 0
    fallback: bool = False
    #: The desk's character, as its own row (ADR-0088 amendment 35): the stock its pages
    #: print on, the Look whose palette they take, the section id they state, whether its
    #: remainder continues as a numbered list, and the form plane that list's floors and
    #: cuts are read from. A new section states these five values; no compose line names it.
    stock: bool = False
    #: Whether the stories a page form had no room for print on the desk's stock too. `None`
    #: follows `stock`; `False` turns the ledger to the paper's own daylight after the form.
    rows_stock: bool | None = None
    look: str | None = None
    section: str | None = None
    continuation: bool = False
    plane: str | None = None
    #: The form this desk's remainder prints in (ADR-0114's rung): a numbered list (the
    #: default), the photographer's proof sheet (`film`, D137), or a wall sized by a fact
    #: (`wall`, D154). A form row, never a branch that names the desk.
    form: Literal["list", "film", "wall"] = "list"
    #: A desk whose first page is a feature presentation: the strongest video full bleed.
    #: The one-candidate shorthand for a single `compositions` row (ADR-0114's rule for
    #: `RungSpec.form`): a style that states `compositions` reads those instead.
    feature: FeatureSpec | None = None
    #: A desk whose pages are a wall of screens sized by one fact. The shorthand's second row.
    wall: WallSpec | None = None
    #: Every candidate page composition the desk may print, in the row's own order. The night's
    #: measured offers choose one (`flow/desk_compositions.py`), and the paper states the choice
    #: and every refusal. A row that states none falls back to `feature`/`wall` above.
    compositions: tuple[DeskComposition, ...] = ()

    def claim_reason(
        self, desk: str, kind: str, *, rung: str = "desk.kind", **extra: str | int
    ) -> Reason:
        """The one structured reason this record owes when it claims an item.

        `rung` is the ladder step that fired, and the reason names it (ADR-0100 §2): a kind claim
        says `desk.kind`, a shape claim `desk.shape`, a topic claim `desk.topic`. A record that
        states one code for every rung cannot tell a reader which rule claimed the item.
        """
        params: dict[str, str | int] = {"kind": kind, "desk": desk, **extra}
        if self.parent is not None:
            params["parent"] = self.parent
        return Reason(kind="desk", code=rung, params=params)


def validate_formats(rows: Mapping[str, FormatSpec]) -> None:
    """Refuse a formats map without the form names every existing plan can print."""
    for run, spec in rows.items():
        if spec.body_shape not in BODY_SHAPES:
            raise DeskRecordError(
                key=f"formats[{run!r}].body_shape",
                problem=f"body shape {spec.body_shape!r} is not a page shape",
                allowed=BODY_SHAPES,
                fix="Name a body shape, or add its drawing with the others.",
            )
        if spec.group_by is not None and spec.group_by not in ROW_PATHS:
            raise DeskRecordError(
                key=f"formats[{run!r}].group_by",
                problem=f"unknown fact path {spec.group_by!r}",
                allowed=sorted(ROW_PATHS),
                fix="Name a typed fact path the rows may group under.",
            )
    missing = sorted(set(FORMAT_IDS) - set(rows))
    if missing:
        raise DeskRecordError(
            key="formats",
            problem=f"missing format rows: {', '.join(missing)}",
            allowed=FORMAT_IDS,
            fix="State a row for each format the paper can print.",
        )


def validate_format_words(formats: Collection[str], labels: Mapping[str, str]) -> None:
    """Every format names a words.json key; style owns no English sentence here."""
    for key in sorted(formats):
        if key not in labels:
            raise DeskRecordError(
                key=f"formats[{key!r}].detail_key",
                problem=f"no word row for {key!r}",
                allowed=sorted(labels),
                fix=(
                    "State this sentence in words.json, or point detail_key "
                    "at an existing word key."
                ),
            )


def _check_compositions(row: DeskRecord, key: str) -> None:
    """A desk's candidate compositions are unique by name and name a typed fact path.

    The row itself refuses a composition that does not state the drawing row its `form` names
    (`DeskComposition._states_its_own_spec`); this checks the things only the whole desk can
    know — two candidates with one name would make the plan's reason ambiguous, and a need on
    an untyped path would be a question nothing can answer.
    """
    seen: set[str] = set()
    for one in row.compositions:
        if one.name in seen:
            raise DeskRecordError(
                key=f"{key}.compositions",
                problem=f"composition name {one.name!r} is used twice",
                allowed=sorted(seen),
                fix="Give each candidate composition a unique name.",
            )
        seen.add(one.name)
        for predicate in one.needs:
            if predicate.path not in ROW_PATHS:
                raise DeskRecordError(
                    key=f"{key}.compositions[{one.name!r}].needs.path",
                    problem=f"unknown fact path {predicate.path!r}",
                    allowed=sorted(ROW_PATHS),
                    fix=(
                        "Name a typed fact path the material offers, or add the facet to the "
                        "typed facts contract."
                    ),
                )


def validate_desk_records(
    rows: Collection[DeskRecord],
    *,
    formats: Collection[str],
    routes: Collection[str],
) -> None:
    """Refuse a document no editor could honour, naming the bad row and its fix."""
    seen: set[str] = set()
    positions: dict[int, str] = {}
    fallbacks: list[str] = []
    ids = {row.id for row in rows}
    for row in rows:
        key = f"desks[{row.id!r}]"
        if row.id in seen:
            raise DeskRecordError(
                key=key,
                problem=f"section id {row.id!r} is used twice",
                allowed=sorted(seen),
                fix="Give each section a unique id.",
            )
        seen.add(row.id)
        if row.position in positions:
            raise DeskRecordError(
                key=f"{key}.position",
                problem=f"position {row.position} is also used by {positions[row.position]!r}",
                allowed=[str(one) for one in sorted(positions)],
                fix="Give each section a unique position.",
            )
        positions[row.position] = row.id
        if row.format not in formats:
            raise DeskRecordError(
                key=f"{key}.format",
                problem=f"format {row.format!r} is not a style format",
                allowed=sorted(formats),
                fix="Name a format in the style's formats map, or add that format row.",
            )
        for predicate in row.claim:
            if predicate.path not in FACT_PATHS:
                raise DeskRecordError(
                    key=f"{key}.claim.path",
                    problem=f"unknown fact path {predicate.path!r}",
                    allowed=sorted(FACT_PATHS),
                    fix="Name a typed fact path, or add the facet to the typed facts contract.",
                )
        for route_id in row.form_routes:
            if route_id not in routes:
                raise DeskRecordError(
                    key=f"{key}.form_routes",
                    problem=f"unknown route id {route_id!r}",
                    allowed=sorted(routes),
                    fix="Name a route in forms.json, or add that route row.",
                )
        _check_compositions(row, key)
        if row.parent is not None and row.parent not in ids:
            raise DeskRecordError(
                key=f"{key}.parent",
                problem=f"unknown parent {row.parent!r}",
                allowed=sorted(ids),
                fix="Name a section id, or leave parent empty for a top-level section.",
            )
        if row.fallback:
            fallbacks.append(row.id)
        elif not row.claim:
            raise DeskRecordError(
                key=f"{key}.claim",
                problem="the section names no claim and is not the fallback",
                allowed=["a typed claim", "fallback: true"],
                fix="State a claim on a typed fact, or mark this section as the fallback.",
            )
    if len(fallbacks) != 1:
        raise DeskRecordError(
            key="desks",
            problem=f"the paper must have exactly one fallback section (found {fallbacks})",
            allowed=["one section with fallback: true"],
            fix="Mark one section, usually More, as the fallback.",
        )
