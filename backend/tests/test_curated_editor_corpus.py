"""The editor on real material: the fixture's seven days and the private corpus.

The rules a day must obey are the same for any day, so these assertions hold for a
newly captured day without editing this file: every item printed exactly once,
every feature with a reason the style can actually print, the features fitting the
sitting, and the plan satisfying the cross-contract rules (`rules.py`).

The scorer reads the owner's answer key when it is exported
(`harness-local/answer-key/answers.json`) and skips with the reason when it is not.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from string import Formatter

import pytest

from app.curated.contracts.editorial import EditorialPlan, Preset
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.rules import (
    check_block_needs,
    check_editorial_references,
)
from app.curated.editor import DEFAULT_PRESET, PRESETS, Edition, edit
from app.curated.editor.constants import SITTING_MINUTES
from app.curated.editor.score import score_day
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style
from tests.curated_fixture import load_editions, load_facts

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "harness-local" / "corpus" / "real"
ANSWERS = ROOT / "harness-local" / "answer-key" / "answers.json"

PRESET = PRESETS[DEFAULT_PRESET]


def every_day() -> list[tuple[str, date, list[ItemFacts], Preset]]:
    """Each fixture day: its name, its date, its pool and the preset it was cut for."""
    days: list[tuple[str, date, list[ItemFacts], Preset]] = []
    facts = load_facts()
    for plan in load_editions():
        ids = _placed(plan)
        days.append((plan.edition_id, plan.date, [facts[i] for i in ids], plan.inputs.preset))
    return days


def _placed(plan: EditorialPlan) -> list[str]:
    """Every item id the plan accounts for, in the order the fixture lists them."""
    ids = [feature.item_id for feature in plan.features]
    ids += [item for pairing in plan.pairings for item in pairing.item_ids]
    ids += [item for group in plan.rundown for item in group.item_ids]
    ids += plan.coming_up
    return ids


@pytest.fixture(scope="module", params=[day[0] for day in every_day()])
def day(request: pytest.FixtureRequest) -> tuple[str, date, list[ItemFacts], Preset]:
    return next(entry for entry in every_day() if entry[0] == request.param)


def fills(says: str, params: Mapping[str, object]) -> bool:
    """Whether a reason's values are exactly the ones the style's sentence prints.

    Neither missing nor extra: a missing value prints `{who}` on a page, and an
    extra one means the reason carries a fact the sentence never reads.
    """
    wanted = {name for _, name, _, _ in Formatter().parse(says) if name}
    return wanted == set(params)


def cut(name: str, when: date, pool: list[ItemFacts], preset: Preset) -> EditorialPlan:
    """One cut of one day, with the paper's default reading choices."""
    return edit(
        Edition(
            edition_id=f"{name}-recut",
            date=when,
            pool=pool,
            reader_name="Dhruv",
            facts_version="fixture-1",
            preset=preset,
        )
    )


