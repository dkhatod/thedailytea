"""The corpus fixture, read once: the settled plans and one composed page per day.

The page half owns this cost (`evidence/corpus-econ/DESIGN.md`): one plain a4 `compose` of a
captured day costs 0.1-55 s and a full 30-day pass 430-520 s; `--dist loadfile` gives each test
file its own process, so `live-2026-11-16` (54.85 s) is paid again by each of the 32 files that
name it. An in-process memo alone cannot reach that, which is why `day_page` has two layers
behind one key.

The plan half owns `real_days()`: `review._real_days()` is the uncached sibling of the cached
`real_day_plans()`, and one file called it twice inside one run and paid 123.06 s of its 128.69 s
for it. It is memoised here rather than decorated in `review.py` because that file sits exactly
at its recorded budget (699 lines, budget 699, `scripts/size_budgets.json`) and a one-line
`@cache` there fails `make check-sizes`; the win is identical, because the memo was to be
process-scoped only.

The key is the reviewed `probes.real_cache.cached_plans` scheme, one stage narrower: the corpus
file's own sha, the measured overlay's, the style, and the two engine stages a page passes
through (`plan` includes `facts`), plus this file's bytes and the two parameters that pick the page
(`frame_id`, the judge). Layer 2 is a pickle beside the cached plans, so a second process reads
the first one's page. A torn entry is a miss, never a failed fixture: the `cached_plans` rule.

What this deliberately refuses: `variants`, `goodbye`, `cut_ends` and a non-default `strict`
change the printed page and are not in the key. A caller that needs one is testing the
composer's own search, not reading a settled page, and gets a `TypeError` rather than a
silently wrong shared page. The same reason makes a monkeypatching test unsafe here: if a test
observes the composer through a patched global (`arrange._search_crowned`,
`PageFiller._measure`), a cache hit skips the observation and its assertion becomes vacuous.
Those tests are named in `test_corpus_compose_cache_guard.ALLOWED` and keep composing.
"""

from __future__ import annotations

import contextlib
import hashlib
import pickle
from collections.abc import Callable, Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style
from app.curated.flow import book
from app.curated.probes import real_cache, review
from app.curated.probes.review import CORPUS, MEASURED, REFETCHED

#: A `real_day_plans()` entry: the day's name, its settled plan and its immutable fact pool.
Entry = tuple[str, EditorialPlan, Sequence[ItemFacts]]

_PAGES = real_cache.COMPOSE_CACHE / "pages"
#: The memo is a cache of one directory's contents, so a caller naming another directory reads
#: its own bucket. That is what lets a test hand in `tmp_path` without seeing a neighbour's page.
_MEMO: dict[tuple[str, str], PagePlan] = {}


@cache
def real_days() -> Sequence[Entry]:
    """Every captured day's legacy plan, built once per process (60-63 s a build, measured).

    What makes the memo safe, in the terms that could break it: the corpus roots are resolved at
    import and the captured files are read-only, so a corpus edit cannot land under a live
    entry, and this memo has no disk entry on purpose, so a corpus edit inside a run is still a
    miss. No test patches it: the fixtures that need an edited day build one themselves. The
    plans and fact lists handed back are shared and therefore read-only; a caller that wants to
    change one copies it first, as `day_page` does.
    """
    return review._real_days()


def day_page(
    entry: Entry,
    *,
    style: Style,
    cuts: Mapping[str, Any] | None = None,
    frame_id: str = "a4",
    judge: Callable[..., Any] | None = None,
    strict: bool = True,
    cache_dir: Path | None = None,
    **refused: object,
) -> PagePlan:
    """`compose` of one corpus day, paid once, returned deep-copied.

    `entry` is the triple `real_day_plans()` yields, so a loop cannot pass a plan without
    naming the day it came from. The copy is 0.029 s against the 60.648 s compose it replaces
    (measured on `live-2026-11-16`), so a test that edits its page cannot reach a neighbour.
    """
    if refused:
        name = next(iter(refused))
        raise TypeError(
            f"`{name}` changes the page and is not in the cache key: compose it directly"
        )
    if not strict:
        raise TypeError("a non-default `strict` changes the page and is not in the cache key")
    key = _key(entry, style=style, frame_id=frame_id, judge=judge)
    if key is None:
        return _compose(
            entry, style=style, cuts=cuts, frame_id=frame_id, judge=judge, strict=strict
        )

    pages = cache_dir if cache_dir is not None else _PAGES
    bucket = (key, str(pages))
    cached = _MEMO.get(bucket)
    if cached is not None:
        return cached.model_copy(deep=True)

    entry_path = pages / f"{key}.pkl"
    page = _read(entry_path)
    if page is None:
        page = _compose(
            entry, style=style, cuts=cuts, frame_id=frame_id, judge=judge, strict=strict
        )
        _write(entry_path, page)
    _MEMO[bucket] = page
    return page.model_copy(deep=True)


def _compose(
    entry: Entry,
    *,
    style: Style,
    cuts: Mapping[str, Any] | None,
    frame_id: str,
    judge: Callable[..., Any] | None,
    strict: bool,
) -> PagePlan:
    name, plan, pool = entry
    del name
    return book.compose(
        style=style,
        plan=plan.model_copy(deep=True),
        facts={item.item_id: item for item in pool},
        cuts=cuts,
        frame_id=frame_id,
        judge=judge,
        strict=strict,
    )


def _judge_name(judge: Callable[..., Any] | None) -> str:
    """The judge's own name, or a refusal: two lambdas share a qualname and would share a page."""
    if judge is None:
        return "none"
    name = f"{getattr(judge, '__module__', '?')}.{getattr(judge, '__qualname__', '?')}"
    if "<lambda>" in name:
        raise TypeError(f"a lambda judge has no stable name to key on: {name}")
    return name


def _key(
    entry: Entry,
    *,
    style: Style,
    frame_id: str,
    judge: Callable[..., Any] | None,
) -> str | None:
    """The reviewed `cached_plans` key, or `None` for a plan with no corpus file to key on."""
    name = entry[0]
    day = name.removesuffix("-refetched-desks").removesuffix("-desks")
    source = next(
        (root / f"{day}.json" for root in (CORPUS, REFETCHED) if (root / f"{day}.json").is_file()),
        None,
    )
    if source is None:
        return None  # a test's synthetic day has no input to bind; compose it every time
    helper = real_cache._compose_days()
    overlay = helper.measured_overlay(MEASURED, day)
    return helper.input_key(
        day=day,
        engine_sha=(
            f"{helper.stages.key('plan')}:{helper.stages.key('compose')}:{_own_sha()}"
            f":page:{frame_id}:{_judge_name(judge)}"
        ),
        corpus_sha256=helper.file_sha256(source),
        overlay_sha256=helper.file_sha256(overlay) if overlay is not None else None,
        style_sha256_value=real_cache.style_hash(style),
        desks=name.endswith("-desks"),
    )


def _own_sha() -> str:
    """This file's bytes: the code that shapes a cached page belongs in its key."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _read(path: Path) -> PagePlan | None:
    if not path.is_file():
        return None
    try:
        page = pickle.loads(path.read_bytes())  # noqa: S301 - local, key-bound cache
    except (OSError, ValueError, TypeError, AttributeError, pickle.UnpicklingError):
        return None
    return page if isinstance(page, PagePlan) else None


def _write(path: Path, page: PagePlan) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # A cache that cannot write is a slower run, not a failed fixture.
    with contextlib.suppress(OSError):
        real_cache._compose_days().atomic_write_bytes(path, pickle.dumps(page))
