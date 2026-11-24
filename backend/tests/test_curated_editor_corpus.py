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

from app.curated.contracts.editorial import EditorialPlan, Preset, printed_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.rules import (
    check_block_needs,
    check_editorial_references,
)
from app.curated.editor import DEFAULT_PRESET, PRESETS, EditError, Edition, edit
from app.curated.editor.constants import (
    FEATURE_MINIMUM_MINUTES,
    LEAD_MINIMUM_MINUTES,
    PREVIEW_MINIMUM_MINUTES,
    RUNDOWN_ROWS,
    SITTING_MINUTES,
)
from app.curated.editor.modes import minutes, printed_words
from app.curated.editor.score import Verdict, score_day, score_verdicts
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style
from tests.curated_fixture import load_editions, load_facts

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "harness-local" / "corpus" / "real"
ANSWERS = ROOT / "harness-local" / "answer-key" / "answers.json"
VERDICTS = ROOT / "harness-local" / "review" / "verdicts.json"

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
    # A story member is in the partition under its principal's ALSO line (ADR a10 §4).
    ids += [line.item_id for feature in plan.features for line in feature.also]
    ids += [item for pairing in plan.pairings for item in pairing.item_ids]
    ids += [item for group in plan.rundown for item in group.item_ids]
    ids += [item for entry in plan.rundown_more for item in entry.item_ids]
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
    """Owner (plan §8.0, DK0378): a notice leads only with a favourite or continuity
    reason, and a reading feature leads only when it earns the cover."""
    name, when, pool, preset = day
    plan = cut(name, when, pool, preset)
    features = {feature.item_id: feature for feature in plan.features}
    by_id = {item.item_id: item for item in pool}
    assert plan.lead is not None
    lead = features[plan.lead]
    marked = {"favourite", "continuity"}
    reading = [feature for feature in plan.features if feature.mode != "notice"]
    if lead.mode == "notice":
        assert {reason.code for reason in lead.reasons} & marked or not reading, name
    elif any(minutes(by_id[f.item_id]) >= LEAD_MINIMUM_MINUTES for f in reading):
        assert minutes(by_id[plan.lead]) >= LEAD_MINIMUM_MINUTES, name
        worthy = [
            feature
            for feature in plan.features
            if (feature.mode != "notice" or {r.code for r in feature.reasons} & marked)
            and (
                feature.mode == "notice"
                or minutes(by_id[feature.item_id]) >= LEAD_MINIMUM_MINUTES
            )
        ]
        assert lead.weight == max(feature.weight for feature in worthy), name
    else:
        assert minutes(by_id[plan.lead]) == max(minutes(by_id[f.item_id]) for f in reading), name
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


def day_of(document: Mapping[str, object], name: str) -> date:
    """The day a captured file is for: its window's end, else the date in its name.

    A file may hold a paper's whole pool rather than one day (DK0377's `live-2026-11-16`
    records 322 items with no window), so the window is not the only place the date can
    come from. The name carries one, and a day with no date at all is read as the day
    the file was captured.
    """
    window = document.get("window")
    end = window.get("end") if isinstance(window, Mapping) else None
    if isinstance(end, str) and end:
        return date.fromisoformat(end[:10])
    for part in str(name).split("-"):
        if len(part) == 4 and part.isdigit():
            rest = str(name).split(part, 1)[1].lstrip("-")
            if rest[:10].count("-") == 2:
                return date.fromisoformat(rest[:10])
    return date.today()


def corpus_days() -> list[tuple[str, date, list[ItemFacts]]]:
    """Each captured real day, as facts the editor reads."""
    days: list[tuple[str, date, list[ItemFacts]]] = []
    for path in sorted(CORPUS.glob("*.json")):
        document = json.loads(path.read_text())
        facts = []
        for item in document["items"]:
            published = item.get("published_at")
            if not isinstance(published, str) or not published or published == "None":
                published = None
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
        days.append((document["name"], day_of(document, document["name"]), facts))
    return days


def cut_or_refuse(
    name: str, when: date, pool: list[ItemFacts]
) -> tuple[EditorialPlan | None, str]:
    """One real day's cut, or the reason this pool cannot make an edition at all.

    A day whose every item withheld its text and carries no picture still cuts: it
    is a **rundown edition** (owner, 16 November 2026, plan §8.0). Only a pool with
    nothing to list at all is refused, and that refusal is recorded here rather
    than skipped so the day is still counted (`DK0378`).
    """
    try:
        return cut(name, when, pool, PRESET), ""
    except EditError as error:
        return None, str(error)


