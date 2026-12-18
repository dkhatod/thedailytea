"""The corpus page cache pays one compose per day, and hands out a page a test may mutate.

The cost this owns: one plain a4 `compose` of a captured day is 0.1-55 s (measured 2026-12-13,
`evidence/corpus-econ/DESIGN.md`), a full 30-day pass is 430-520 s, and `--dist loadfile` gives
every test file its own process, so `live-2026-11-16` (54.85 s) is paid by the 32 files that name
it. The cheap days below are the fixture: `watching-2026-11-28` composes in 0.09 s, so these
tests prove the mechanism without paying the cost the mechanism removes.
"""

from __future__ import annotations

import pytest

from app.curated.flow import book, cuts_for
from app.curated.probes.review import CORPUS, real_day_plans
from app.curated.styles import load_style
from tests.compose_cache import day_page

pytestmark = pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is absent")

#: The day that composes fastest, so the count is the evidence and the clock is not.
CHEAP_DAY = "watching-2026-11-28"


def _entry(day: str = CHEAP_DAY):
    return next(one for one in real_day_plans() if one[0] == day)


def _counted(monkeypatch) -> list[int]:
    """Count real composer calls by delegating to it: no mock, the count is the only change."""
    calls: list[int] = []
    original = book.compose

    def compose(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(book, "compose", compose)
    return calls


def test_the_same_day_is_composed_once_in_a_process(monkeypatch, tmp_path) -> None:
    """Two readers of one day pay one compose, and the second page is the first one."""
    calls = _counted(monkeypatch)
    style = load_style()
    cuts = cuts_for(style)
    entry = _entry()

    first = day_page(entry, style=style, cuts=cuts, cache_dir=tmp_path / "pages")
    second = day_page(entry, style=style, cuts=cuts, cache_dir=tmp_path / "pages")

    assert len(calls) == 1, f"{len(calls)} composes for one day"
    assert first.model_dump(mode="json") == second.model_dump(mode="json")


def test_a_mutated_page_does_not_poison_the_next_reader(monkeypatch, tmp_path) -> None:
    """A test that edits the page it was handed cannot change what the next test reads."""
    from tests import compose_cache

    style = load_style()
    cuts = cuts_for(style)
    entry = _entry()
    pages = tmp_path / "pages"

    first = day_page(entry, style=style, cuts=cuts, cache_dir=pages)
    clean = first.model_dump(mode="json")
    first.pages.pop()
    first.pages[0].primitives.clear()
    assert first.model_dump(mode="json") != clean, "the test did not actually mutate the page"

    second = day_page(entry, style=style, cuts=cuts, cache_dir=pages)
    assert second.model_dump(mode="json") == clean, "the cache handed out the mutated page"
    assert first is not second, "the same object was handed out twice"
    assert compose_cache._MEMO, "the page was never memoised, so this proved nothing"


def test_a_compose_the_cache_cannot_key_is_refused(tmp_path) -> None:
    """`variants`, `goodbye` and `cut_ends` change the page and are not in the key: refuse them.

    A caller that needs one is testing the composer's own search, not reading a settled page,
    and a shared page keyed only by (day, style, frame) would be silently wrong for it.
    """
    entry = _entry()
    style = load_style()
    pages = tmp_path / "pages"
    # One call per parameter, not `**{parameter: value}`: a heterogeneous dict unpacks to a union no
    # checker can assign to `**refused: object` (pyrefly bad-argument-type, 13 Dec).
    with pytest.raises(TypeError, match="variants"):
        day_page(entry, style=style, cache_dir=pages, variants=())
    with pytest.raises(TypeError, match="goodbye"):
        day_page(entry, style=style, cache_dir=pages, goodbye="x")
    with pytest.raises(TypeError, match="cut_ends"):
        day_page(entry, style=style, cache_dir=pages, cut_ends={})


def test_a_torn_cache_entry_is_a_miss_not_a_failure(monkeypatch, tmp_path) -> None:
    """A half-written entry costs one compose; it never fails a fixture (`cached_plans`' rule).

    The memo is emptied first because a torn entry is what a *second process* meets: this test
    models the second reader, not a second call in the same one.
    """
    from tests import compose_cache

    calls = _counted(monkeypatch)
    style = load_style()
    cuts = cuts_for(style)
    entry = _entry()
    pages = tmp_path / "pages"

    first = day_page(entry, style=style, cuts=cuts, cache_dir=pages)
    torn_entries = list(pages.rglob("*.pkl"))
    assert torn_entries, "nothing was written to the disk layer, so this proved nothing"
    for torn in torn_entries:
        torn.write_bytes(b"\x80\x04 truncated")
    compose_cache._MEMO.clear()
    second = day_page(entry, style=style, cuts=cuts, cache_dir=pages)

    assert len(calls) == 2, f"{len(calls)} composes, expected a miss then a rebuild"
    assert second.model_dump(mode="json") == first.model_dump(mode="json")


def test_a_judged_day_is_keyed_by_its_judge(monkeypatch, tmp_path) -> None:
    """A judged pass is a different page: two judges never share one, one judge is paid once."""
    from app.curated.critic.rhythm import score

    calls = _counted(monkeypatch)
    style = load_style()
    cuts = cuts_for(style)
    entry = _entry()
    pages = tmp_path / "pages"

    day_page(entry, style=style, cuts=cuts, cache_dir=pages, judge=score)
    day_page(entry, style=style, cuts=cuts, cache_dir=pages, judge=score)
    day_page(entry, style=style, cuts=cuts, cache_dir=pages)
    assert len(calls) == 2, f"{len(calls)} composes: the judge and the plain pass are two pages"
