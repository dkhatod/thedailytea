"""Coverage followups: distinct discriminators and anchor-bound controls."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import Ledger
from app.curated.flow.more_entries import collect_more
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_coverage import STYLE, _hidden_paper


def test_same_title_sharing_a_series_without_a_distinct_fact_reports_missing() -> None:
    a = facts("sera", minutes=None, source="src1", title="Identical", series="Same", series_id="s1")
    b = facts("serb", minutes=None, source="src1", title="Identical", series="Same", series_id="s1")
    a = a.model_copy(update={"when": None})
    b = b.model_copy(update={"when": None})
    plan = edit(edition(a, b, source_desks={"src1": "news"}))
    by_id = {"sera": a, "serb": b}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert len(entries.entries) == 2
    assert any(
        reason.code == "more.fact_missing" and reason.params.get("field") == "discriminator"
        for reason in entries.reasons
    )
    assert not any(entry.title.startswith("Same ·") for entry in entries.entries)


def test_adapter_sees_a_duplicate_more_row_on_a_cut_continuation_page() -> None:
    from app.curated.contracts.common import Reason
    from tests.curated_coverage_adapter import coverage_report, expected_identities
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    more = next(page for page in paper.pages if page.section == "more")
    title = next(
        part for part in more.primitives if part.item_id == "i-technology" and part.role == "title"
    )
    continued = more.model_copy(
        update={
            "reasons": [
                *more.reasons,
                Reason(kind="editor", code="article.cut", params={"item": "i-technology"}),
            ],
            "primitives": [*more.primitives, title],
        }
    )
    paper = paper.model_copy(
        update={"pages": [continued if page is more else page for page in paper.pages]}
    )
    report = coverage_report(paper, by_id, expected, semantic.observe(paper, by_id))
    assert any(
        v.startswith("duplicate_primary_home:") and "cut-continuation" in v
        for v in report.violations
    ), report.violations


@pytest.mark.slow
def test_twelve_real_day_frames_report_candidate_unproved_counts() -> None:
    from app.curated.contracts.page_plan import PagePlan
    from app.curated.probes.real_cache import build_real_bundles
    from app.curated.probes.review import real_day_plans
    from tests import curated_eligibility_oracle as oracle
    from tests.curated_coverage_adapter import coverage_report

    expected_counts = {
        "live-2026-11-16": 322,
        "nopictures-2026-11-13": 12,
        "watching-2026-11-15": 13,
        "quiet-2026-11-10": 2,
        "fullstory-2026-11-16": 39,
        "heavy-2026-11-14": 24,
    }
    bundles = build_real_bundles(names=tuple(f"{day}-desks" for day in oracle.DAYS))
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    pools = {name: {item.item_id: item for item in pool} for name, _plan, pool in real_day_plans()}
    freeze = oracle.load_freeze()["days"]
    seen: dict[str, int] = {}
    for day in oracle.DAYS:
        key = f"{day}-desks" if f"{day}-desks" in bundles else day
        assert key in bundles and key in pools, (day, key)
        expected = freeze[day]["identities"]
        assert len(expected) == expected_counts[day]
        for frame in bundles[key]["frames"]:
            frame_id = frame["frame"]["frame_id"]
            plan = PagePlan.model_validate(frame["plan"])
            report = coverage_report(plan, pools[key], expected)
            assert report.more_keys | report.body_keys
            seen[f"{day}/{frame_id}"] = len(expected)
    assert seen == {
        f"{day}/{frame_id}": count
        for day, count in expected_counts.items()
        for frame_id in oracle.FRAMES
    }


def test_adapter_accepts_a_hyphen_wrapped_title_label() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    hidden = by_id["i-technology"]
    by_id = {
        **by_id,
        hidden.item_id: hidden.model_copy(update={"title": "A hyphen-wrapped title"}),
    }
    expected = expected_identities(by_id, forced={hidden.item_id: ("more",)})
    more = next(page for page in paper.pages if page.section == "more")
    wrapped = paper.model_copy(
        update={
            "pages": [
                page.model_copy(
                    update={
                        "primitives": [
                            part.model_copy(
                                update={
                                    "lines": [
                                        part.lines[0].model_copy(update={"text": "A hyphen-"}),
                                        part.lines[0].model_copy(update={"text": "wrapped title"}),
                                    ]
                                }
                            )
                            if part.item_id == hidden.item_id and part.role == "title"
                            else part
                            for part in page.primitives
                        ]
                    }
                )
                if page is more
                else page
                for page in paper.pages
            ]
        }
    )
    report = coverage_report(wrapped, by_id, expected, semantic.observe(wrapped, by_id))
    assert report.violations == [], report.violations


def test_adapter_does_not_label_check_a_body_subhead_heading() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    more = next(page for page in paper.pages if page.section == "more")
    title = next(
        part for part in more.primitives if part.item_id == "i-technology" and part.role == "title"
    )
    subhead = title.model_copy(
        update={
            "role": "heading",
            "lines": [title.lines[0].model_copy(update={"text": "A body subhead"})],
        }
    )
    with_subhead = paper.model_copy(
        update={
            "pages": [
                page.model_copy(update={"primitives": [*page.primitives, subhead]})
                if page is more
                else page
                for page in paper.pages
            ]
        }
    )
    report = coverage_report(with_subhead, by_id, expected, semantic.observe(with_subhead, by_id))
    assert not [v for v in report.violations if v.startswith("label_mismatch")], report.violations


def test_adapter_feature_open_title_and_empty_alt_picture_are_not_phantom() -> None:
    from tests.curated_coverage_adapter import coverage_report, expected_identities
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id)
    feature = next(page for page in paper.pages if "kept" in page.feats)
    picture = next(
        part for page in paper.pages for part in page.primitives if part.type == "picture"
    ).model_copy(
        update={
            "role": "picture",
            "item_id": "kept",
            "picture_item_id": "kept",
            "alt": "",
            "lines": [],
            "group_id": "exhibit:story",
        }
    )
    primitives = [
        part.model_copy(update={"item_id": None})
        if part.item_id == "kept" and part.type == "text"
        else part
        for part in feature.primitives
    ]
    mutated = paper.model_copy(
        update={
            "pages": [
                page.model_copy(update={"primitives": [*primitives, picture]})
                if page is feature
                else page
                for page in paper.pages
            ]
        }
    )
    report = coverage_report(mutated, by_id, expected, semantic.observe(mutated, by_id))
    assert not [
        v for v in report.violations if v.startswith(("phantom_home:", "label_mismatch:"))
    ], report.violations


def test_adapter_binds_a_home_control_to_its_owning_primitive_not_page_membership() -> None:
    from tests.curated_coverage_adapter import expected_identities, target_report
    from tests.curated_fixture import semantic

    _, by_id, paper = _hidden_paper()
    expected = expected_identities(by_id, forced={"i-technology": ("more",)})
    more = next(page for page in paper.pages if page.section == "more")
    title = next(
        part for part in more.primitives if part.item_id == "i-technology" and part.role == "title"
    )
    closed_title = title.model_copy(update={"open_item_id": None, "role": "body"})
    decoy = title.model_copy(update={"item_id": None, "open_item_id": "i-technology"})
    decoyed = paper.model_copy(
        update={
            "pages": [
                page.model_copy(
                    update={
                        "primitives": [
                            closed_title if part is title else part for part in more.primitives
                        ]
                        + [decoy]
                    }
                )
                if page is more
                else page
                for page in paper.pages
            ]
        }
    )
    report = target_report(decoyed, by_id, expected, semantic.observe(decoyed, by_id))
    assert any(v.startswith("missing_target:") for v in report.violations), report.violations