@requires_corpus
def test_every_real_day_cuts_a_plan_that_obeys_the_rules() -> None:
    printable = load_style("magazine").reason_text
    days = corpus_days()
    for name, when, pool in days:
        plan, refusal = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {refusal}"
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
def test_every_real_lead_earns_the_cover() -> None:
    """DK0378 rule 1: a lead has the floor's text, or it is the day's longest piece."""
    for name, when, pool in corpus_days():
        plan, refusal = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {refusal}"
        if plan.kind == "rundown":
            continue
        by_id = {item.item_id: item for item in pool}
        assert plan.lead is not None
        lead = next(feature for feature in plan.features if feature.item_id == plan.lead)
        reading = [
            minutes(by_id[feature.item_id])
            for feature in plan.features
            if feature.mode != "notice"
        ]
        if lead.mode == "notice":
            marked = any(
                reason.code in {"favourite", "continuity"} for reason in lead.reasons
            )
            assert marked or not reading, f"{name}: a notice leads with no reason given"
            continue
        if any(length >= LEAD_MINIMUM_MINUTES for length in reading):
            assert minutes(by_id[plan.lead]) >= LEAD_MINIMUM_MINUTES, name
        else:
            assert minutes(by_id[plan.lead]) == max(reading), name


@requires_corpus
def test_a_real_thin_day_opens_on_a_picture_before_a_short_read() -> None:
    """Design §6.2: when nothing clears the lead floor, a pictured cover beats a crumb."""
    for name, when, pool in corpus_days():
        plan, refusal = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {refusal}"
        if plan.kind == "rundown" or plan.lead is None:
            continue
        by_id = {item.item_id: item for item in pool}
        features = {feature.item_id: feature for feature in plan.features}
        lead = features[plan.lead]
        reading = [
            feature
            for feature in plan.features
            if feature.mode != "notice" and minutes(by_id[feature.item_id]) >= LEAD_MINIMUM_MINUTES
        ]
        if reading or lead.mode == "notice":
            continue
        pictured = [
            feature
            for feature in plan.features
            if feature.mode == "notice"
            and by_id[feature.item_id].picture is not None
            and any(reason.code in {"favourite", "continuity"} for reason in feature.reasons)
        ]
        assert not pictured, f"{name}: a pictured notice should have opened this day"


@requires_corpus
def test_no_real_preview_holds_back_less_than_a_preview_promises() -> None:
    """A preview says "N minutes more"; an item with less left is a rundown line."""
    for name, when, pool in corpus_days():
        plan, refusal = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {refusal}"
        by_id = {item.item_id: item for item in pool}
        for feature in plan.features:
            if feature.mode == "preview":
                assert minutes(by_id[feature.item_id]) > PREVIEW_MINIMUM_MINUTES, name


@requires_corpus
def test_no_real_feature_prints_full_below_the_feature_floor() -> None:
    """DK0378 rule 2: the features are what the sitting's minutes buy, not crumbs."""
    for name, when, pool in corpus_days():
        plan, refusal = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {refusal}"
        by_id = {item.item_id: item for item in pool}
        for feature in plan.features:
            item = by_id[feature.item_id]
            if feature.mode != "full" or item.kind != "article":
                continue
            assert minutes(item) >= FEATURE_MINIMUM_MINUTES, f"{name}: {feature.item_id}"


@requires_corpus
def test_no_real_rundown_lists_more_rows_than_the_cap() -> None:
    """Owner (plan §8.0): about two pages of rows, then one line per source (DK0380)."""
    for name, when, pool in corpus_days():
        plan, refusal = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {refusal}"
        rows = [item for group in plan.rundown for item in group.item_ids]
        assert len(rows) <= RUNDOWN_ROWS, f"{name} lists {len(rows)} rows"
        for entry in plan.rundown_more:
            assert entry.count == len(entry.item_ids)
            assert entry.source_name.strip()
        assert len({entry.source_id for entry in plan.rundown_more}) == len(plan.rundown_more)
        rest = sum(entry.count for entry in plan.rundown_more)
        paired = sum(len(pairing.item_ids) for pairing in plan.pairings)
        total = len(rows) + rest + paired + plan.counts.features + len(plan.coming_up)
        assert total == len(pool), f"{name} loses or repeats an item"
        placed = _placed(plan)
        assert len(placed) == len(set(placed)), f"{name} prints an item twice"


