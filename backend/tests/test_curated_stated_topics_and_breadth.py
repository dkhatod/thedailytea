"""A stated topic claims a section, breadth counts newsrooms, and a shape routes (ADR-0134).

Four rules, one seam. Each test names the rule it holds, because every one of them is the reason
two first-party sources route today with no engine line:

  1. a source states its topic words, and the builder normalises them the one way;
  2. a cluster counts **distinct publishers**, never one publisher's entries;
  3. `has` is exact membership, and `in` stays the substring test an existing row relies on;
  4. a shape claim and a topic claim route real payloads, proved on `desk_for`, not on a mock.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import Reason
from app.curated.contracts.form_route import FormPredicate, passes_predicate, resolve_fact
from app.curated.editor.desks import desk_for, open_desks
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style

AT = datetime(2026, 12, 3, 7, 0, tzinfo=UTC)

RECIPE: dict[str, object] = {
    "body": [{"kind": "paragraph", "text": "A slow braise for a cold night."}],
    "summary": "A slow braise for a cold night.",
    "shape": "procedure",
    "steps": ["Brown the beef.", "Add the onions.", "Braise for three hours."],
    "ingredients": ["800 g beef shin", "2 onions"],
    "tools": ["A heavy pot"],
    "yield": "4 servings",
    "image": {"url": "https://food.example/braise.jpg"},
}

NEWS: dict[str, object] = {
    "title": "A power station reopens after eleven years",
    "url": "https://news.google.com/rss/articles/CBMiabc",
    "summary": "The grid operator says the plant returns in March.",
    "topics": ["World", "  business ", "WORLD", "not a topic!"],
    "coverage": {
        # One newsroom files three times; the count is newsrooms, not filings.
        "outlets": ["Reuters", "BBC", "reuters", "DW"],
        "position": 3,
    },
    "published_at": "2026-12-03T09:10:00+00:00",
}


def version(plugin_id: str, payload: dict[str, object], outlet: str) -> StoredVersion:
    return StoredVersion(
        item_id=f"{plugin_id}-1",
        version_id=f"{plugin_id}-1@1",
        source_id=f"{plugin_id}-src",
        plugin_id=plugin_id,
        type="article",
        payload=payload,
        title=str(payload.get("title") or "A slow braise"),
        url=str(payload.get("url") or "https://food.example/braise"),
        outlet=outlet,
    )


def test_a_source_states_its_topics_and_the_builder_normalises_them_the_one_way() -> None:
    """Lower case, one hyphen for a space, each word once; a word that is not one is dropped."""
    facts = build_facts(version("google_news", NEWS, "Google News · World"))
    assert facts.topics == ("world", "business")


def test_a_cluster_counts_distinct_publishers_never_one_publishers_entries() -> None:
    """Reuters filed three times in the payload; the fact is four publishers, not six."""
    facts = build_facts(version("google_news", NEWS, "Google News · World"))
    assert facts.coverage is not None
    assert facts.coverage.outlets == ("Reuters", "BBC", "DW")
    assert resolve_fact("facts.coverage.count", [facts], ()) == 3
    assert facts.coverage.position == 3


def test_a_malformed_cluster_is_not_coverage() -> None:
    """A page never prints a cluster the source did not state, so a bad block is refused."""
    payload = dict(NEWS, coverage={"outlets": [], "position": 1})
    assert build_facts(version("google_news", payload, "Google News")).coverage is None


def test_has_is_exact_membership_while_in_stays_the_substring_test() -> None:
    """`art` must not match `earth`, and a tuple must not match by its repr (ADR-0134 §1.2)."""
    facts = build_facts(version("google_news", NEWS, "Google News · World"))
    topics = resolve_fact("facts.topics", [facts], ())
    assert passes_predicate(FormPredicate(path="facts.topics", op="has", value="world"), topics)
    assert not passes_predicate(FormPredicate(path="facts.topics", op="has", value="art"), topics)
    # The op an existing row relies on keeps its meaning: a substring test over the value.
    earth = FormPredicate(path="facts.topics", op="in", value="art")
    assert passes_predicate(earth, ["earth"])


def test_a_shape_claim_routes_a_recipe_and_a_topic_claim_routes_wire_copy() -> None:
    """Both routes are style data: no engine file names `web_recipe` or `google_news`."""
    style = load_style("magazine")
    rooms = {"practical": "usual"}

    desk, reason = desk_for(
        build_facts(version("web_recipe", RECIPE, "A food page")),
        {},
        HOUSE_RULE,
        style,
        rooms=rooms,
    )
    assert (desk, reason.code) == ("practical", "desk.shape")

    desk, reason = desk_for(
        build_facts(version("google_news", NEWS, "Google News · World")),
        {},
        HOUSE_RULE,
        style,
        rooms=rooms,
    )
    assert (desk, reason.code) == ("world", "desk.topic")

    # The same wire copy with no stated topic falls to its kind, and the reason says so.
    payload = {key: one for key, one in NEWS.items() if key != "topics"}
    desk, reason = desk_for(
        build_facts(version("google_news", payload, "Google News · Business")),
        {},
        HOUSE_RULE,
        style,
        rooms=rooms,
    )
    assert (desk, reason.code) == ("news", "desk.kind")


def test_an_unopened_opt_in_desk_changes_no_paper() -> None:
    """`long_reads` ships hidden: a paper that never asks for it is unchanged.

    `practical` opened by default (DK0557): a recipe a reader follows prints without a setting.
    """
    style = load_style("magazine")
    assert "long_reads" not in {row.id for row in open_desks(style)}
    assert "long_reads" in {row.id for row in open_desks(style, {"long_reads": "usual"})}
    assert "practical" in {row.id for row in open_desks(style)}


# --- breadth prices a story (ADR-0134 §1.4) -------------------------------------------


def _edition(item: object):
    """One item's edition, so a signal can be measured without a day's paper."""
    from datetime import date

    from app.curated.editor import DEFAULT_PRESET, PRESETS, Edition

    return Edition(
        edition_id="e1",
        date=date(2026, 12, 3),
        pool=[item],  # type: ignore[list-item]
        reader_name="a reader",
        facts_version="v1",
        preset=PRESETS[DEFAULT_PRESET],
    )


def _breadth(outlets: int, *, weight: int = 24, cap: float | None = 3) -> tuple[int, Reason | None]:
    """What the breadth term pays for a story `outlets` newsrooms filed, and its reason."""
    from app.curated.contracts.bid_terms import BidTerm
    from app.curated.editor.signals import breadth

    item = build_facts(
        version(
            "google_news",
            {**NEWS, "coverage": {"outlets": [f"Outlet {n}" for n in range(outlets)]}},
            "Google News",
        )
    )
    return breadth(
        item,
        _edition(item),
        30,
        BidTerm(term_id="signal.breadth", measure="breadth", weight=weight, cap=cap),
    )


def test_breadth_is_the_square_root_of_newsrooms_under_a_cap() -> None:
    """Four newsrooms is 2 of 3, nine is the cap: the second is worth more than the ninth."""
    four, reason = _breadth(4)
    nine, _ = _breadth(9)
    one, _ = _breadth(1)
    assert one < four < nine, "more newsrooms is always more, and never without a ceiling"
    assert four == round(24 * 2 / 3), "the term is sqrt(outlets), scaled to the row's price"
    assert nine == 24, "no story earns more than the row's whole weight"
    assert reason is not None and reason.code == "breadth"
    assert reason.params == {"outlets": 4, "term": "2.0", "cap": "3.0"}


def test_the_breadth_row_is_the_parameter_and_not_a_python_constant() -> None:
    """One row changes what dominance is worth: a bigger cap, a different price."""
    without, _ = _breadth(9, cap=3.0)
    generous, _ = _breadth(9, cap=9.0)
    heavier, _ = _breadth(4, weight=48)
    assert generous < without, "a bigger ceiling spends the same weight on more newsrooms"
    assert heavier == round(48 * 2 / 3), "the price is the row's weight"


def test_a_story_that_states_no_coverage_bids_nothing() -> None:
    """The term is the source's own fact. No fact, no points, and no invented sentence."""
    from app.curated.contracts.bid_terms import BidTerm
    from app.curated.editor.signals import breadth

    item = build_facts(version("feeds", RECIPE, "The Example"))
    points, reason = breadth(
        item,
        _edition(item),
        30,
        BidTerm(term_id="signal.breadth", measure="breadth", weight=24, cap=3),
    )
    assert (points, reason) == (0, None)


