"""The blind pairwise calibration harness, proved on fixture data.

`dev/pairwise.py` is the tool `critic-calibration-1` runs: counterbalanced blind pairs,
Bradley-Terry ratings with CIs, inter-rater agreement, rank correlation against badness
and the walk keys, and per-rule predictiveness. No human data is needed to prove the
arithmetic; the fixtures here are tiny and their answers hand-checkable.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import pytest

from app.curated.dev import pairwise


def _contest(rater: str, winner: str, loser: str, *, tie: bool = False) -> Any:
    return pairwise.Contest(rater=rater, winner=winner, loser=loser, tie=tie)


def test_blind_pairs_are_complete_counterbalanced_and_stable() -> None:
    """Every unordered pair appears twice, each page left and right once, seed-stable."""
    items = ["p1", "p2", "p3", "p4"]
    pairs = pairwise.blind_pairs(items, seed=7)
    assert len(pairs) == 12
    assert len({frozenset((one.left, one.right)) for one in pairs}) == 6
    assert Counter(one.left for one in pairs) == Counter({item: 3 for item in items})
    assert Counter(one.right for one in pairs) == Counter({item: 3 for item in items})
    assert pairwise.blind_pairs(items, seed=7) == pairs
    assert all(one.left != one.right for one in pairs)
    # No page is always shown first.
    assert any(one.left == "p1" for one in pairs)
    assert any(one.right == "p1" for one in pairs)


def test_bradley_terry_orders_the_panel_and_carries_intervals() -> None:
    """Stronger pages rate higher; the strengths sum to one; CIs bracket the rating."""
    contests = (
        *[_contest("owner", "a", "b") for _ in range(5)],
        *[_contest("owner", "a", "c") for _ in range(5)],
        *[_contest("owner", "b", "c") for _ in range(4)],
    )
    ratings = pairwise.bradley_terry(contests, resamples=120, seed=3)
    assert set(ratings) == {"a", "b", "c"}
    assert ratings["a"].strength > ratings["b"].strength > ratings["c"].strength
    assert sum(one.strength for one in ratings.values()) == pytest.approx(1.0)
    for rating in ratings.values():
        assert rating.low <= rating.strength <= rating.high
        assert rating.low >= 0.0 and rating.high <= 1.0


def test_bradley_terry_splits_ties_evenly() -> None:
    """A tie is half a win each; two tied pages rate the same."""
    ratings = pairwise.bradley_terry(
        [_contest("owner", "a", "b", tie=True), _contest("owner", "b", "a", tie=True)],
        resamples=30,
        seed=1,
    )
    assert ratings["a"].strength == pytest.approx(ratings["b"].strength)


def test_cohen_kappa_matches_a_hand_computed_table() -> None:
    """Five shared decisions, four agreeing: kappa = (0.8 - 0.48) / 0.52."""
    pairs = [("a", "a"), ("a", "a"), ("b", "b"), ("b", "b"), ("a", "b")]
    assert pairwise.cohen_kappa(pairs) == pytest.approx(0.6153846, abs=1e-6)
    assert pairwise.cohen_kappa([("a", "a"), ("b", "b")]) == pytest.approx(1.0)


def test_krippendorff_alpha_is_one_at_perfect_agreement_and_penalises_spread() -> None:
    """Interval alpha over 0-5 axis scores: perfect agreement 1, a disagreement below it."""
    perfect = [[3, 4, 2], [3, 4, 2]]
    assert pairwise.krippendorff_alpha(perfect) == pytest.approx(1.0)
    spread = [[3, 4, 2], [3, 3, 2]]
    assert 0.0 <= pairwise.krippendorff_alpha(spread) < 1.0


def test_spearman_handles_ties_and_direction() -> None:
    """Rank correlation is +1 with the order, -1 against it, and 0 on an orthogonal tie."""
    assert pairwise.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert pairwise.spearman([1, 2, 3, 4], [40, 30, 20, 10]) == pytest.approx(-1.0)
    assert pairwise.spearman([1, 1, 2, 2], [1, 2, 2, 1]) == pytest.approx(0.0)


def test_rank_agreement_speaks_against_badness_and_walk_keys() -> None:
    """BT strength should rise as badness falls, and follow a walk key that is better higher."""
    items = {
        "a": pairwise.Item(id="a", badness=10.0, rank={"entry": 0.9, "cost": -10.0}),
        "b": pairwise.Item(id="b", badness=20.0, rank={"entry": 0.5, "cost": -50.0}),
        "c": pairwise.Item(id="c", badness=30.0, rank={"entry": 0.1, "cost": -100.0}),
    }
    contests = (
        _contest("owner", "a", "b"),
        _contest("owner", "a", "c"),
        _contest("owner", "b", "c"),
        _contest("reader", "a", "b"),
        _contest("reader", "a", "c"),
        _contest("reader", "b", "c"),
    )
    ratings = pairwise.bradley_terry(contests, resamples=20, seed=2)
    agreement = pairwise.agreement(items, ratings)
    assert agreement["badness"] == pytest.approx(-1.0)
    assert agreement["entry"] == pytest.approx(1.0)
    assert agreement["cost"] == pytest.approx(1.0)


def test_per_rule_predictiveness_counts_the_pairs_a_rule_appeared_in() -> None:
    """A rule on one side of five pairs: the side carrying it lost four and won one."""
    contests = [
        _contest("owner", "clean1", "bad1"),
        _contest("owner", "clean2", "bad2"),
        _contest("owner", "clean3", "bad3"),
        _contest("owner", "clean4", "bad4"),
        _contest("owner", "bad5", "clean5"),
    ]
    findings = {
        "clean1": (),
        "bad1": ("quotes.over_cap",),
        "clean2": (),
        "bad2": ("quotes.over_cap",),
        "clean3": (),
        "bad3": ("quotes.over_cap",),
        "clean4": (),
        "bad4": ("quotes.over_cap",),
        "bad5": ("quotes.over_cap",),
        "clean5": (),
    }
    table = pairwise.predictiveness(contests, findings)
    row = table["quotes.over_cap"]
    assert row.seen == 5
    assert row.losses == 4
    assert row.wins == 1
    assert row.win_rate == pytest.approx(0.2)


def test_verdicts_map_choices_to_winners_and_ties() -> None:
    """A rating form's A/B/tie choices become the contests the analysis reads."""
    contests = pairwise.contests_from_verdicts(
        [
            {"rater": "owner", "left": "p1", "right": "p2", "choice": "left"},
            {"rater": "owner", "left": "p1", "right": "p3", "choice": "right"},
            {"rater": "owner", "left": "p2", "right": "p3", "choice": "tie"},
        ],
        raters=("owner",),
    )
    assert [(one.winner, one.loser, one.tie) for one in contests] == [
        ("p1", "p2", False),
        ("p3", "p1", False),
        ("p2", "p3", True),
    ]
    with pytest.raises(ValueError):
        pairwise.contests_from_verdicts(
            [{"rater": "stranger", "left": "p1", "right": "p2", "choice": "left"}],
            raters=("owner",),
        )
    with pytest.raises(ValueError):
        pairwise.contests_from_verdicts(
            [{"rater": "owner", "left": "p1", "right": "p2", "choice": "maybe"}],
            raters=("owner",),
        )


