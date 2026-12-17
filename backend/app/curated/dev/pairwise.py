"""The blind pairwise calibration harness (the tool `critic-calibration-1` runs).

This module is analysis only: it turns blind, counterbalanced pairs and a panel's choices
into the numbers the calibration brief pre-registers. It never composes a page, never
decides a weight and never touches the walk. The brief's method is the editorial-quality
scout's (§6.3): Bradley-Terry ratings with intervals, inter-rater agreement (Cohen's
kappa, Krippendorff's alpha), rank correlation against badness and each walk key, and
per-rule predictiveness.

The arithmetic is pure standard library so a lane can run it anywhere and a test can
check it by hand:

- `blind_pairs` pairs every two pages twice, once in each order, and shuffles with a seed,
  so every page appears left and right the same number of times;
- `bradley_terry` fits the Bradley-Terry strengths by the standard MM update (ties are
  half a win each) and bootstraps 95 % percentile intervals;
- `cohen_kappa` is the pairwise label agreement, `krippendorff_alpha` the interval alpha
  over 0-5 axis scores (missing ratings are skipped per unit);
- `spearman` correlates the panel's strengths with badness and each rank key;
- `predictiveness` counts the pairs a finding appeared on exactly one side of.

Run it with two JSON files:

    uv run python -m app.curated.dev.pairwise --items items.json --verdicts verdicts.json

`items.json` is a list of `{"id", "badness", "rank": {key: value}, "findings": [code...]}`;
`verdicts.json` is a list of `{"rater", "left", "right", "choice": "left|right|tie"}`.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: How many resamples the Bradley-Terry intervals use unless the caller says otherwise.
RESAMPLES = 400

#: The rating form's three answers.
CHOICES = ("left", "right", "tie")


@dataclass(frozen=True)
class Pair:
    """One presentation: which page stood on the left and which on the right."""

    pair_id: str
    left: str
    right: str


@dataclass(frozen=True)
class Contest:
    """One rater's pairwise decision, in item ids (a tie names both sides)."""

    rater: str
    winner: str
    loser: str
    tie: bool = False


@dataclass(frozen=True)
class Rating:
    """A Bradley-Terry strength in [0, 1] and its bootstrapped 95 % interval."""

    strength: float
    low: float
    high: float


@dataclass(frozen=True)
class Item:
    """One page the panel judged, with what the critic and the walk said about it."""

    id: str
    badness: float
    rank: Mapping[str, float] = field(default_factory=dict)
    findings: tuple[str, ...] = ()


@dataclass(frozen=True)
class RuleRow:
    """How often a finding appeared on one side of a decided pair, and how it fared."""

    code: str
    seen: int
    wins: int
    losses: int
    win_rate: float


# --- the blind, counterbalanced design ------------------------------------------------


def blind_pairs(items: Sequence[str], *, seed: int = 0) -> list[Pair]:
    """Every pair of items shown twice, once each way, shuffled with `seed`.

    The complete graph is small for a panel of 20 pages (190 unordered pairs, 380
    presentations); the calibration lane may sample, and this function's contract is the
    counterbalancing: for every two items the set holds both orders, so no page is always
    seen first.
    """
    names = list(dict.fromkeys(items))
    pairs: list[Pair] = []
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            if (index + names.index(second)) % 2:
                left, right = second, first
            else:
                left, right = first, second
            pairs.append(Pair(f"{left}|{right}:a", left, right))
            pairs.append(Pair(f"{left}|{right}:b", right, left))
    random.Random(seed).shuffle(pairs)
    return pairs


def contests_from_verdicts(
    rows: Iterable[Mapping[str, Any]],
    *,
    raters: Sequence[str] | None = None,
) -> list[Contest]:
    """Turn a rating form's left/right/tie choices into contests, refusing bad input.

    A rater outside the panel, a choice outside `CHOICES`, or a pair naming one page on
    both sides is a corrupt form, not a noisy rating: the harness refuses it.
    """
    allowed = set(raters) if raters is not None else None
    contests: list[Contest] = []
    for row in rows:
        rater = str(row.get("rater", ""))
        if allowed is not None and rater not in allowed:
            raise ValueError(f"unknown rater {rater!r}: expected one of {sorted(allowed)}")
        if not rater:
            raise ValueError("a verdict names no rater")
        left, right = str(row.get("left", "")), str(row.get("right", ""))
        if not left or not right or left == right:
            raise ValueError(f"a verdict must name two different pages: {left!r}, {right!r}")
        choice = str(row.get("choice", ""))
        if choice not in CHOICES:
            raise ValueError(f"a choice is one of {CHOICES}, not {choice!r}")
        if choice == "tie":
            contests.append(Contest(rater=rater, winner=left, loser=right, tie=True))
        elif choice == "left":
            contests.append(Contest(rater=rater, winner=left, loser=right))
        else:
            contests.append(Contest(rater=rater, winner=right, loser=left))
    return contests