# --- the ledger prints the newsrooms (ADR-0134 §1.4) ------------------------------------


def _ledger(outlets: list[str], style: object | None = None) -> str:
    """The line a wire row prints for a story `outlets` newsrooms filed."""
    from app.curated.flow.item_lengths import item_words

    chosen = style or load_style()
    item = build_facts(
        version(
            "google_news",
            {**NEWS, "coverage": {"outlets": outlets} if outlets else {}},
            "Google News",
        )
    )
    return str(item_words(chosen, item)["item.coverage"])  # type: ignore[arg-type]


def test_the_ledger_is_a_list_of_newsrooms_and_the_style_spends_the_names() -> None:
    """`From Reuters · Also AP, BBC, Al Jazeera +11`: the ADR's own sentence, from rows.

    Two numbers are data: how many names print before the count (`coverage.names`) and the
    sentence itself. A reader can check the line, which is why ADR-0112 §6b wants a list and not
    a callout.
    """
    many = ["Reuters", "AP", "BBC", "Al Jazeera"] + [f"Outlet {n}" for n in range(11)]
    assert _ledger(many) == "From Reuters · Also AP, BBC, Al Jazeera +11"
    assert _ledger(["Reuters", "AP"]) == "From Reuters · Also AP"
    assert _ledger(["Reuters"]) == "Filed by Reuters", "one newsroom is not an 'also'"
    assert _ledger([]) == "", "no stated coverage prints no line at all"


def test_the_ledger_spends_names_by_a_row_and_not_by_a_constant() -> None:
    """The parameter test: one row changes how many names the line prints."""
    many = ["Reuters", "AP", "BBC", "Al Jazeera"] + [f"Outlet {n}" for n in range(11)]
    tight = load_style().model_copy(
        update={"labels": {**load_style().labels, "coverage.names": "1"}}
    )
    assert _ledger(many, tight) == "From Reuters · Also AP +13"


def test_the_wire_row_takes_no_room_when_the_source_states_no_coverage() -> None:
    """An absent fact prints nothing and takes no space: the row's own `requires` states it."""
    block = load_style().blocks["brief-row"]
    ledger = next(
        one
        for one in block.primitives[0].children
        if getattr(one, "text", None) == "{item.coverage}"
    )
    assert ledger.requires, "the line is stated as owed to a fact, so it can be absent"
    assert ledger.requires[0].path == "facts.coverage.outlets"