def test_the_cli_prints_the_analysis(tmp_path: Any, capsys: Any) -> None:
    """The script the calibration lane runs: items + verdicts JSON in, a table out."""
    items = [
        {"id": "p1", "badness": 10.0, "rank": {"entry": 0.9}, "findings": []},
        {"id": "p2", "badness": 30.0, "rank": {"entry": 0.2}, "findings": ["quotes.over_cap"]},
        {"id": "p3", "badness": 20.0, "rank": {"entry": 0.5}, "findings": []},
    ]
    verdicts = [
        {"rater": "owner", "left": "p1", "right": "p2", "choice": "left"},
        {"rater": "owner", "left": "p1", "right": "p3", "choice": "left"},
        {"rater": "owner", "left": "p2", "right": "p3", "choice": "right"},
    ]
    (tmp_path / "items.json").write_text(json.dumps(items), encoding="utf-8")
    (tmp_path / "verdicts.json").write_text(json.dumps(verdicts), encoding="utf-8")
    pairwise.main(
        [
            "--items",
            str(tmp_path / "items.json"),
            "--verdicts",
            str(tmp_path / "verdicts.json"),
            "--resamples",
            "20",
        ]
    )
    out = capsys.readouterr().out
    assert "Bradley-Terry" in out
    assert "quotes.over_cap" in out
    assert "badness" in out
