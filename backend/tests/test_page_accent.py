"""A page prints the colour its own article's pictures lend it, and the folio says which.

ADR-0113 §2. The falsifiers: a measured story picture gives its page the accent and a stated
reason; an article with no chromatic winner keeps the house ink and claims nothing; both pages
of a feature print one accent, not two; and the folio states the colour in the one clause it
has, falling back to the mark when the frame's measure cannot hold it.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.blocks import Picture
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan, Palette, Provenance
from app.curated.contracts.picture_facts import PicturePalette, facts_for
from app.curated.flow.accent import Accent, accent_of, voting
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.head import ACCENT_MARK, folio
from app.curated.flow.page_accent import accent_pages, article_accent, folio_note, hue_word
from app.curated.flow.page_names import align_folios
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition
from tests.curated_editor_fixtures import facts as fx_facts

STYLE = load_style()

#: The Ars home-office find of the eye study, measured: a loud orange at 10.8 % of the frame
#: (`harness-local/review/eye-2026-12-01/`). One swatch is enough: the resolver reads the
#: palette the decode already wrote, never the pixels.
ORANGE = PicturePalette(
    ink="#2b2118",
    night="#1b1510",
    accent="#d19d61",
    chroma=0.101,
    white_share=0.0,
    sky_share=0.0,
    vivid="#d19d61",
    deep="#8e5f29",
    vivid_source="#ca9558",
    vivid_share=0.108,
    vivid_hue=68.845,
)

#: A muted grey frame: measured, and no swatch loud enough to vote.
GREY = PicturePalette(ink="#2b2b2b", night="#141414", accent="#8a8a8a", chroma=0.01)


def _picture(url: str, palette: PicturePalette | None, kind: str | None = None) -> Picture:
    facts = facts_for(url=url)
    return Picture(
        kind=kind,  # type: ignore[arg-type]
        url=url,
        caption="A caption naming no detail.",
        facts=facts.model_copy(update={"palette": palette}),
    )


def _item(item_id: str, picture: Picture, words: str = "An office, tidied.") -> ItemFacts:
    """What the pass reads from an item: its id, its words, and the pictures it prints."""
    return cast(
        Any,
        SimpleNamespace(
            item_id=item_id,
            title=words,
            deck=None,
            picture=picture,
            body=(),
        ),
    )


def _palette() -> Palette:
    return Palette(
        stock="#31423a",
        accent="#9c7538",
        accent_paper="#9c7538",
        paper="#f2eee4",
        ink="#1b221f",
        chalk="#efe9db",
        soft="#1b221f",
        mat="#e7dfc9",
    )


def _plan(pages: list[Page]) -> PagePlan:
    return PagePlan(
        schema_version="1",
        edition_id="probe",
        frame_id="a4",
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name="magazine",
            style_version="1",
            contract_versions={"facts": "1", "editorial": "1", "style": "1", "page_plan": "1"},
        ),
        palette=_palette(),
        pages=pages,
    )


def _editorial() -> EditorialPlan:
    """The plan a folio reads: its label is the only word it prints from the edition."""
    return edit(edition(fx_facts("lead")))


def _page(n: int, feat: str = "", *primitives: Any) -> Page:
    feats = [feat] if feat else []
    return Page(n=n, role="body", slack_px=0, feats=feats, primitives=list(primitives))


def test_a_voting_picture_lends_its_article_two_tones_and_a_reason() -> None:
    """One swatch, two printable tones: the vivid for marks, the deep for type on paper."""
    item = _item("home-offices", _picture("https://cdn.test/office.jpg", ORANGE))
    accent = article_accent(item)
    assert (accent.vivid, accent.deep, accent.source_hex) == ("#d19d61", "#8e5f29", "#ca9558")
    assert accent.reason.code == "accent.from_picture"
    assert accent.reason.kind == "accent"
    assert accent.reason.params["scope"] == "article"
    assert accent.reason.params["item"] == "home-offices"
    # The paper's own floor: the deep tone must read on the sheet it prints on.
    assert float(cast(Any, accent.reason.params["contrast"])) >= 4.5


def test_a_page_takes_the_accent_its_article_pictures_lend_it() -> None:
    """The page's accent and mount are the article's own colour, and the page says why."""
    facts = {"home-offices": _item("home-offices", _picture("https://cdn.test/o.jpg", ORANGE))}
    plan = accent_pages(_plan([_page(1, "home-offices")]), facts)
    page = plan.pages[0]
    assert page.palette is not None
    assert (page.palette.accent, page.palette.accent_paper) == ("#d19d61", "#8e5f29")
    # The mount is that accent mixed into the paper: a stale mount is a colour with no lineage.
    assert page.palette.mat != _palette().mat
    assert [reason.code for reason in page.reasons] == ["accent.from_picture"]


def test_a_page_whose_article_states_no_colour_keeps_the_house_ink() -> None:
    """No chromatic winner is not a failure: the page prints the paper's ink and claims none."""
    facts = {"muted": _item("muted", _picture("https://cdn.test/m.jpg", GREY))}
    plan = accent_pages(_plan([_page(1, "muted")]), facts)
    page = plan.pages[0]
    assert page.palette is None
    assert page.reasons == []


