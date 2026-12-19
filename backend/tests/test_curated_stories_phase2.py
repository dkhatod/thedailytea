"""Phase 2: one story is scored once, prints once, and shows its members' own words.

The failures here are the ones a grouping can hide: a member printed as a second feature
or row; a member whose own reason is lost; a page that sets an ALSO line without carrying
the number that line prints. The private-corpus test reads ids and counts only; no source
text is written to this file.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import AlsoLine, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.critic.rules.base import Context
from app.curated.critic.rules.membership import once, printed
from app.curated.dev.review import CORPUS
from app.curated.editor import stories as story_rules
from app.curated.editor.dedup import without_repeats
from app.curated.editor.stories import Story
from app.curated.editor.story_assembly import PreparedStories
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.curated_editor_fixtures import WHEN, edit, edition, facts

TITLE = "Harbour bridge reopens after storm repairs"


def _story_item(ident: str, source: str, *, words: int = 200) -> ItemFacts:
    """One cross-source report of the same event, with a reading body."""
    item = facts(ident, source=source, minutes=5, words=words, published=WHEN)
    return item.model_copy(update={"title": TITLE})


def _other(ident: str, source: str, title: str) -> ItemFacts:
    item = facts(ident, source=source, minutes=5, words=80, published=WHEN)
    return item.model_copy(update={"title": title})


def _pool() -> list[ItemFacts]:
    return [
        _story_item("principal", "src1", words=300),
        _story_item("member", "src2"),
        _other("d", "src3", "Museum gains a new director"),
        _other("e", "src4", "Postage stamps rise in price"),
        _other("f", "src5", "Local bakery wins an award"),
        _other("g", "src6", "Railway timetable changes next month"),
    ]


def _desks() -> dict[str, str | None]:
    names = ("news", "local", "watching", "listen", "news", "local")
    return {f"src{i}": desk for i, desk in enumerate(names, 1)}


def _printed_ids(plan: EditorialPlan) -> list[str]:
    ids = [feature.item_id for feature in plan.features]
    ids += [line.item_id for feature in plan.features for line in feature.also]
    ids += [item_id for pairing in plan.pairings for item_id in pairing.item_ids]
    ids += [item_id for group in plan.rundown for item_id in group.item_ids]
    return ids + list(plan.coming_up)


def test_a_grouped_member_is_printed_once_under_its_principal() -> None:
    plan = edit(edition(*_pool(), source_desks=_desks()))
    principal = next(feature for feature in plan.features if feature.item_id == "principal")
    assert [line.item_id for line in principal.also] == ["member"]
    reason = principal.also[0].reason
    assert (reason.kind, reason.code) == ("editor", "story_member")
    assert reason.params["principal_id"] == "principal"
    assert _printed_ids(plan).count("member") == 1, "the member's one print is the ALSO line"
    owned = [item_id for desk in plan.desks for item_id in desk.item_ids]
    assert "member" not in owned, "a desk never prints the member as its own row"


def test_the_once_check_counts_an_also_line_under_its_principal() -> None:
    pool = _pool()
    plan = edit(edition(*pool, source_desks=_desks()))
    facts_by_id = {item.item_id: item for item in pool}
    composed = compose(style=load_style(), plan=plan, facts=facts_by_id, frame_id="a4")
    # Reading pages now return ALSO members to More (owner D59). Inject an ALSO line so this
    # critic test still proves its contract without requiring the current form to print one.
    pages = [
        page.model_copy(
            update={"primitives": [p for p in page.primitives if p.item_id != "member"]}
        )
        for page in composed.pages
    ]
    sample = pages[0].primitives[0]
    also = sample.model_copy(update={"item_id": "member", "group_id": "also:principal:member"})
    pages[0] = pages[0].model_copy(update={"primitives": [*pages[0].primitives, also]})
    with_also = composed.model_copy(update={"pages": pages})
    mark = printed(with_also).get("member")
    assert mark is not None and mark.groups == {"also"}
    assert not [
        r
        for r in once(Context.of(with_also, plan, facts_by_id, load_style()))
        if r.code == "once.twice"
    ]
    # Put the same member back as its own row: counting ALSO must not hide a second print.
    row = sample.model_copy(update={"item_id": "member", "group_id": "rundown:news:member"})
    pages[0] = pages[0].model_copy(update={"primitives": [*pages[0].primitives, row]})
    doubled = composed.model_copy(update={"pages": pages})
    assert [
        r.code
        for r in once(Context.of(doubled, plan, facts_by_id, load_style()))
        if r.code == "once.twice"
    ] == ["once.twice"]


def test_the_plan_refuses_a_member_declared_twice() -> None:
    plan = edit(edition(*_pool(), source_desks=_desks()))
    written = plan.model_dump()
    principal = next(
        feature for feature in written["features"] if feature["item_id"] == "principal"
    )
    principal["also"].append(dict(principal["also"][0]))
    with pytest.raises(ValidationError):
        EditorialPlan.model_validate(written)


def test_at_most_three_members_print_and_the_rest_are_counted() -> None:
    reason = Reason(kind="editor", code="story_member", params={"principal_id": "p"})
    lines = tuple(
        AlsoLine(item_id=f"m{i}", headline=f"Headline {i}", source="Wire", reason=reason)
        for i in range(1, 5)
    )
    story = Story(
        "story-p",
        "p",
        ("p", "m1", "m2", "m3", "m4"),
        tuple((line.item_id, line.reason) for line in lines),
    )
    prepared = PreparedStories((story,), (facts("p"),), {}, {"p": lines})
    printed, whole, more = prepared.lines_for(["p"])
    assert [line.item_id for line in printed["p"]] == ["m1", "m2", "m3"]
    assert [line.item_id for line in whole["p"]] == [f"m{i}" for i in range(1, 5)]
    assert more == {"m4"}


def test_coverage_from_more_sources_is_a_capped_signal() -> None:
    assert story_rules.coverage_points(1) == 0
    assert story_rules.coverage_points(2) > 0
    cap = story_rules.coverage_points(2)
    assert story_rules.coverage_points(3) == 2 * cap
    assert story_rules.coverage_points(99) == story_rules.coverage_points(3)


def test_episode_catalogue_records_collapse_before_story_grouping() -> None:
    first = facts(
        "a", source="account1", kind="episode", series="Show", series_id="anilist-42", episode=3
    )
    second = facts(
        "b", source="account2", kind="episode", series="Show", series_id="anilist-42", episode=3
    )
    other = facts(
        "c", source="account1", kind="episode", series="Show", series_id="anilist-42", episode=4
    )
    # One series can state a different total: two records, not a catalogue duplicate.
    other_total = first.model_copy(update={"item_id": "e", "of": 24})
    untagged = facts("d", source="account1", series="Show")
    kept, merged = without_repeats([first, second, other, other_total, untagged])
    assert [item.item_id for item in kept] == ["a", "c", "e", "d"]
    assert merged == {"b": "a"}


def test_a_catalogue_record_from_two_accounts_is_one_item_even_without_an_episode() -> None:
    """AniList states a record id on articles too; the account never joins the key."""
    first = facts("a", source="account1", series="Show", series_id="anilist-42")
    second = facts("b", source="account2", series="Show", series_id="anilist-42")
    elsewhere = facts("c", source="account1", series="Other", series_id="anilist-99")
    kept, merged = without_repeats([first, second, elsewhere])
    assert [item.item_id for item in kept] == ["a", "c"]
    assert merged == {"b": "a"}


# --- The private corpus: ids and counts only -----------------------------------

requires_corpus = pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is absent")


@pytest.mark.slow
@requires_corpus
def test_the_live_day_prints_member_lines_with_keys_and_no_repeat() -> None:
    """D59: members return to More and print no ALSO line; each is accounted once.

    Printed on More only or named by a More refusal; ledger keys and numbered primitives hold.
    """
    from app.curated.dev import review
    from app.curated.dev.editors_read import editors_read
    from app.curated.styles import load_style
    from app.services.curated_compose import compose_plans

    day = next(entry for entry in review.real_day_plans() if entry[0] == "live-2026-11-16-desks")
    name, editorial, pool = day
    facts_by_id = {item.item_id: item for item in pool}
    members = [line.item_id for feature in editorial.features for line in feature.also]
    assert members, "the day states story members for More to hold"
    result = compose_plans(style=load_style(), editorial=editorial, facts=facts_by_id)
    for frame, page_plan in result.page_plans.items():
        ledger = page_plan.ledger
        assert ledger is not None, f"{name}/{frame} has no ledger"
        also = [
            primitive
            for page in page_plan.pages
            for primitive in page.primitives
            if (primitive.group_id or "").startswith("also:")
        ]
        assert not also, f"{name}/{frame} printed {len(also)} ALSO primitives (D59 removed them)"
        missing = [
            number.key
            for page in page_plan.pages
            for primitive in page.primitives
            for number in (primitive.numbers or ())
            if number.key not in ledger.numbers
        ]
        assert not missing, f"{name}/{frame}: {len(missing)} primitives name no ledger key"
        findings = editors_read(page_plan, editorial, facts_by_id)
        assert not [f for f in findings if f.get("detail_code") == "undeclared_also_member"]
        returned = {
            item_id
            for reason in page_plan.findings
            if reason.code == "also.returned"
            for item_id in str(reason.params.get("items") or "").split(",")
            if item_id
        }
        assert returned, f"{name}/{frame} states no also.returned reason"
        assert returned <= set(members), f"{name}/{frame} returned a non-member to More"
        for member in members:
            pages = [
                page
                for page in page_plan.pages
                if any(primitive.item_id == member for primitive in page.primitives)
            ]
            assert len(pages) <= 1, f"{name}/{frame}: {member} printed on {len(pages)} pages"
            if pages:
                assert pages[0].section == "more", (
                    f"{name}/{frame}: {member} printed outside More on page {pages[0].n}"
                )
            else:
                refused = [
                    reason
                    for reason in page_plan.findings
                    if reason.code.startswith("more.") and reason.params.get("item") == member
                ]
                assert refused, f"{name}/{frame}: {member} is neither in More nor refused by More"
            assert f"item.{member}.more" in ledger.numbers
            printed_minutes = ledger.numbers.get(f"item.{member}.printed")
            assert printed_minutes is not None and printed_minutes.item_ids == (member,)


def test_a_member_line_names_the_source_from_facts_not_the_feed_label() -> None:
    """The credit's name rule owns the ALSO source, never the owner's feed label."""
    reason = Reason(kind="editor", code="story_member", params={"principal_id": "principal"})
    principal = _story_item("principal", "src1")
    member = facts("member", source="src2", outlet="feeds").model_copy(
        update={"title": TITLE, "source_name": "arstechnica.com", "source_name_kind": "domain"}
    )
    story = Story("story", "principal", ("principal", "member"), (("member", reason),))
    lines = story_rules.also_lines(story, {"principal": principal, "member": member})
    assert lines[0].source == "arstechnica.com"


HEADLINE = "OpenAI board member worries an AI takeover would upend the industry"
SOURCE = "arstechnica.com"


def _also_item(headline: str, width_px: int):
    from app.curated.contracts.style import TypeScale
    from app.curated.flow import cuts_for
    from app.curated.flow.furniture.story_also import _line
    from app.curated.styles import load_style

    style = load_style()
    return _line(
        style,
        headline,
        SOURCE,
        None,
        "member",
        "principal",
        "ALSO",
        width_px,
        cuts_for(style),
        TypeScale(),
    )


def _credit_part(item):
    """The measured text part that carries the member's source."""
    return next(
        part
        for part in item.parts
        if part.type == "text" and any(SOURCE in line.text for line in part.lines)
    )