# --- Bradley-Terry --------------------------------------------------------------------


def _bt_strengths(
    names: Sequence[str],
    wins: Mapping[str, float],
    games: Mapping[tuple[str, str], float],
) -> dict[str, float]:
    """The Bradley-Terry strengths by the MM update, summing to one."""
    count = len(names)
    strengths = {name: 1.0 / count for name in names}
    for _ in range(500):
        updated: dict[str, float] = {}
        for name in names:
            denominator = 0.0
            for other in names:
                if other == name:
                    continue
                amount = games.get((name, other), 0.0)
                if amount:
                    denominator += amount / (strengths[name] + strengths[other])
            updated[name] = wins.get(name, 0.0) / denominator if denominator else strengths[name]
        total = sum(updated.values())
        if total <= 0:
            return {name: 1.0 / count for name in names}
        updated = {name: value / total for name, value in updated.items()}
        change = max(abs(updated[name] - strengths[name]) for name in names)
        strengths = updated
        if change < 1e-12:
            break
    return strengths


def _bt_from_contests(contests: Sequence[Contest]) -> dict[str, float]:
    """Fit one set of contests: ties are half a win each and count once in the denominator."""
    names = sorted({one.winner for one in contests} | {one.loser for one in contests})
    wins: dict[str, float] = defaultdict(float)
    games: dict[tuple[str, str], float] = defaultdict(float)
    for one in contests:
        if one.tie:
            wins[one.winner] += 0.5
            wins[one.loser] += 0.5
        else:
            wins[one.winner] += 1.0
        games[(one.winner, one.loser)] += 1.0
        games[(one.loser, one.winner)] += 1.0
    return _bt_strengths(names, wins, games)


def bradley_terry(
    contests: Sequence[Contest],
    *,
    resamples: int = RESAMPLES,
    seed: int = 0,
) -> dict[str, Rating]:
    """Fit Bradley-Terry ratings with 95 % bootstrap intervals over the contests.

    `resamples <= 0` returns the point ratings with the interval equal to the point (a
    cheap mode for a smoke test).
    """
    if not contests:
        return {}
    names = sorted({one.winner for one in contests} | {one.loser for one in contests})
    point = _bt_from_contests(contests)
    if resamples <= 0:
        return {
            name: Rating(strength=point[name], low=point[name], high=point[name])
            for name in names
        }
    rng = random.Random(seed)
    draws: dict[str, list[float]] = {name: [] for name in names}
    for _ in range(resamples):
        sample = [contests[rng.randrange(len(contests))] for _ in contests]
        fitted = _bt_from_contests(sample)
        for name in names:
            draws[name].append(fitted.get(name, 0.0))
    out: dict[str, Rating] = {}
    for name in names:
        values = sorted(draws[name])
        low = _percentile(values, 0.025)
        high = _percentile(values, 0.975)
        out[name] = Rating(
            strength=point[name],
            low=min(low, point[name]),
            high=max(high, point[name]),
        )
    return out


def _percentile(sorted_values: Sequence[float], share: float) -> float:
    """The nearest-rank percentile of an already sorted sample."""
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1, max(0, round(share * (len(sorted_values) - 1))))
    return sorted_values[index]


# --- agreement ------------------------------------------------------------------------


def cohen_kappa(pairs: Sequence[tuple[str, str]]) -> float:
    """Cohen's kappa over two raters' labels for the same decisions."""
    if not pairs:
        return 0.0
    total = len(pairs)
    observed = sum(1 for first, second in pairs if first == second) / total
    left = Counter(first for first, _ in pairs)
    right = Counter(second for _, second in pairs)
    expected = sum(
        (left[label] / total) * (right[label] / total) for label in left.keys() | right.keys()
    )
    if expected >= 1.0:
        return 1.0 if observed >= 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)


