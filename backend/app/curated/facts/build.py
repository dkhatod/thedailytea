"""The one entry point: one stored item version in, one `ItemFacts` out.

The shared rules live here, and only here, because every source is measured by
them:

1. **The title** is the source's own, with its HTML entities decoded, less a
   trailing segment that repeats a name the record states (the outlet, the maker,
   the series) and less trailing hashtags; each removal is a `TitleEdit`
   (`facts.titles`).
2. **The creator** is a name plus an id derived from the source and the name.
3. **The outlet** is the source's name, never the maker's.
4. **The length** is the source's stated number when it states one, else minutes
   counted from the body words, else absent (`facts.words`).
5. **The deck** is the source's summary when the body does not already print it.
6. **The date** is the instant the source published, and nothing else.

Every text the paper prints is decoded first, and the body loses the feed's own
link labels with each drop recorded (`facts.clean`).

An adapter answers everything a payload alone can answer (`facts.adapters`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Literal

from pydantic import ValidationError

from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.facts import (
    BodyEdit,
    Creator,
    ItemFacts,
    Length,
    LengthIssue,
    Picture,
    When,
)
from app.curated.contracts.picture_facts import with_refusal
from app.curated.contracts.plugin_facts import (
    FACTS_CONTRACT_VERSION,
    DeclaredFacts,
    DeclaredFactsError,
    validate_payload_facts,
)
from app.curated.contracts.shapes import Coverage

from .adapter_types import Draft, FactsError, StoredVersion
from .adapters import ADAPTERS, generic
from .body import _domain_label, alts_of, without_furniture
from .body_chrome import not_text
from .body_positions import stored_body_positions, with_stored_indices
from .body_summary import brief, deck_with_edits, dedeck_with_edits
from .chrome_pictures import classify, load_rules
from .clean import prose
from .dividers import SourcePictures, is_lead_divider, without_source_furniture
from .page_frame import unrecoverable
from .pictures import card_picture, is_divider_band
from .source_names import host_of
from .stated_rows import stated_rows
from .story_fetch import story_of
from .titles import creator_id, trim_title
from .values import text
from .words import READING_WORDS_PER_MINUTE, reading_minutes, stated_minutes


def build_facts(
    version: StoredVersion,
    *,
    siblings: tuple[str, ...] = (),
    source_pictures: SourcePictures | None = None,
    named_hosts: Mapping[str, str] | None = None,
) -> ItemFacts:
    """The facts of one stored item version, or `FactsError` if they cannot be stated.

    A plugin with no adapter of its own is read from the item envelope
    (`facts.adapters.generic`): plan §8.0 says any plugin prints, as a row or a notice
    at worst, so the builder never refuses a source for being new. What it built is a
    fact (`ItemFacts.generic`), so the record says why the item is thin.
    """
    payload, source_edits = without_source_furniture(
        version.payload,
        source_id=version.source_id,
        source_pictures=source_pictures or {},
    )
    positions = stored_body_positions(version.payload.get("body"), payload.get("body"))
    version = replace(version, payload=payload)
    adapter = ADAPTERS.get(version.plugin_id)
    declared_facts: DeclaredFacts | None = None
    if version.facts_capabilities:
        try:
            declared_facts = validate_payload_facts(
                version.payload,
                declared_capabilities=version.facts_capabilities,
                declared_contract=version.facts_contract or FACTS_CONTRACT_VERSION,
            )
        except DeclaredFactsError as error:
            raise FactsError(
                f"item {version.item_id} states invalid payload.facts: {error.code}"
            ) from error
        draft = generic.declared_draft(version, declared_facts)
    else:
        draft = generic.draft(version) if adapter is None else adapter(version)
    declared_title = (
        declared_facts.prose.title
        if declared_facts is not None and declared_facts.prose is not None
        else None
    )
    title = text(version.title) or text(version.payload.get("title")) or text(declared_title)
    if title is None:
        raise FactsError(f"item {version.item_id} states no title")
    title = prose(title)
    maker = draft.creator or version.outlet
    if maker is None:
        raise FactsError(f"item {version.item_id} states no maker and its source no name")
    lead_band = is_divider_band(draft.picture)
    picture, picture_edit = _kept_picture(draft.picture, _image_alt(version.payload), maker=maker)
    lead_divider = lead_band or is_lead_divider(
        picture.url if picture is not None else None, draft.body_edits
    )
    if lead_band and picture_edit is not None:
        picture_edit = BodyEdit(kind="author_divider", text=picture_edit.text)
    if lead_divider and picture is not None:
        # A divider repeated in the body has no lead: every copy was an author's mark,
        # and promoting one would put the ornament back as a photograph.
        picture_edit = BodyEdit(kind="author_divider", text=picture.url or "")
        picture = None
    address = version.url or text(version.payload.get("url"))
    source_name, source_name_kind = _source_name(
        version, address, label=draft.source_label, named=named_hosts
    )
    trim_source = (
        source_name
        if source_name_kind == "stated" and "own_channel" not in version.behaviours
        else None
    )
    trimmed, edits = trim_title(
        title,
        outlet=version.outlet,
        creator=draft.creator,
        series=draft.series,
        source=trim_source,
        siblings=(*siblings, *_platform_siblings(version, siblings)),
    )
    names = tuple(name for name in (source_name, _domain_label(address)) if name)
    body, furniture_edits = without_furniture(
        with_stored_indices(draft.body, positions),
        title=trimmed,
        url=address or "",
        names=names,
    )
    deck_text, deck_edits = deck_with_edits(draft.summary, body, names=names, title=trimmed)
    body, dedeck_edits = dedeck_with_edits(body, deck_text)
    if picture is None and not lead_divider:
        # The card was furniture (a writer's portrait, a rail's listing image) and the story's
        # own photograph is in the body: it is promoted, and the body copy goes with a stated
        # edit, because one photograph prints once (`facts.pictures.card_picture`).
        index, promoted = card_picture(body, alts_of(version.payload.get("body")), maker=maker)
        if promoted is not None and promoted.url:
            picture = promoted
            furniture_edits = (*furniture_edits, ("duplicate_picture", promoted.url))
            body = [block for position, block in enumerate(body) if position != index]
    all_edits = (
        *draft.body_edits,
        *source_edits,
        *furniture_edits,
        *deck_edits,
        *dedeck_edits,
    )
    # The owner's floor (23 November 2026): a body the page's frame filled is a short
    # entry, never a page. Its surviving sentence becomes the brief, and an empty body is
    # the one fact the editor already reads as "notice" (`editor.modes.mode_of`), so the
    # paper prints headline, source, deck and no reading-minutes length. The rule itself
    # is `facts.page_frame.unrecoverable`; dropping such an item later is one line there.
    kept_words = sum(block.words or 0 for block in body)
    # Only page-frame edits count toward the floor. A non-paragraph block that repeats the
    # source's own deck is also a `chrome` edit, but removing it is de-duplication, not a
    # page the paper never got: the short-entry rule must not turn that real sentence into
    # a notice (two clean-furniture cases pinned this, 23 November 2026). A summary refused
    # as a deck was never a body word either, so `deck_edits` is no evidence of a frame.
    frame_edits = [
        removed for kind, removed in (*draft.body_edits, *furniture_edits) if kind == "chrome"
    ]
    short_entry = unrecoverable(
        kept_words=kept_words,
        removed_blocks=len(frame_edits),
        removed_words=sum(len(removed.split()) for removed in frame_edits),
    )
    surviving_brief = brief(draft.summary, trimmed, body)
    if short_entry is not None:
        body = []
        # The surviving sentence is the short entry's dek: the notice prints `deck`, and
        # a source that states its own summary keeps it. The pointer names the source the
        # facts already state; no prose reason is invented here.
        # A published outlet is a reader-facing name; a bare domain or the owner's feed
        # slug is not (Judge1 routing 7). State no pointer rather than print either.
        source = version.outlet or (source_name if source_name_kind == "stated" else None)
        if source:
            # The sentence is optional: a body that was all frame has only the pointer.
            # Never print Python's `None` as a word on the paper.
            sentence = deck_text or surviving_brief or ""
            deck_text = f"{sentence} Read it at {source}." if sentence else f"Read it at {source}."
        else:
            deck_text = deck_text or surviving_brief
    breaks = state_breaks(
        body, words_per_minute=READING_WORDS_PER_MINUTE, source_id=version.source_id
    )
    length, length_issue = _length(replace(draft, body=body), short_entry=short_entry)
    # A body refused as not language still states that its length was an artefact,
    # and a brief cut from those bytes is no brief (TASK-DK0463).
    refused = any(not_text(removed) for _, removed in draft.body_edits)
    if refused and length is None:
        length_issue = "implausible"
    return ItemFacts(
        schema_version=SCHEMA_VERSION,
        item_id=version.item_id,
        version_id=version.version_id,
        source_id=version.source_id,
        source_plugin=version.plugin_id or None,
        kind=draft.kind,
        form=draft.form,
        meta=draft.meta,
        credits=draft.credits,
        group_rows="group_rows" in version.behaviours,
        topics=draft.topics or _topics(version.payload),
        coverage=draft.coverage or _coverage(version.payload),
        title=trimmed,
        title_edits=list(edits),
        body_edits=[BodyEdit(kind=kind, text=text) for kind, text in all_edits]
        + ([picture_edit] if picture_edit is not None else []),
        creator=Creator(creator_id=creator_id(version.source_id, maker), name=maker),
        outlet=version.outlet,
        source_name=source_name,
        source_name_kind=source_name_kind,
        deck=deck_text,
        native_title=draft.native_title,
        studio=draft.studio,
        body_end=draft.body_end,
        unrecoverable=short_entry,
        brief=None if refused and not_text(draft.summary) else surviving_brief,
        when=draft.when if draft.kind == "event" else _when(version),
        place=draft.place,
        language=draft.language,
        text_extent=draft.text_extent,
        url=version.url or text(version.payload.get("url")),
        series=draft.series,
        series_id=draft.series_id,
        episode=draft.episode,
        of=draft.of,
        watched=draft.watched,
        length=length,
        length_issue=length_issue,
        shape=draft.shape,
        ordinal=draft.ordinal,
        score=draft.score,
        steps=draft.steps,
        ingredients=draft.ingredients,
        tools=draft.tools,
        makes=draft.makes,
        duration_s=draft.duration_s,
        metrics=draft.metrics,
        generic=declared_facts is None and adapter is None,
        body=body,
        entries=draft.entries,
        rows=(
            declared_facts.ordered_rows
            if declared_facts is not None and declared_facts.ordered_rows is not None
            else stated_rows(version.payload)
        ),
        relations=draft.relations,
        breaks=list(breaks),
        story=story_of(version.payload),
        picture=picture,
    )


#: The most topic words one item keeps. A source that states more is a taxonomy, not a label.
MAX_TOPICS = 12
_TOPIC_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789-")


def topic_word(raw: object) -> str | None:
    """One topic word, normalised the one way (ADR-0134 §1.2).

    Lower case, one hyphen for any run of spaces, and nothing but letters, digits and hyphens.
    A word that normalises to nothing is not a word, and it is dropped rather than repaired.
    """
    if not isinstance(raw, str):
        return None
    word = "-".join(raw.split()).casefold()
    if not word or len(word) > 40 or not set(word) <= _TOPIC_CHARS:
        return None
    return word


def _topics(payload: Mapping[str, object]) -> tuple[str, ...]:
    """The topic words a payload states, in its own order, each once (ADR-0134 §1.2)."""
    stated = payload.get("topics")
    if isinstance(stated, str):
        stated = [stated]
    if not isinstance(stated, (list, tuple)):
        return ()
    kept: list[str] = []
    for raw in stated:
        word = topic_word(raw)
        if word is not None and word not in kept:
            kept.append(word)
        if len(kept) == MAX_TOPICS:
            break
    return tuple(kept)


def _coverage(payload: Mapping[str, object]) -> Coverage | None:
    """The publishers a payload states for one story, and its place in the source's order.

    A malformed block is *not* coverage: the builder refuses it rather than repairing it, so a
    page never prints a cluster the source did not state (ADR-0134 §1.4).
    """
    stated = payload.get("coverage")
    if not isinstance(stated, Mapping):
        return None
    outlets = stated.get("outlets")
    if not isinstance(outlets, (list, tuple)):
        return None
    # One publisher is one entry: a source that repeats itself is counted once, never refused,
    # because the count is the fact the page prints (ADR-0134 §1.4).
    distinct: dict[str, str] = {}
    for one in outlets:
        if isinstance(one, str):
            name = " ".join(one.split())
            distinct.setdefault(name.casefold(), name)
    if not distinct:
        return None
    try:
        return Coverage(
            outlets=tuple(distinct.values()),
            position=stated.get("position"),  # type: ignore[arg-type]
        )
    except ValidationError:
        return None


def _platform_siblings(version: StoredVersion, siblings: tuple[str, ...]) -> tuple[str, ...]:
    """The paper's other sources on this item's platform: "YouTube BBCNews" -> "YouTube Vox"."""
    platform = version.source_id.split()[0].casefold() if version.source_id else ""
    if not platform:
        return ()
    return tuple(
        name for name in siblings if name.split() and name.split()[0].casefold() == platform
    )


def _source_name(
    version: StoredVersion,
    address: str | None,
    *,
    label: str | None = None,
    named: Mapping[str, str] | None = None,
) -> tuple[str | None, Literal["stated", "label", "domain", "omitted"]]:
    """The publisher's name a page prints, and the rule that supplied it (D31, 1 Dec 2026).

    A name the source STATES wins; a derived name fills only an absent one. The source's own
    voice outranks our inference, so the tiers are ordered once, here, and nothing narrows a
    stated name later:

    1. **the plugin's stated name** — `payload.source_name`, and a channel's own title when the
       plugin states one (a video's channel is the maker);
    2. **the source row's stated name** — the feed title ingest lifted once onto the source;
    3. **the plugin's label** — when the plugin *is* the publisher (AniList);
    4. **the derived publisher** — an address the day names once is named for all its items
       (`facts.source_names.names_by_host`), so one publisher cannot print two names on a page;
    5. **the literal address**, then *omitted*.

    The owner's stored label ("hnrss", "feeds") is never a name: it is an identity (ADR-0095).
    The plugin tier outranks the source row because the item's own payload is the closer voice:
    the same feed can carry a story whose publisher it states, and the row holds only the feed's
    title.
    """
    host = host_of(address)
    channel = _stated_channel(version)
    for stated in (version.payload.get("source_name"), channel, version.stated_name):
        name = _prose_name(stated)
        if name:
            return name, "stated"
    if _prose_name(label):
        return _prose_name(label), "label"
    if host:
        lifted = (named or {}).get(host)
        return (lifted, "stated") if lifted else (host, "domain")
    return None, "omitted"


def _prose_name(stated: object) -> str | None:
    """A stated name as the page prints it, or `None` when nothing is stated."""
    return prose(stated) if isinstance(stated, str) and stated.strip() else None


def _stated_channel(version: StoredVersion) -> str | None:
    """The channel a video plugin states for its own maker, when it declares one (own_channel)."""
    if "own_channel" not in version.behaviours:
        return None
    video = version.payload.get("video")
    channel = video.get("channel_title") if isinstance(video, dict) else None
    return channel if isinstance(channel, str) else None


def _image_alt(payload: object) -> str | None:
    """The item's own picture alt, where a page says "Photo of <the writer>"."""
    if not isinstance(payload, dict):
        return None
    image = payload.get("image")
    if not isinstance(image, dict):
        return None
    alt = image.get("alt")
    return alt if isinstance(alt, str) else None


def _kept_picture(
    picture: Picture | None, alt: str | None = None, *, maker: str | None = None
) -> tuple[Picture | None, BodyEdit | None]:
    """The item's own picture, unless it is furniture — recorded like a body drop.

    Furniture: a beacon (a counter), an icon (a stated size at or under the minimum), and
    the writer's own face. A page offers its author's headshot as the story's image — the
    live day printed a 400x400 portrait of the reporter across a section front (DK0402) —
    and its alt says what it is ("Photo of Beth Mole").
    """
    if picture is None:
        return None, None
    refusal = classify(picture, alt=alt, maker=maker, rules=load_rules()).refusal
    if refusal in ("author_image", "source_chrome", "promotional_mark", "beacon"):
        # Drop the refused card so the story's own photograph in the body can be promoted
        # (`build_facts` does that next). The refusal is recorded as a body edit; flow's
        # `fit.still_refused` states the same code when a zone asks for a refused still.
        kind = refusal if refusal in ("promotional_mark", "beacon") else "source_chrome"
        return None, BodyEdit(kind=kind, text=picture.url or "")
    if refusal is not picture.facts.affordance.refusal:
        picture = picture.model_copy(update={"facts": with_refusal(picture.facts, refusal)})
    return picture, None


def _when(version: StoredVersion) -> When | None:
    """The instant the source published the item, as a published moment."""
    if version.published_at is None:
        return None
    return When(at=version.published_at, kind="published")


def _length(
    draft: Draft, *, short_entry: Reason | None = None
) -> tuple[Length | None, LengthIssue | None]:
    """A stated length, or minutes counted from the body, or neither — and why not.

    Only an article is measured in reading minutes. A video's description is not
    something a reader sits down to read, and an episode notice states no runtime
    at all (AniList's own `duration` is not in the payload), so neither invents
    one.

    A bound that suppresses a length is stated, never silent (DK0393): a source's own
    figure or a body's word count outside `facts.words`' bounds is an extraction or a
    stream artefact, and the record says so (`LengthIssue`) so the editor can print the
    item as a row that explains itself instead of a length nobody can use.
    """
    if draft.stated_reading_minutes is not None:
        return Length(value=draft.stated_reading_minutes, unit="read", source="stated"), None
    if draft.stated_seconds is not None:
        stated = stated_minutes(draft.stated_seconds)
        if stated is None:
            return None, "implausible"
        # The source's own second travels beside the minute: a film states 36:46, and the
        # minutes a page already reads stay 37 (`contracts/facts.py::Length.seconds`).
        return (
            Length(
                value=stated,
                unit=draft.stated_unit,
                source="stated",
                seconds=draft.stated_seconds,
            ),
            None,
        )
    if draft.stated_words is not None:
        hinted = reading_minutes(draft.stated_words)
        if hinted is None:
            return None, "implausible"
        return Length(value=hinted, unit="read", source="stated"), None
    if draft.kind != "article" or draft.shape == "listing":
        return None, None
    words = sum(block.words or 0 for block in draft.body)
    # A body the page's frame filled is a short entry, not a reading: the owner's floor
    # (23 November 2026) is one rule in `facts.page_frame.unrecoverable`, and its one
    # consequence here is that no minutes are counted from what survived.
    if short_entry is not None:
        return None, None
    counted = reading_minutes(words)
    if counted is None:
        return None, ("implausible" if words > 0 else None)
    return Length(value=counted, unit="read", source="counted"), None
