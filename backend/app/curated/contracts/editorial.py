"""The editorial plan: what the edition prints, in what order, and why.

The editor pass produces this. It knows no pixels (design §7.1). Everything a
composer needs to lay the edition out is here plus the style: the lead, the
features with their mode, the reading order, the pairings, the rundown groups,
the items still to come, and the extent.

The reader's choices are inputs, not facts (§2.10). A favourite is a relation
between a reader and a creator, so it lives here and never on an item.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .body_cut import BodyCut
from .common import SCHEMA_VERSION, CuratedModel, JsonScalar, Mode, Reason, SchemaVersion
from .form_grammar import FormDirection
from .form_route import RouteSelection
from .minutes import MIN_PRINTED_MINUTES as MIN_PRINTED_MINUTES
from .minutes import QUARTER_GLYPHS as QUARTER_GLYPHS

# Re-exported: eight modules and two test files read the paper's length words from here, and
# the arithmetic now lives in `minutes` (r11 merge: this file crossed its ceiling).
from .minutes import LedgerNumber as LedgerNumber
from .minutes import floor_quarter as floor_quarter
from .minutes import format_minutes as format_minutes
from .minutes import largest_remainder as largest_remainder
from .minutes import printed_minutes as printed_minutes
from .minutes import source_remainder as source_remainder
from .minutes import spelled_extent as spelled_extent
from .minutes import spelled_minutes as spelled_minutes
from .minutes import whole_minutes as whole_minutes

# Re-exported: the editor states the decision and flow reads the same model from the plan.
from .quote_display import QuoteDisplay as QuoteDisplay

#: The four reader choices (design §6). A change makes a new edition.
Time = Annotated[str, Field(pattern=r"^(short|medium|long)$")]
Lean = Annotated[str, Field(pattern=r"^(catch up|read)$")]
Articles = Annotated[str, Field(pattern=r"^(preview|auto|full)$")]
Medium = Annotated[str, Field(pattern=r"^(screen|print)$")]


class Preset(CuratedModel):
    """The named values of the four reader choices this edition was cut for."""

    time: Time
    lean: Lean
    articles: Articles
    medium: Medium


class Favourites(CuratedModel):
    """What the reader marked. Ids only: the composer may draw the mark, not read it."""

    creator_ids: list[str] = Field(default_factory=list)
    series_ids: list[str] = Field(default_factory=list)


class Inputs(CuratedModel):
    """Everything the reader and the pool contributed, so an edition can be re-cut."""

    preset: Preset
    favourites: Favourites = Field(default_factory=Favourites)
    reader_name: str = Field(min_length=1)
    facts_version: str = Field(
        min_length=1, description="Which facts the editor read, to prove a re-cut is possible."
    )


#: How many of a story's members print under its principal (ADR a10 §4).
ALSO_PRINT_LIMIT = 3


class AlsoLine(CuratedModel):
    """One other member of a story, printed under the principal (ADR a10 §4).

    The headline is the member's own words; the page sets it beside its source and its
    stated length. The reason is the one the grouper gave when it admitted the member,
    so a reader can check why the two reports stand together.
    """

    item_id: str = Field(min_length=1)
    headline: str = Field(min_length=1)
    source: str = Field(
        default="",
        description="The source's stated name or literal domain; empty when none is stated.",
    )
    length: str = Field(default="", description="The member's stated length or kind.")
    reason: Reason


class PullQuote(CuratedModel):
    """The article's own words the paper sets large, and where they stand (decision 23).

    The editor decides; the plan carries the decision; flow places it. The span is stated as
    a character range into the body block it came from, so the plan holds numbers and never
    the source's prose, and flow slices exactly the words the editor measured. `in_place`
    says the block itself IS the pull-quote (a 12-36 word `quote` block), so nothing repeats
    and flow inserts no second item.
    """

    block: int = Field(ge=0, description="The index of the body block the words come from.")
    begin: int = Field(ge=0, description="The character in that block's text the span opens on.")
    end: int = Field(ge=1, description="The character the span stops at, exclusive.")
    at_words: int = Field(ge=0, description="The article's body words that stand before it.")
    in_place: bool = False

    @model_validator(mode="after")
    def _span_is_a_span(self) -> Self:
        """A range that ends before it starts states no words."""
        if self.end <= self.begin:
            raise ValueError("a pull-quote's span ends after it begins")
        return self


#: The words a pull-quote sets in three to six lines at the page's own measure (am.11 §2d).
#: They live here, not in `facts.quotables`, because the editor chooses the span and flow
#: places it: one definition both layers may read (the flow never imports facts or the editor).
QUOTE_MIN_WORDS = 12
QUOTE_MAX_WORDS = 36

#: How many of one story's own quote blocks print as display quotes (owner ruling, 14 December
#: 2026): two large, the rest in the reading measure. The number is stated here once; a style
#: carries it as `quotes_displayed` so a paper may print one or three, and the editor falls back
#: to this value when it has no style to ask.
QUOTE_DISPLAY_SHOWN = 2


class TextRun(CuratedModel):
    """The longest run of consecutive printed full articles, and the words it sets.

    The editor measures it (decision 23's other wall) and the plan carries it as data, so
    flow's rest page can find the run's own items without importing the editor.
    """

    articles: int = Field(ge=0)
    words: int = Field(ge=0)
    first: str | None = None
    last: str | None = None
    ids: tuple[str, ...] = ()


class Feature(CuratedModel):
    """An item the edition gives room to, with at least one reason."""

    item_id: str = Field(min_length=1)
    mode: Mode
    weight: int = Field(ge=0, description="The selector's score, for ordering only.")
    reasons: list[Reason] = Field(min_length=1)
    also: list[AlsoLine] = Field(
        default_factory=list, description="Other members of this item's story, in print order."
    )
    also_more: int = Field(
        default=0,
        ge=0,
        description="Story members the page leaves for More; the ledger states the same count.",
    )

    pull: PullQuote | None = Field(
        default=None,
        description="The pull-quote the editor decided this article earned, if any.",
    )
    cut: BodyCut | None = Field(
        default=None, description="The one editor-owned body cut for a reading feature."
    )
    quotes: QuoteDisplay | None = Field(
        default=None,
        description=(
            "Which of the story's own quote blocks print large and which print in the measure "
            "(owner ruling, 14 December 2026). None when the body holds no quote block."
        ),
    )

    @property
    def paced(self) -> bool:
        """Whether the editor decided the paper paces this article from inside (decision 23).

        The decision is the plan's: the reason code says it, so flow reads data and never
        calls the editor. A feature without it prints exactly as the paper printed before.
        """
        return any(reason.code == "art.long_read" for reason in self.reasons)


class Pairing(CuratedModel):
    """Items printed as one line beside the feature they belong to (design §12.7).

    The editor decides a pairing. The composer only places it (§2.10), because a
    paired item leaves the rundown and the rundown's count depends on it.
    """

    feature_id: str = Field(min_length=1)
    heading_kind: Literal["creator", "kind_day"]
    item_ids: list[str] = Field(min_length=1)


class RundownGroup(CuratedModel):
    """One of the paper's sections, in the order the paper prints them.

    A section holds both the features the edition gives room to and the items left over that
    it lists in the rundown. `item_ids` is the rundown's half, in the order the rows print;
    `features` is the other half, which is the one fact the composer needs to say what
    section a page is in (the running head, page kit §2) and whose rundown rows a page that
    falls short may start (§7.4 step 6).
    """

    group_id: str = Field(min_length=1, description="`read`, `watch`, `listen` or `ahead`.")
    item_ids: list[str] = Field(default_factory=list)
    features: list[str] = Field(
        default_factory=list, description="The edition's features in this section, in order."
    )


class Extent(CuratedModel):
    """The edition's own size in minutes, split by how the minutes are spent.

    Reading minutes may be a quarter-minute: a printed brief costs what it prints.
    Watching and listening are stated whole minutes from the source.
    """

    read: float = Field(ge=0)
    watch: float = Field(ge=0)
    listen: float = Field(ge=0)


class RundownMore(CuratedModel):
    """One source's items the rundown did not list: a count, and the ids it counts.

    The owner's decision (plan §8.0, 16 November 2026): a rundown keeps the rows the
    paper can print — about two pages' worth — and then says, once per source, how many
    more it holds ("BBC News, 31 more"). Each row opens that source's items in the reader,
    so every item stays reachable and none is printed twice. `item_ids` is what makes that
    checkable: the plan names the items the count counts, and the partition rule below
    proves the whole pool is accounted for exactly once.
    """

    source_id: str = Field(min_length=1)
    source_name: str = Field(min_length=1, description="The name the row prints.")
    desk_id: str | None = Field(default=None, min_length=1)
    count: int = Field(ge=1, description="How many items this line stands for.")
    item_ids: list[str] = Field(
        default_factory=list, description="The known items the count counts."
    )
    capped_count: int = Field(default=0, ge=0, description="Versions excluded before facts.")


class Ledger(CuratedModel):
    """The single keyed source of every number the edition prints."""

    sitting: LedgerNumber = Field(
        default_factory=lambda: LedgerNumber(
            key="edition.sitting", value=0, unit="minutes", sitting_minutes=0
        )
    )
    words_per_minute: int = Field(ge=1, default=238)
    numbers: dict[str, LedgerNumber] = Field(default_factory=dict)

    def number(self, key: str) -> LedgerNumber:
        """The value a printed key reads, or a typed error for an unknown key."""
        if key == self.sitting.key:
            return self.sitting
        if key not in self.numbers:
            raise KeyError(f"the ledger has no number `{key}`")
        return self.numbers[key]

    def settle(self, printed_words: Mapping[str, int]) -> Ledger:
        """Price the words one frame printed, from the atoms up (amendment 12).

        Every item with a printed key is priced once at words / 238. The edition's
        figure floors the sum to a quarter ONCE; printing desks share those quarters
        by largest remainder, so the cover index always adds up to its own masthead.
        Unowned front words stay in the total but their non-printing atom never takes
        a quarter (scoped exception, OakNova 12:17). The remainder is
        the source's length less this printed cost. Keys that name no reading (the
        sitting, rooms, counts, watching and listening) keep their estimate.
        """
        values = dict(self.numbers)
        raw: dict[str, float] = {}
        for key, number in values.items():
            if not (key.startswith("item.") and key.endswith(".printed")) or ".cut." in key:
                continue
            item_id = key.removeprefix("item.").removesuffix(".printed")
            cost = printed_words.get(item_id, 0) / self.words_per_minute
            raw[item_id] = cost
            values[key] = number.model_copy(update={"value": cost})
            more = f"item.{item_id}.more"
            if more in values:
                source = values[f"item.{item_id}.source"].value
                values[more] = values[more].model_copy(
                    update={"value": source_remainder(source, cost)}
                )
        total = sum(raw.values())
        stated = floor_quarter(total)
        read = values.get("edition.read")
        if read is None:
            read = LedgerNumber(
                key="edition.read",
                value=0,
                unit="minutes",
                sitting_minutes=self.sitting.value,
            )
        values["edition.read"] = read.model_copy(update={"value": stated})
        more_total = sum(
            number.value
            for key, number in values.items()
            if key.startswith("item.") and key.endswith(".more")
        )
        edition_more = values.get("edition.more")
        if edition_more is None:
            edition_more = LedgerNumber(
                key="edition.more",
                value=0,
                unit="minutes",
                sitting_minutes=self.sitting.value,
                destination="reader view",
            )
        values["edition.more"] = edition_more.model_copy(update={"value": more_total})
        desks = {
            key.removeprefix("desk.").removesuffix(".printed"): number
            for key, number in values.items()
            if key.startswith("desk.") and key.endswith(".printed")
        }
        weights = {
            desk_id: sum(raw.get(item_id, 0.0) for item_id in number.item_ids)
            for desk_id, number in desks.items()
        }
        # Scoped exception (OakNova 12:17, amendment 12): `edition.front` prints no
        # index row, so it must never win a quarter. Its words still count in `total`
        # and therefore in the single floor; only the printing desk rows are allocated.
        # Craft1c's token reflow shifted the remainders enough for this unprinted atom
        # to take 0.25 min on live-desks and the index to sum a quarter short.
        shares = (
            largest_remainder(round(stated * 4), {desk_id: weights[desk_id] for desk_id in desks})
            if total > 0
            else {}
        )
        for desk_id, number in desks.items():
            values[f"desk.{desk_id}.printed"] = number.model_copy(
                update={"value": weights[desk_id]}
            )
            displayed = values.get(f"desk.{desk_id}.read")
            if displayed is not None:
                values[f"desk.{desk_id}.read"] = displayed.model_copy(
                    update={"value": shares.get(desk_id, 0) / 4}
                )
        front = values.get("edition.front")
        if front is None:
            front = LedgerNumber(
                key="edition.front",
                value=0,
                unit="minutes",
                sitting_minutes=self.sitting.value,
            )
        values["edition.front"] = front.model_copy(update={"value": 0})
        return self.model_copy(update={"numbers": values})

    @model_validator(mode="after")
    def _keys_name_their_values(self) -> Self:
        """A key is an address, never a second statement of the number."""
        if self.sitting.key != "edition.sitting":
            raise ValueError("the sitting's key is `edition.sitting`")
        for key, number in self.numbers.items():
            if number.key != key:
                raise ValueError(f"the ledger key `{key}` names a number keyed `{number.key}`")
        return self


class Counts(CuratedModel):
    """How many items print where. Computed by the editor, never typed by a hand."""

    features: int = Field(ge=0)
    rundown: int = Field(ge=0)


#: The paper's bold moves, in the order the edition states them (ADR-0088 amendment 11
#: §6e). A fifth move is one new value here, one row in `editor.direction.ART_ORDER` and one
#: EARN rule; nothing else forks (§8). Owner decision 23 is craft, not a move: a long
#: article's pacing is a per-item reason (`art.long_read`), so the four codes below stay four.
type ArtMoveCode = Literal["poster_cover", "day_accent", "breathing_page", "quote_spread"]


class ArtMove(CuratedModel):
    """One bold move, and the numbers its decision rested on (amendment 11 §1).

    A refusal is a decision: `on` is false and the reason states the test that failed, so a
    day that earns nothing says why it is quiet. `params` holds the measured values, never a
    mood word: a weight margin, a pixel width, a crop share, an item count, a word count.
    """

    code: ArtMoveCode
    on: bool
    params: dict[str, JsonScalar] = Field(default_factory=dict)
    reason: Reason


class ArtDirection(CuratedModel):
    """One edition's art direction: one decision per move, and the one print switch.

    The record is built once, by the editor, after the lead and before the plan is returned.
    Flow reads it; it never edits it. `print_safe` is the whole switch: when it is true every
    move is off, because §6e gives the paper one print switch and not four (amendment 11 §4).
    """

    moves: list[ArtMove] = Field(default_factory=list)
    print_safe: bool = Field(
        default=False, description="The one print switch: true states that every move is off."
    )
    #: The form-level extension of the same art authority (amendment 15). One
    #: record per selected route; flow reads these and never re-decides.
    forms: tuple[FormDirection, ...] = Field(default_factory=tuple)
    #: The route the editor selected from the style, with its own decisions.
    #: A day with no matching route leaves this empty and keeps today's paper.
    route: RouteSelection | None = None
    #: Every desk's selected route, the incumbent included, in the style's order. One record
    #: per desk, because a desk is a department: the paper prints the incumbent's form on its
    #: own pages and each desk composes and marks its own (D21, EXTENSIBILITY-GAPS G16/G17).
    #: A plan written before the field existed states only `route` and keeps one form.
    routes: tuple[RouteSelection, ...] = ()
    #: A shape the style routes but this day cannot seat: the limit reason that
    #: explains why the paper kept Story. Absent when no route applies at all.
    fallback: Reason | None = None

    @model_validator(mode="after")
    def _one_decision_per_code(self) -> Self:
        """At most one move of each kind, a rule the type enforces so no caller can break it."""
        codes = [move.code for move in self.moves]
        if len(codes) != len(set(codes)):
            raise ValueError("two moves state one code")
        return self


class DeskPlan(CuratedModel):
    """A desk's ordered ownership and references into the global plan."""

    desk_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    #: A style-validated format id: the style owns the vocabulary (design §14.8).
    format: str = Field(min_length=1)
    item_ids: list[str] = Field(default_factory=list)
    lead: str | None = None
    features: list[str] = Field(default_factory=list)
    briefs: list[str] = Field(default_factory=list)
    rows: list[str] = Field(default_factory=list)
    offers: list[str] = Field(
        default_factory=list,
        description=(
            "A listing's dated rows past its window and inside its reach, in time order. They "
            "are not planned rows: the pour prints whole days of them into the room a page "
            "leaves, and what it leaves stays in More."
        ),
    )
    usual_minutes: int = Field(ge=0)
    given_minutes: float = Field(
        ge=0, description="The minutes its items print, at the estimate's base preview."
    )
    reasons: list[Reason] = Field(min_length=1)
    empty: Literal["no_new_items", "no_room"] | None = None