def krippendorff_alpha(rows: Sequence[Sequence[float | None]], *, level: str = "interval") -> float:
    """Krippendorff's alpha over raters (rows) by units (columns), missing cells skipped.

    `level="interval"` is the squared difference between two 0-5 scores; `"nominal"` is
    zero for equal values and one otherwise.
    """
    if level not in ("interval", "nominal"):
        raise ValueError(f"unknown alpha level {level!r}")
    width = max((len(row) for row in rows), default=0)
    columns: list[list[float]] = []
    for column in range(width):
        values = [
            float(row[column])
            for row in rows
            if column < len(row) and row[column] is not None
        ]
        if len(values) >= 2:
            columns.append(values)

    def difference(first: float, second: float) -> float:
        if level == "nominal":
            return 0.0 if first == second else 1.0
        return (first - second) ** 2

    coincidences: dict[tuple[float, float], float] = defaultdict(float)
    for values in columns:
        share = 1.0 / (len(values) - 1)
        for first in values:
            for second in values:
                coincidences[(first, second)] += share
    total = sum(coincidences.values())
    if total <= 0:
        return 1.0
    observed = (
        sum(amount * difference(first, second) for (first, second), amount in coincidences.items())
        / total
    )
    marginals: dict[float, float] = defaultdict(float)
    for (first, _second), amount in coincidences.items():
        marginals[first] += amount
    if total <= 1:
        return 1.0
    expected = (
        sum(
            first_amount * second_amount * difference(first, second)
            for first, first_amount in marginals.items()
            for second, second_amount in marginals.items()
        )
        / (total * (total - 1))
    )
    if expected <= 0:
        return 1.0 if observed <= 0 else 0.0
    return 1.0 - observed / expected


# --- rank correlation -----------------------------------------------------------------


def _ranks(values: Sequence[float]) -> list[float]:
    """Average ranks, so tied values share the mean of the positions they occupy."""
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position
        while end + 1 < len(order) and values[order[end + 1]] == values[order[position]]:
            end += 1
        share = (position + end) / 2.0 + 1.0
        for index in order[position : end + 1]:
            ranks[index] = share
        position = end + 1
    return ranks


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Spearman's rank correlation with ties averaged; 0 when either side is constant."""
    if len(xs) != len(ys):
        raise ValueError("spearman needs two equal-length series")
    if len(xs) < 2:
        return 0.0
    ranked_x, ranked_y = _ranks(xs), _ranks(ys)
    mean_x = sum(ranked_x) / len(ranked_x)
    mean_y = sum(ranked_y) / len(ranked_y)
    covariance = sum((a - mean_x) * (b - mean_y) for a, b in zip(ranked_x, ranked_y, strict=True))
    var_x = sum((a - mean_x) ** 2 for a in ranked_x)
    var_y = sum((b - mean_y) ** 2 for b in ranked_y)
    if var_x <= 0 or var_y <= 0:
        return 0.0
    return covariance / math.sqrt(var_x * var_y)


def agreement(items: Mapping[str, Item], ratings: Mapping[str, Rating]) -> dict[str, float]:
    """Spearman rank correlation of panel strength against badness and each walk key.

    Badness is lower-is-better, so a well-calibrated critic shows a negative correlation;
    the walk keys keep the sign they have in `flow/search.rank` (are better higher).
    """
    shared = [item_id for item_id in sorted(items) if item_id in ratings]
    if len(shared) < 2:
        return {"badness": 0.0}
    strengths = [ratings[item_id].strength for item_id in shared]
    out: dict[str, float] = {
        "badness": spearman([items[item_id].badness for item_id in shared], strengths)
    }
    keys = sorted({key for item_id in shared for key in items[item_id].rank})
    for key in keys:
        values = [float(items[item_id].rank.get(key, 0.0)) for item_id in shared]
        out[key] = spearman(values, strengths)
    return out


# --- per-rule predictiveness ----------------------------------------------------------


def predictiveness(
    contests: Sequence[Contest],
    findings: Mapping[str, Iterable[str]],
) -> dict[str, RuleRow]:
    """For each finding code, the record of the side that carried it in decided pairs.

    A pair is informative for a code when exactly one side has it; a tie decides nothing
    and is skipped. `win_rate` is wins over informative pairs: a low rate means the panel
    tends to prefer pages without that finding.
    """
    wins: Counter[str] = Counter()
    losses: Counter[str] = Counter()
    for one in contests:
        if one.tie:
            continue
        winner_findings = set(findings.get(one.winner, ()))
        loser_findings = set(findings.get(one.loser, ()))
        for code in winner_findings - loser_findings:
            wins[code] += 1
        for code in loser_findings - winner_findings:
            losses[code] += 1
    rows: dict[str, RuleRow] = {}
    for code in sorted(wins.keys() | losses.keys()):
        won, lost = wins[code], losses[code]
        seen = won + lost
        rows[code] = RuleRow(
            code=code,
            seen=seen,
            wins=won,
            losses=lost,
            win_rate=won / seen if seen else 0.0,
        )
    return rows


# --- report ---------------------------------------------------------------------------


def _load_items(path: Path) -> dict[str, Item]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items: dict[str, Item] = {}
    for row in raw:
        item = Item(
            id=str(row["id"]),
            badness=float(row["badness"]),
            rank={str(key): float(value) for key, value in dict(row.get("rank") or {}).items()},
            findings=tuple(str(code) for code in row.get("findings") or ()),
        )
        items[item.id] = item
    return items