def test_a_member_headline_wraps_to_two_measured_lines_before_any_cut() -> None:
    """Two lines of the source's words beat a shortened one-line headline.

    Re-pinned by the token sheet (D5): the "Also" line is set in the sheet's type, which is
    wider than the 15 px the 240 px probe was measured at, so 240 px now needs the cut this
    test says comes only past two lines. 260 px is the narrowest measure at which the source's
    own words still fit in two lines (probed 240..340 in 20 px steps); the assertion is the
    same and the cut test below keeps its own 180 px.
    """
    item = _also_item(HEADLINE, 260)
    part = _credit_part(item)
    printed = " ".join(line.text for line in part.lines)
    assert len(part.lines) == 2, printed
    assert printed == f"{HEADLINE} · {SOURCE}", printed
    assert "…" not in printed, printed
    assert SOURCE in part.lines[-1].text, printed
    assert part.height_px == len(part.lines) * part.line_px
    assert item.height_px >= part.height_px


def test_a_member_headline_is_ellipsed_only_past_two_lines() -> None:
    """When two lines cannot hold it, the cut keeps the source's word order."""
    item = _also_item(HEADLINE, 180)
    part = _credit_part(item)
    printed = " ".join(line.text for line in part.lines)
    assert len(part.lines) <= 2, printed
    assert SOURCE in part.lines[-1].text, printed
    headline = printed.split(f" · {SOURCE}", 1)[0].strip()
    assert headline.endswith("…"), printed
    words = headline.removesuffix("…").split()
    assert words == HEADLINE.split()[: len(words)], printed
    assert words, printed


