"""Dynamic completeness against one real day: a plan and a compose load only stage-bound modules.

Split from `test_stages.py` because these two read the private corpus (`harness-local/corpus/real`)
and skip with the missing path when it is absent, while the source-closure tests always run.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # test helpers beside this file

import stages  # noqa: E402
from private_material import missing_file  # noqa: E402  # pyrefly: ignore[missing-import]

#: The captured day both tests read; `harness-local/` is untracked, so a fresh clone lacks it.
REAL_DAY = REPO / "harness-local" / "corpus" / "real" / "quiet-2026-11-10.json"
MISSING_REAL_DAY = missing_file(REAL_DAY)


@pytest.mark.skipif(MISSING_REAL_DAY is not None, reason=MISSING_REAL_DAY or "")
def test_a_real_plan_build_loads_nothing_outside_the_stages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dynamic completeness: the modules a real plan actually imports are all bound.

    A closure computed from source cannot see an `import` inside a function; `sys.modules` can.
    """
    from app.curated.probes import review

    review.one_day_edition("quiet-2026-11-10", desks=True)
    loaded = {name for name in sys.modules if name.startswith("app.curated")}
    assert loaded, "no engine module loaded: the check would pass over nothing"
    assert stages.uncovered(loaded) == set(), sorted(stages.uncovered(loaded))


@pytest.mark.skipif(MISSING_REAL_DAY is not None, reason=MISSING_REAL_DAY or "")
def test_a_real_compose_loads_nothing_outside_the_stages() -> None:
    """The composer's completeness: what one real compose *newly* imports is bound by its key.

    A compose also builds the plan under the test's feet, so the check is on the modules the
    composition itself pulls in: a lazy `import` inside a compose path is exactly what a source
    closure cannot see, and a stale compose is the worst failure the reel can have.
    """
    from app.curated.critic.rhythm import score as rhythm_score
    from app.curated.flow import book
    from app.curated.probes import review
    from app.curated.styles import load_style

    _day, plan, pool = next(
        one for one in review.real_day_plans() if one[0] == "quiet-2026-11-10-desks"
    )
    before = set(sys.modules)  # a snapshot of the module objects already loaded
    paper = book.compose(
        style=load_style(),
        plan=plan,
        facts={item.item_id: item for item in pool},
        frame_id="a4",
        judge=rhythm_score,
    )
    assert paper.pages, "no paper composed: the check would pass over nothing"
    loaded = {name for name in sys.modules if name.startswith("app.curated")}
    new = loaded - before
    # Positive control: the check bites on a name no stage binds, so a pass over `loaded` means
    # something. (`new` may be empty when an earlier test already imported the composer.)
    assert stages.uncovered({"app.curated.flow.no_such_module"}) == {
        "app.curated.flow.no_such_module"
    }
    assert loaded
    assert stages.uncovered(loaded) == set(), sorted(stages.uncovered(loaded))
    assert stages.uncovered(new, only=("compose",)) == set(), sorted(
        stages.uncovered(new, only=("compose",))
    )
