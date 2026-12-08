"""A stage binds the files it reads, and no others: the compose cache's invalidation graph.

The cache used to key on every file under `app/curated`, so editing a paragraph breaker in `flow/`
rebilled the facts build and the editor's plans — 102 s of a cold pass, on every engine edit. These
tests pin the two halves of the fix: the plan layer binds no file of the composer, and a real plan
build loads no module outside the stages (a dynamic import the graph cannot see is a stale cache).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))

import stages  # noqa: E402

CURATED = REPO / "backend" / "app" / "curated"


def test_every_stage_is_closed_under_its_own_imports() -> None:
    """A module in a stage that imports a module outside it would go stale undetected."""
    for name in stages.STAGES:
        bound = set(stages.files(name))
        for one in stages.files(name):
            if one.suffix != ".py":
                continue
            outside = stages._imports(one) - bound
            assert not outside, f"{name}: {one.name} imports {sorted(x.name for x in outside)}"


def test_a_flow_edit_cannot_move_the_plan_key() -> None:
    """The bar of the set: the composer's files must not be in the plan layer's closure."""
    composer = [
        one
        for one in stages.files("plan")
        if one.relative_to(CURATED).parts[0] in {"flow", "critic", "typeset"}
    ]
    assert composer == [], [str(one.relative_to(REPO)) for one in composer]


def test_the_plan_layer_still_binds_the_facts_it_reads() -> None:
    """The empty-case control: a closure that binds nothing would also pass the test above."""
    facts = [one for one in stages.files("plan") if one.relative_to(CURATED).parts[0] == "facts"]
    editor = [one for one in stages.files("plan") if one.relative_to(CURATED).parts[0] == "editor"]
    assert facts and editor, (len(facts), len(editor))


def test_the_composer_binds_what_the_plan_layer_does_not() -> None:
    """The difference is what a flow edit rebills: whole papers, not plans."""
    plan_only = set(stages.files("plan"))
    compose_only = set(stages.files("compose")) - plan_only
    assert compose_only, "the composer binds nothing the plan layer does not"
    assert all(one.suffix == ".py" or one.suffix == ".json" for one in compose_only)


@pytest.mark.parametrize("name", stages.STAGES)
def test_the_shared_data_is_bound_by_every_stage(name: str) -> None:
    """`contracts/page_roles.json` is read by all three stages; it must never fall out of a key."""
    uniforms = [one for one in stages.files(name) if one.name == "page_roles.json"]
    assert len(uniforms) == 1, [one.name for one in stages.files(name)]


def test_the_bundle_key_covers_both_its_stages() -> None:
    """A bundle composes a plan: a plan edit must rebill it, a composer edit too."""
    assert stages.bundle_key() == f"{stages.key('plan')}:{stages.key('compose')}"
    assert stages.key("plan") != stages.key("compose")


def test_a_real_plan_build_loads_nothing_outside_the_stages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Dynamic completeness: the modules a real plan actually imports are all bound.

    A closure computed from source cannot see an `import` inside a function; `sys.modules` can.
    """
    from app.curated.dev import review

    review.one_day_edition("quiet-2026-11-10", desks=True)
    loaded = {name for name in sys.modules if name.startswith("app.curated")}
    assert loaded, "no engine module loaded: the check would pass over nothing"
    assert stages.uncovered(loaded) == set(), sorted(stages.uncovered(loaded))


def test_a_real_compose_loads_nothing_outside_the_stages() -> None:
    """The composer's completeness: what one real compose *newly* imports is bound by its key.

    A compose also builds the plan under the test's feet, so the check is on the modules the
    composition itself pulls in: a lazy `import` inside a compose path is exactly what a source
    closure cannot see, and a stale compose is the worst failure the reel can have.
    """
    from app.curated.critic.rhythm import score as rhythm_score
    from app.curated.dev import review
    from app.curated.flow import book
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


def test_the_composer_s_own_source_moves_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cache trusts a key, so the key must cover the code that writes the bundle.

    `stages.py` walks `backend/app/curated` only, and the reel's composer is not under it: on
    30 November the compose cache served a bundle for a key that had not moved while the code
    that wrote it had changed (`main-article` EVIDENCE-13: heavy-14 phone, 12 pages then 13).
    """
    import compose_days  # the reel's module, on this file's path

    before = compose_days.engine_key()
    assert str(compose_days.__file__) in {str(one) for one in compose_days.COMPOSER_FILES}

    same_dir = tmp_path / "same"
    same_dir.mkdir()
    same = same_dir / "compose_days.py"
    same.write_text(Path(str(compose_days.__file__)).read_text())
    monkeypatch.setattr(compose_days, "COMPOSER_FILES", (same,))
    assert compose_days.engine_key() == before, "the same code must reuse a cached bundle"

    changed = tmp_path / "changed"
    changed.mkdir()
    written = changed / "compose_days.py"
    written.write_text(Path(str(compose_days.__file__)).read_text() + "\n# a changed composer\n")
    monkeypatch.setattr(compose_days, "COMPOSER_FILES", (written,))
    assert compose_days.engine_key() != before, "a changed composer must not reuse a bundle"