class EditorialPlan(CuratedModel):
    """The top-level model of the editorial plan contract.

    A day with nothing to feature is a **rundown edition** (§8.0, the owner's decision of 16
    November): a cover and every item as a rundown row, no lead. `kind` states which plan this
    is, and the validator ties the two: only a rundown edition may have no lead and no features,
    and only an edition prints them.
    """

    schema_version: SchemaVersion
    edition_id: str = Field(min_length=1)
    date: date
    label: str = Field(
        default="",
        description=(
            "The day's own movement word, printed on the cover. Empty when the day states none: "
            "a preset is a reader setting, never the day's movement (design §13, D132)."
        ),
    )
    inputs: Inputs
    kind: Literal["edition", "rundown"] = Field(
        default="edition",
        description=(
            "Which plan this is: a featured edition, or a cover and a rundown of every item."
        ),
    )
    lead: str | None = Field(default=None, min_length=1)
    features: list[Feature] = Field(default_factory=list)
    order: list[str] = Field(
        default_factory=list,
        description="The reading order. The lead is not necessarily first.",
    )
    pairings: list[Pairing] = Field(default_factory=list)
    rundown: list[RundownGroup] = Field(default_factory=list)
    rundown_more: list[RundownMore] = Field(
        default_factory=list,
        description="One line per source for the items the rundown was too small to list.",
    )
    coming_up: list[str] = Field(default_factory=list)
    rundown_reasons: dict[str, Reason] = Field(
        default_factory=dict,
        description=(
            "Why a rundown row is a row: the fact the editor could not trust. Only the rows "
            "the editor held back state one (DK0395, ADR-0093)."
        ),
    )
    desks: list[DeskPlan] = Field(default_factory=list)
    desk_reasons: dict[str, Reason] = Field(default_factory=dict)
    extent: Extent
    counts: Counts
    #: The longest run of consecutive printed full articles, measured once by the editor.
    #: The plan carries it so flow's rest page reads it as data (the flow never imports the
    #: editor). A plan without a run states none.
    text_run: TextRun | None = None
    #: Built once by the editor after selection. A hand-built probe may leave it empty,
    #: but a real edition never prints a number that is not in it.
    ledger: Ledger = Field(default_factory=Ledger)
    #: The edition's one art direction. Built once by the editor from the plan and the facts
    #: (ADR-0088 amendment 11). A hand-built probe may leave it empty, but a real edition
    #: states one decision for each move.
    art: ArtDirection = Field(default_factory=ArtDirection)

    @model_validator(mode="after")
    def _the_plan_is_one_partition(self) -> Self:
        """One rule: each item is a feature, a pairing line, or a rundown row, once.

        And one rule for the form: a rundown edition states that it is one, and only it may
        print no lead and no features (§8.0). An edition that loses its lead is refused here
        rather than composed into a cover with nothing on it; a rundown edition with nothing
        to list is refused because an empty day is not an edition.
        """
        feature_ids = [f.item_id for f in self.features]
        if len(feature_ids) != len(set(feature_ids)):
            raise ValueError("a feature appears twice")
        if self.kind == "rundown":
            if self.lead is not None:
                raise ValueError("a rundown edition prints no lead")
            if feature_ids or self.order:
                raise ValueError("a rundown edition prints no features")
            if self.pairings:
                raise ValueError("a rundown edition prints no pairings")
            if self.counts.rundown < 1:
                raise ValueError("a rundown edition lists at least one row")
        else:
            if self.lead is None or self.lead not in feature_ids:
                raise ValueError("the lead is not one of the features")
            if not feature_ids:
                raise ValueError(
                    "an edition features at least one item; otherwise state a rundown edition"
                )
            if sorted(self.order) != sorted(feature_ids):
                raise ValueError("the reading order must name every feature once")
        paired = [i for p in self.pairings for i in p.item_ids]
        rows = [i for g in self.rundown for i in g.item_ids]
        more = [i for entry in self.rundown_more for i in entry.item_ids]
        also = [line.item_id for feature in self.features for line in feature.also]
        placed = feature_ids + paired + rows + more + self.coming_up + also
        if len(placed) != len(set(placed)):
            raise ValueError("an item is printed twice")
        for feature in self.features:
            for line in feature.also:
                if line.reason.kind != "editor" or line.reason.code != "story_member":
                    raise ValueError("an ALSO member needs a structured story reason")
                if line.reason.params.get("principal_id") != feature.item_id:
                    raise ValueError("an ALSO reason names another principal")
        for pairing in self.pairings:
            if pairing.feature_id not in feature_ids:
                raise ValueError("a pairing names an item that is not a feature")
        if self.counts.features != len(feature_ids):
            raise ValueError("`counts.features` disagrees with the features")
        if self.counts.rundown != len(rows):
            raise ValueError("`counts.rundown` disagrees with the rundown rows")
        for item_id, reason in self.rundown_reasons.items():
            if item_id not in rows:
                raise ValueError("a rundown reason names an item that is not a rundown row")
            # A form-refused row is different: the editor refused the lead by form, and
            # that decision keeps its own layer in `kind` (ADR a10 §5, DK0457). The form
            # is data, so commerce is not hard-coded here; a transcript is the same rule.
            refused_lead = (
                reason.kind == "editor"
                and reason.code == "lead_refused"
                and isinstance(reason.params.get("form"), str)
            )
            no_fit = reason.kind == "room" and reason.code == "room.cut_no_fit"
            if reason.kind != "limit" and not refused_lead and not no_fit:
                raise ValueError("a rundown reason is a limit the engine could not pass")
        if self.schema_version == SCHEMA_VERSION and (
            self.inputs.preset.articles == "preview"
            or any(feature.mode == "preview" for feature in self.features)
        ):
            raise ValueError("a schema-5 plan has no preview")
        self._ledger_agrees(feature_ids, rows)
        sources = [(entry.desk_id, entry.source_id) for entry in self.rundown_more]
        if len(sources) != len(set(sources)):
            raise ValueError("a source's remainder is stated twice")
        for entry in self.rundown_more:
            if entry.count != len(entry.item_ids) + entry.capped_count:
                raise ValueError("a remainder's count disagrees with the items it names")
        if self.desks:
            if self.desk_reasons and set(self.desk_reasons) != set(placed):
                raise ValueError("desk reasons must cover every classified item")
            if any(reason.kind != "desk" for reason in self.desk_reasons.values()):
                raise ValueError("desk membership reasons must have kind desk")
            self._validate_desks(feature_ids, paired, rows)
        return self

    def _ledger_agrees(self, feature_ids: list[str], rows: list[str]) -> None:
        """The ledger is the authority: a field that disagrees with it is not a plan.

        The check only runs for editions that build a ledger, so a hand-built probe
        of an unrelated rule need not state every number. A real plan always does.
        """
        if not self.ledger.numbers:
            return
        expected = {
            "edition.read": self.extent.read,
            "edition.watch": self.extent.watch,
            "edition.listen": self.extent.listen,
            "edition.features": len(feature_ids),
            "edition.rundown": len(rows),
        }
        for key, stated in expected.items():
            if key not in self.ledger.numbers:
                raise ValueError(f"the ledger has no number `{key}`")
            if self.ledger.numbers[key].value != stated:
                raise ValueError(f"`{key}` disagrees with the ledger")
        for feature in self.features:
            if not feature.also:
                continue
            members = f"story.{feature.item_id}.members"
            more = f"story.{feature.item_id}.more"
            if members in self.ledger.numbers and (
                self.ledger.numbers[members].value < len(feature.also) + 1
            ):
                raise ValueError(f"`{members}` disagrees with the ALSO lines")
            # The ledger counts the whole story; the plan carries only what the page sets.
            whole = int(self.ledger.numbers[members].value) if members in self.ledger.numbers else 1
            hidden = max(0, whole - 1 - ALSO_PRINT_LIMIT)
            if more in self.ledger.numbers and self.ledger.numbers[more].value != hidden:
                raise ValueError(f"`{more}` disagrees with the ALSO lines")
            if feature.also_more != hidden:
                raise ValueError(f"`also_more` disagrees with the ledger for `{more}`")
        for desk in self.desks:
            # `room` is the §14.4 share; `given_minutes` is what the desk's items cost.
            # Only the share is a printed room number. The desk's printed minutes are
            # the sum of its items' costs and are settled from what flow printed.
            key = f"desk.{desk.desk_id}.room"
            if key in self.ledger.numbers and self.ledger.numbers[key].value != desk.usual_minutes:
                raise ValueError(f"`{key}` disagrees with the ledger")

    def _validate_desks(
        self,
        feature_ids: list[str],
        paired: list[str],
        rows: list[str],
    ) -> None:
        """Explicit desks own every item printed on its own, not a story's ALSO member.

        A member's one print is the principal's ALSO line: the global partition counts it
        there (`feature.also`), so naming it on a desk too would print it twice.
        """
        desk_ids = [desk.desk_id for desk in self.desks]
        if len(desk_ids) != len(set(desk_ids)):
            raise ValueError("a desk appears twice")
        if any(
            entry.desk_id is not None and entry.desk_id not in desk_ids
            for entry in self.rundown_more
        ):
            raise ValueError("a remainder names an unknown desk")
        owned = [item for desk in self.desks for item in desk.item_ids]
        if len(owned) != len(set(owned)):
            raise ValueError("an item belongs to more than one desk")
        if set(owned) != {*feature_ids, *paired, *rows, *self.coming_up}:
            raise ValueError("desk ownership disagrees with the global partition and More")
        for desk in self.desks:
            items = set(desk.item_ids)
            for pairing in self.pairings:
                if pairing.feature_id in items and not set(pairing.item_ids) <= items:
                    raise ValueError("a pairing crosses desks")
            if len(desk.features) != len(set(desk.features)) or set(
                desk.features
            ) != items.intersection(feature_ids):
                raise ValueError("desk features disagree with the global features")
            desk_rows = desk.briefs + desk.rows
            if len(desk_rows) != len(set(desk_rows)) or set(desk_rows) != items.intersection(rows):
                raise ValueError("desk rows and briefs disagree with the global rundown")
            if desk.lead != (self.lead if self.lead in items else None):
                raise ValueError("desk lead disagrees with the global lead")
            if desk.empty is not None:
                if items:
                    raise ValueError("an empty desk owns items")
                if not any(
                    reason.kind == "desk" and reason.code == desk.empty for reason in desk.reasons
                ):
                    raise ValueError("an empty desk needs its structured reason")