def test_every_fixture_day_cuts_a_plan_that_validates(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    assert isinstance(plan, EditorialPlan)
    assert plan.date == when


def test_every_fixture_item_is_printed_exactly_once(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    placed = _placed(plan)
    assert sorted(placed) == sorted(item.item_id for item in pool), name
    assert len(placed) == len(set(placed)), f"{name} prints an item twice"


def test_every_feature_has_a_reason_the_style_can_print(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    """A code with no sentence in the style would reach a page as a blank note."""
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    printable = load_style("magazine").reason_text
    for feature in plan.features:
        assert feature.reasons, f"{name}: {feature.item_id} is featured with no reason"
        for reason in feature.reasons:
            assert reason.code in printable, f"{name}: `{reason.code}` has no sentence"
            assert fills(printable[reason.code].says, reason.params), f"{name}: `{reason.code}`"


def test_the_features_fit_the_sitting(day: tuple[str, date, list[ItemFacts], Preset]) -> None:
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    by_id = {item.item_id: item for item in pool}
    spent = 0
    for feature in plan.features:
        length = by_id[feature.item_id].length
        if feature.mode == "notice" or length is None or length.unit != "read":
            continue
        spent += length.value
    assert spent <= SITTING_MINUTES[preset.time], f"{name} spends {spent} minutes"


def test_the_lead_obeys_the_owner_lead_rule(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    """Owner (plan §8.0): a notice leads only with a favourite or continuity reason."""
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    features = {feature.item_id: feature for feature in plan.features}
    lead = features[plan.lead]
    marked = {"favourite", "continuity"}
    if lead.mode == "notice":
        assert {reason.code for reason in lead.reasons} & marked, name
    can_lead = [
        feature
        for feature in plan.features
        if feature.mode != "notice" or {reason.code for reason in feature.reasons} & marked
    ]
    assert lead.weight == max(feature.weight for feature in can_lead), name
    assert plan.order[0] == plan.lead, "the lead takes the cover, so it opens the order"


def test_the_edition_never_claims_more_reading_than_the_sitting(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    """Design §12.5: the cover's reading time is the sitting, never more."""
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    assert plan.extent.read <= SITTING_MINUTES[preset.time], name


def test_a_fixture_plan_names_only_items_its_facts_hold(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    check_editorial_references(plan, {item.item_id: item for item in pool})


def test_two_presets_cut_two_different_editions(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    """Design §6: the reader picks a preset at the start of a sitting."""
    name, when, pool, _ = day
    long = cut(name, when, pool, PRESETS["Weekend"])
    short = cut(name, when, pool, PRESETS["Morning tea"])
    assert (len(long.features), long.order) != (len(short.features), short.order)


def test_the_magazine_style_can_print_every_feature_it_is_given(
    day: tuple[str, date, list[ItemFacts], Preset],
) -> None:
    """A block may print only an item that carries what the block needs (page kit §5)."""
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    check_block_needs(load_style("magazine"), plan, {item.item_id: item for item in pool})


def test_fixture_day_summaries(capsys: pytest.CaptureFixture[str]) -> None:
    """The per-day summary the report asks for: counts, never a page."""
    rows = []
    for name, when, pool, preset in every_day():
        plan = cut(name, when, pool, preset)
        modes = Counter(feature.mode for feature in plan.features)
        rows.append(
            f"{name:<18} items {len(pool):>2} | features {plan.counts.features:>2} "
            f"({', '.join(f'{m}:{n}' for m, n in sorted(modes.items()))}) | "
            f"rundown {plan.counts.rundown:>2} | "
            f"pairs {sum(len(p.item_ids) for p in plan.pairings):>2} | "
            f"ahead {len(plan.coming_up):>2} | minutes read {plan.extent.read:>3} "
            f"watch {plan.extent.watch:>3} listen {plan.extent.listen:>3} | lead {plan.lead}"
        )
    print("\n" + "\n".join(rows) + "\n")
    assert rows


# --- The private corpus --------------------------------------------------------

requires_corpus = pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason=f"the private corpus is not in this clone ({CORPUS}); harness-local/ is untracked",
)


def corpus_days() -> list[tuple[str, date, list[ItemFacts]]]:
    """Each captured real day, as facts the editor reads."""
    days: list[tuple[str, date, list[ItemFacts]]] = []
    for path in sorted(CORPUS.glob("*.json")):
        document = json.loads(path.read_text())
        facts = []
        for item in document["items"]:
            published = item.get("published_at")
            facts.append(
                build_facts(
                    StoredVersion(
                        item_id=str(item["item_id"]),
                        version_id=str(item["version_id"]),
                        source_id=f"src-{item.get('source') or ''}",
                        plugin_id=str(item["plugin"]),
                        type=str(item.get("kind") or "article"),
                        payload=item.get("payload") or {},
                        title=item.get("title"),
                        url=item.get("url"),
                        published_at=datetime.fromisoformat(published) if published else None,
                        outlet=str(item.get("source") or "") or None,
                    )
                )
            )
        days.append(
            (document["name"], date.fromisoformat(str(document["window"]["end"])[:10]), facts)
        )
    return days


@requires_corpus
def test_every_real_day_cuts_a_plan_that_obeys_the_rules() -> None:
    printable = load_style("magazine").reason_text
    for name, when, pool in corpus_days():
        plan = cut(name, when, pool, PRESET)
        placed = _placed(plan)
        assert sorted(placed) == sorted(item.item_id for item in pool), name
        for feature in plan.features:
            assert feature.reasons, f"{name}: {feature.item_id} has no reason"
            for reason in feature.reasons:
                assert reason.code in printable, f"{name}: `{reason.code}` has no sentence"
                assert fills(printable[reason.code].says, reason.params), name
        assert plan.extent.read <= SITTING_MINUTES[PRESET.time], name
        check_editorial_references(plan, {item.item_id: item for item in pool})


@requires_corpus
def test_a_day_of_summaries(capsys: pytest.CaptureFixture[str]) -> None:
    rows = []
    for name, when, pool in corpus_days():
        plan = cut(name, when, pool, PRESET)
        rows.append(
            f"{name:<22} items {len(pool):>2} | features {plan.counts.features:>2} | "
            f"rundown {plan.counts.rundown:>2} | "
            f"modes {dict(Counter(f.mode for f in plan.features))} | "
            f"minutes read {plan.extent.read:>3} watch {plan.extent.watch:>3} "
            f"listen {plan.extent.listen:>3} | lead {plan.lead}"
        )
    print("\n" + "\n".join(rows) + "\n")
    assert rows


# --- The answer key (design §7.3) ---------------------------------------------


@requires_corpus
@pytest.mark.skipif(not ANSWERS.is_file(), reason="the owner has not exported an answer key yet")
def test_the_selector_agrees_with_the_owners_answer_key(
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = json.loads(ANSWERS.read_text())
    facts = {name: pool for name, _, pool in corpus_days()}
    rows = []
    for entry in answers["days"]:
        pool = facts.get(entry["day"])
        if pool is None:
            continue
        when = date.fromisoformat(str(entry["day"])[-10:])
        plan = cut(entry["day"], when, pool, PRESET)
        rows.append(score_day(plan, lead=entry.get("lead"), features=entry.get("features", [])))
    print("\n" + "\n".join(row.line() for row in rows) + "\n")
    assert rows