def test_the_also_block_opens_with_the_styles_separator_gap() -> None:
    """The label keeps the same gap above it that a block separator states."""
    from types import SimpleNamespace

    from app.curated.contracts.style import TypeScale
    from app.curated.flow import cuts_for
    from app.curated.flow.furniture.story_also import also_items
    from app.curated.styles import load_style

    pool = _pool()
    plan = edit(edition(*pool, source_desks=_desks()))
    feature = next(f for f in plan.features if f.item_id == "principal")
    style = load_style()
    state = SimpleNamespace(
        style=style,
        plan=plan,
        facts={item.item_id: item for item in pool},
        column_width=240,
        cuts=cuts_for(style),
        type_scale=TypeScale(),
    )
    items = also_items(state, feature)
    assert items, "the plan declares a member but the furniture prints nothing"
    assert items[0].kind == "gap", items[0]
    assert items[0].height_px == style.tokens.spacing_px[3]
    assert items[-1].kind != "gap"


@pytest.mark.slow
@requires_corpus
def test_no_also_prints_above_its_own_principal_body_on_any_corpus_plan() -> None:
    """Members come after the principal's last body or deck line, in the same flow."""
    from app.curated.dev import review
    from app.curated.styles import load_style
    from app.services.curated_compose import compose_plans

    style = load_style()
    for name, editorial, pool in review.real_day_plans():
        facts_by_id = {item.item_id: item for item in pool}
        composed = compose_plans(
            style=style, editorial=editorial, facts=facts_by_id, frames=("a4", "phone")
        )
        for frame, page_plan in composed.page_plans.items():
            rows = [primitive for page in page_plan.pages for primitive in page.primitives]
            for position, primitive in enumerate(rows):
                group = primitive.group_id or ""
                if not group.startswith("also:"):
                    continue
                principal = group.removeprefix("also:")
                below = [
                    later
                    for later in rows[position + 1 :]
                    if later.item_id == principal and later.role in ("body", "deck")
                ]
                assert not below, f"{name}/{frame}: ALSO precedes {len(below)} own body lines"
