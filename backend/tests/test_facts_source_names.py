"""The publisher a printed byline names, from the day's own words (RULING-NEWS, 1 Dec 2026).

Measured on the 1 Dec day: 23 The Verge items state "The Verge" and 29 state only their
address, so one paper printed "The Verge" and "theverge.com"; Hacker News states its own feed
title on Wired's story, and the byline named an aggregator and a submitter. One module states
the two readings (`facts.source_names`), and these four tests are its falsifiers.
"""

from __future__ import annotations

from app.curated.facts import build_facts
from tests.test_curated_facts import rss, version


def test_a_day_states_one_name_for_one_address() -> None:
    """Any item of the day that states the address's publisher names it for all its items."""
    from app.curated.facts.source_names import names_by_host

    stated = rss(source_name="The Verge")
    silent = rss(source_name=None)
    stated_version = version("rss", stated, url="https://www.theverge.com/a")
    silent_version = version("rss", silent, url="https://www.theverge.com/b")
    named = names_by_host([stated_version, silent_version])
    assert named == {"theverge.com": "The Verge"}
    facts = build_facts(silent_version, named_hosts=named)
    assert (facts.source_name, facts.source_name_kind) == ("The Verge", "stated")


def test_without_the_day_a_silent_item_prints_its_address() -> None:
    """Negative control: no statement exists, so the address prints and no author does."""
    facts = build_facts(version("rss", rss(source_name=None), url="https://www.theverge.com/b"))
    assert (facts.source_name, facts.source_name_kind) == ("theverge.com", "domain")


def test_an_aggregators_name_is_a_via_not_the_publisher() -> None:
    """Hacker News states its own title on Wired's story: the story's publisher is Wired's."""
    payload = rss(source_name="Hacker News: Front Page", author="Brajeshwar")
    payload["url"] = "https://www.wired.com/story/nvidia-was-in-trouble/"
    facts = build_facts(version("rss", payload, url="https://www.wired.com/story/nvidia/"))
    assert (facts.source_name, facts.source_name_kind) == ("wired.com", "domain")
    from app.curated.flow.main_article import printed_credit

    assert printed_credit(facts) == "wired.com"


def test_a_stated_publisher_names_its_own_address() -> None:
    """The gate reads an address, not a word list: "BBC News" names bbc.co.uk."""
    facts = build_facts(version("rss", rss(source_name="BBC News"), url="https://www.bbc.co.uk/x"))
    assert (facts.source_name, facts.source_name_kind) == ("BBC News", "stated")