def _load_scores(path: Path) -> dict[str, list[list[float | None]]]:
    """Axis scores as rater rows by item, for Krippendorff's alpha per axis."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    by_axis: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    for row in raw:
        axis = str(row["axis"])
        rater = str(row["rater"])
        item = str(row["item"])
        by_axis[axis][rater][item] = float(row["score"])
    out: dict[str, list[list[float | None]]] = {}
    for axis, raters in sorted(by_axis.items()):
        names = sorted(raters)
        units = sorted({item for values in raters.values() for item in values})
        out[axis] = [
            [raters[rater].get(item) for item in units]
            for rater in names
        ]
    return out


def format_report(
    items: Mapping[str, Item],
    contests: Sequence[Contest],
    *,
    resamples: int = RESAMPLES,
    seed: int = 0,
    scores: Mapping[str, Sequence[Sequence[float | None]]] | None = None,
) -> list[str]:
    """The analysis as lines a lane can post: ratings, agreement, predictiveness."""
    ratings = bradley_terry(contests, resamples=resamples, seed=seed)
    lines = ["Bradley-Terry (strength 0..1, 95% bootstrap interval)"]
    for item_id, rating in sorted(ratings.items(), key=lambda pair: (-pair[1].strength, pair[0])):
        lines.append(
            f"  {item_id:24s} {rating.strength:.3f} [{rating.low:.3f}, {rating.high:.3f}]"
        )
    correlations = agreement(items, ratings)
    lines.append("RANK AGREEMENT (Spearman vs panel strength; badness lower is better)")
    for key, value in correlations.items():
        lines.append(f"  {key:24s} {value:+.3f}")
    findings = {item_id: item.findings for item_id, item in items.items()}
    lines.append("PER-RULE PREDICTIVENESS (the rule-bearing side's record)")
    table = predictiveness(contests, findings)
    if not table:
        lines.append("  no finding appeared on exactly one side of a decided pair")
    for code, row in table.items():
        lines.append(
            f"  {code:24s} seen {row.seen}  wins {row.wins}  losses {row.losses}"
            f"  win_rate {row.win_rate:.2f}"
        )
    if scores:
        lines.append("AXIS SCORES (Krippendorff alpha over the 0-5 marks)")
        for axis, rows in sorted(scores.items()):
            lines.append(f"  {axis:24s} alpha {krippendorff_alpha(rows):+.3f}")
    raters = sorted({one.rater for one in contests})
    if len(raters) >= 2:
        lines.append("INTER-RATER AGREEMENT (Cohen kappa on shared pairs)")
        for index, first in enumerate(raters):
            for second in raters[index + 1 :]:
                pairs = _shared_choices(contests, first, second)
                if pairs:
                    lines.append(f"  {first} vs {second}: kappa {cohen_kappa(pairs):+.3f}")
    return lines


def _shared_choices(
    contests: Sequence[Contest], first: str, second: str
) -> list[tuple[str, str]]:
    """Two raters' labels for the same unordered pair, as (label_first, label_second)."""
    labels: dict[str, dict[str, str]] = defaultdict(dict)
    for one in contests:
        if one.rater not in (first, second):
            continue
        if one.tie:
            label = "tie"
        else:
            label = "win:" + one.winner
        key = "|".join(sorted((one.winner, one.loser)))
        labels[key][one.rater] = label
    return [
        (both[first], both[second])
        for _key, both in sorted(labels.items())
        if first in both and second in both
    ]


def main(argv: Sequence[str] | None = None) -> None:
    """Run the analysis on items and verdicts JSON, printing the pre-registered tables."""
    parser = argparse.ArgumentParser(description="Blind pairwise calibration analysis.")
    parser.add_argument("--items", required=True, help="JSON list of page readings")
    parser.add_argument("--verdicts", required=True, help="JSON list of panel choices")
    parser.add_argument("--scores", help="optional JSON list of 0-5 axis scores")
    parser.add_argument("--raters", help="comma-separated allowed raters")
    parser.add_argument("--resamples", type=int, default=RESAMPLES)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    items = _load_items(Path(args.items))
    raw = json.loads(Path(args.verdicts).read_text(encoding="utf-8"))
    raters = [one.strip() for one in args.raters.split(",")] if args.raters else None
    contests = contests_from_verdicts(raw, raters=raters)
    scores = _load_scores(Path(args.scores)) if args.scores else None
    for line in format_report(
        items, contests, resamples=args.resamples, seed=args.seed, scores=scores
    ):
        sys.stdout.write(f"{line}\n")


if __name__ == "__main__":
    main()
