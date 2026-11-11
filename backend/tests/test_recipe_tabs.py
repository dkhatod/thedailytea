"""One open page, held for one reader, and forgotten without ceremony.

A tab is a cache: bounded in time, in count and in bytes. These tests treat losing
it as normal, because the desk does.
"""

from __future__ import annotations

import uuid

from app.services.recipe_tabs import PageTabs


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _tabs(**kwargs: object) -> tuple[PageTabs, Clock]:
    clock = Clock()
    return PageTabs(clock=clock, **kwargs), clock  # type: ignore[arg-type]


def test_a_page_is_held_for_the_reader_who_opened_it() -> None:
    tabs, _clock = _tabs()
    reader = uuid.uuid4()
    token = tabs.open(user_id=reader, url="https://example.com/", status=200, html="<p>x</p>")
    assert token
    tab = tabs.read(user_id=reader, token=token or "")
    assert tab is not None
    assert tab.url == "https://example.com/"


def test_another_reader_cannot_redeem_a_token() -> None:
    tabs, _clock = _tabs()
    token = tabs.open(user_id=uuid.uuid4(), url="https://example.com/", status=200, html="<p>x</p>")
    assert tabs.read(user_id=uuid.uuid4(), token=token or "") is None


def test_a_page_older_than_the_ttl_is_gone() -> None:
    tabs, clock = _tabs(ttl_s=60.0)
    reader = uuid.uuid4()
    token = tabs.open(user_id=reader, url="https://example.com/", status=200, html="<p>x</p>")
    clock.now += 61.0
    assert tabs.read(user_id=reader, token=token or "") is None


def test_a_page_that_is_too_big_is_not_held() -> None:
    tabs, _clock = _tabs(max_bytes=32)
    token = tabs.open(user_id=uuid.uuid4(), url="https://example.com/", status=200, html="x" * 64)
    assert token is None


def test_one_reader_keeps_only_a_few_pages_open() -> None:
    tabs, _clock = _tabs(max_tabs_per_user=2)
    reader = uuid.uuid4()
    tokens = [
        tabs.open(user_id=reader, url=f"https://example.com/{n}", status=200, html="<p>x</p>")
        for n in range(3)
    ]
    assert tabs.read(user_id=reader, token=tokens[0] or "") is None, "the oldest is dropped"
    assert tabs.read(user_id=reader, token=tokens[2] or "") is not None


def test_the_worker_holds_a_bounded_number_of_pages() -> None:
    tabs, _clock = _tabs(max_tabs=2, max_tabs_per_user=2)
    reader = uuid.uuid4()
    first = tabs.open(user_id=reader, url="https://one.example/", status=200, html="<p>1</p>")
    tabs.open(user_id=reader, url="https://two.example/", status=200, html="<p>2</p>")
    other = tabs.open(
        user_id=uuid.uuid4(), url="https://three.example/", status=200, html="<p>3</p>"
    )
    assert tabs.read(user_id=reader, token=first or "") is None
    assert other is not None
