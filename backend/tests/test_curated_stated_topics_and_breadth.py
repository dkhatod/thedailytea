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
    rooms = {"practical": "usual"}  # the reader opens the desk, exactly like Long reads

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
    """`practical` ships hidden, like Long reads: a paper that never asks for it is unchanged."""
    style = load_style("magazine")
    assert "practical" not in {row.id for row in open_desks(style)}
    assert "practical" in {row.id for row in open_desks(style, {"practical": "usual"})}