def test_a_picture_that_is_not_a_story_photograph_does_not_vote() -> None:
    """The publisher's art is a mark, not the work's colour (the eye study's finding 1)."""
    logo = _picture("https://cdn.test/logo.png", ORANGE, kind="avatar_or_logo")
    assert voting([logo]) == []
    illustration = _picture("https://cdn.test/ill.jpg", ORANGE, kind="illustration")
    assert voting([illustration]) == []
    assert accent_of([logo]).reason.code == "accent.ink"


def test_a_colour_the_article_names_wins_when_a_voting_picture_holds_it() -> None:
    """An author who writes "the orange tarp" told the reader where to look."""
    item = _item("home-offices", _picture("https://cdn.test/o.jpg", ORANGE), "The orange tarp")
    accent = article_accent(item)
    assert accent.reason.code == "accent.named_by_text"
    assert accent.reason.params["word"] == "orange"


def test_both_pages_of_a_feature_print_one_accent() -> None:
    """Two pages, one article, one colour: the second page cannot disagree with the first."""
    facts = {"home-offices": _item("home-offices", _picture("https://cdn.test/o.jpg", ORANGE))}
    plan = accent_pages(_plan([_page(1, "home-offices"), _page(2, "home-offices")]), facts)
    assert [page.palette.accent for page in plan.pages if page.palette] == ["#d19d61", "#d19d61"]


def test_a_page_that_prints_no_article_keeps_the_edition_palette() -> None:
    """The cover is the edition's own front; it does not borrow a feature's colour."""
    facts = {"home-offices": _item("home-offices", _picture("https://cdn.test/o.jpg", ORANGE))}
    plan = accent_pages(_plan([_page(1)]), facts)
    assert plan.pages[0].palette is None
    assert plan.pages[0].reasons == []


def test_the_folio_states_the_accent_in_the_one_clause_it_has() -> None:
    """The foot says which colour the page prints, in words a reader can check."""
    named = Accent(
        vivid="#0cc579",
        deep="#087d4d",
        source_hex="#0cc579",
        reason=cast(
            Any,
            SimpleNamespace(
                code="accent.named_by_text", params={"word": "green", "source_hex": "#0cc579"}
            ),
        ),
    )
    found = Accent(
        vivid="#d19d61",
        deep="#8e5f29",
        source_hex="#ca9558",
        reason=cast(
            Any,
            SimpleNamespace(
                code="accent.from_picture", params={"hue": 68.845, "source_hex": "#ca9558"}
            ),
        ),
    )
    ink = Accent(
        vivid="#1b221f",
        deep="#1b221f",
        source_hex=None,
        reason=cast(Any, SimpleNamespace(code="accent.ink", params={})),
    )
    assert folio_note(named.reason) == "green, named"
    assert folio_note(found.reason) == "colour: orange"
    assert folio_note(ink.reason) == ""
    assert hue_word(68.845) == "orange"
    assert hue_word(None) == ""


def _folio_words(plan: PagePlan, note: str, *, frame_id: str = "a4") -> str:
    frame = next(one for one in STYLE.frames if one.frame_id == frame_id)
    primitives = folio(
        STYLE, _editorial(), frame, 6, cuts=cuts_for(STYLE), section="LETTERS", note=note
    )
    return " ".join(
        " ".join(line.text for line in primitive.lines)
        for primitive in primitives
        if primitive.role == "folio"
    )


def test_the_folio_prints_the_clause_where_the_measure_holds_it() -> None:
    """A4 holds "LETTERS · COLOUR: ORANGE"; the clause never pushes the folio into the flow."""
    plan = _plan([_page(1, "home-offices")])
    assert "COLOUR: ORANGE" in _folio_words(plan, "colour: orange")


def test_a_clause_the_measure_cannot_hold_falls_back_to_the_mark() -> None:
    """The phone's folio is 18 px from the foot on a narrower measure: it keeps the mark."""
    plan = _plan([_page(1, "home-offices")])
    words = _folio_words(plan, "colour: orange, from its picture and the author's own words")
    assert ACCENT_MARK in words
    assert "COLOUR" not in words


def test_align_folios_stamps_the_accent_clause_on_every_page_of_the_feature() -> None:
    """The pass that has the last word on the folio is where the clause lands."""
    facts = {"home-offices": _item("home-offices", _picture("https://cdn.test/o.jpg", ORANGE))}
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    # A page that already prints its foot: the pass re-draws it with the article's clause.
    drawn = folio(STYLE, _editorial(), frame, 1, cuts=cuts_for(STYLE), section="LETTERS")
    plan = accent_pages(_plan([_page(1, "home-offices", *drawn)]), facts)
    stamped = align_folios(STYLE, _editorial(), frame, cuts_for(STYLE), plan)
    page = stamped.pages[0]
    words = " ".join(
        " ".join(line.text for line in primitive.lines)
        for primitive in page.primitives
        if primitive.role == "folio"
    )
    assert "COLOUR: ORANGE" in words