@requires_corpus
def test_a_real_day_with_nothing_to_feature_is_a_rundown_edition() -> None:
    """Owner (16 Nov, plan §8.0): a cover and every item as a row, and no lead."""
    rundowns = 0
    for name, when, pool in corpus_days():
        plan, reason = cut_or_refuse(name, when, pool)
        assert plan is not None, f"{name} refuses: {reason}"
        if plan.kind != "rundown":
            continue
        rundowns += 1
        assert plan.lead is None and plan.features == [] and plan.order == []
        rows = [item for group in plan.rundown for item in group.item_ids]
        assert sorted(rows) == sorted(item.item_id for item in pool), f"{name} loses an item"
        assert plan.counts.features == 0
        by_id = {item.item_id: item for item in pool}
        # Cover3 (24 Nov): a rundown's `edition.read` prices the words its rows print
        # (decision 70), not the sources' stated lengths. On nopictures this is 742
        # printed row words = 3.0 min; the 15 stated minutes are not in the paper.
        row_words = sum(
            printed_words(by_id[item], "notice", 3)
            for group in plan.rundown if group.group_id == "read"
            for item in group.item_ids
        )
        assert plan.extent.read == printed_minutes(row_words, plan.ledger.words_per_minute), (
            f"{name} states no minutes for its own rows"
        )
    assert rundowns >= 1, "no corpus day is a rundown edition, so this rule is untested"


@requires_corpus
def test_a_day_of_summaries(capsys: pytest.CaptureFixture[str]) -> None:
    rows = []
    for name, when, pool in corpus_days():
        plan, refusal = cut_or_refuse(name, when, pool)
        if plan is None:
            rows.append(f"{name:<22} items {len(pool):>2} | REFUSED: {refusal}")
            continue
        if plan.kind == "rundown":
            rows.append(
                f"{name:<22} items {len(pool):>2} | RUNDOWN EDITION: rows {plan.counts.rundown}"
            )
            continue
        by_id = {item.item_id: item for item in pool}
        assert plan.lead is not None
        lead_id = plan.lead
        modes = Counter(
            f"{feature.mode}:{minutes(by_id[feature.item_id])}" for feature in plan.features
        )
        rows.append(
            f"{name:<22} items {len(pool):>2} | features {plan.counts.features:>2} | "
            f"rundown {plan.counts.rundown:>2} | modes {dict(sorted(modes.items()))} | "
            f"minutes read {plan.extent.read:>3} / {SITTING_MINUTES[PRESET.time]:>2} "
            f"watch {plan.extent.watch:>3} listen {plan.extent.listen:>3} | "
            f"lead {plan.lead} ({minutes(by_id[lead_id])} min)"
        )
    print("\n" + "\n".join(rows) + "\n")
    assert rows


# --- The owner's verdicts (design §7.3, plan §8.0) ----------------------------


def verdicts_by_edition(path: Path) -> dict[str, dict[str, Verdict]]:
    """The owner's one-tap verdicts, grouped by the edition he judged.

    The station writes one row per feature he tapped. The rows are grouped here, so
    a cut is scored against the verdicts for its own edition and nothing else.
    """
    document = json.loads(path.read_text())
    rows = document["verdicts"] if isinstance(document, Mapping) else document
    found: dict[str, dict[str, Verdict]] = {}
    for row in rows:
        found.setdefault(str(row["edition"]), {})[str(row["item"])] = row["verdict"]
    return found


@requires_corpus
@pytest.mark.skipif(
    not VERDICTS.is_file(), reason=f"the owner has not tapped a verdict yet ({VERDICTS.name})"
)
def test_the_selector_is_scored_against_the_owners_verdicts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The measure that exists (owner, 15 Nov): what he would not print, and why we did."""
    tapped = verdicts_by_edition(VERDICTS)
    facts = {name: (when, pool) for name, when, pool in corpus_days()}
    rows = []
    for edition, verdicts in sorted(tapped.items()):
        found = facts.get(edition)
        if found is None:
            continue
        when, pool = found
        plan = cut(edition, when, pool, PRESET)
        rows.append(score_verdicts(plan, verdicts))
    print("\n" + "\n".join(row.line() for row in rows) + "\n")
    for row in rows:
        assert 0.0 <= row.share <= 1.0
    assert rows, "the verdicts name no edition this corpus holds"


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
