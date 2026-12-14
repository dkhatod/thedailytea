"""The four lifecycle event types, derived from records that already exist.

The page over them is `scripts/life.py`, and the rules are stated there: a missing end is
`NOT MEASURED`, an inferred row is quarantined, and a run covers a landing only while its sha is
reachable. This module holds the other half -- sources in, rows out, plus the claim context the
page cannot compute from rows alone.

It is a file of its own because the two halves answer different questions: `life.py` renders and
argues, this derives and stamps. Split by responsibility, not by line budget, and `life.py` still
prints the same page -- the parity check for that is in the work log, not in a comment here.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(ROOT))


from life_sources import (  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling
    TYPES,
    LifeError,
    as_utc,
    iso,
    landings,
    read_claims,
    read_flips,
    read_merges,
    read_runs,
    wip,
)

#: Bumped only by a breaking change; every reader also tolerates a row without it.
SCHEMA = 1

#: A row's required fields, by type. `lane` is null-able on `test.regressed` (the brief's shape):
#: a red can be real with no lane known, and `missing[]` names what is absent besides it.
REQUIRED: dict[str, tuple[str, ...]] = {
    "lane.claimed": ("lane", "ts", "sha"),
    "lane.green": ("lane", "ts", "sha"),
    "landing.merged": ("lane", "ts", "merge_sha", "branch"),
    "test.regressed": ("ts", "node", "sha", "introduced_by"),
}

CONVENTION = re.compile(r"^land\(lane/(?P<lane>[^)]+)\)")
BRANCH_MERGE = re.compile(r"^Merge branch 'lane/(?P<lane>[^']+)'")
PR_MERGE = re.compile(r"^Merge pull request #\d+ from [^/\s]+/lane/(?P<lane>[^\s]+)")
COMMIT_COUNT = re.compile(r"(\d+)\s+commits?\b")


# --- rows --------------------------------------------------------------------


def row(kind: str, ts: datetime | None, **fields: Any) -> dict[str, Any]:
    """One event: the type's required fields are always present, absent ones are null + named."""
    if kind not in TYPES:
        raise LifeError(f"{kind!r} is not one of the four event types: {' '.join(TYPES)}")
    made: dict[str, Any] = {"schema": SCHEMA, "type": kind, "ts": iso(ts)}
    made.update(fields)
    made.setdefault("lane", None)
    made.setdefault("evidence", "primary")
    made["backfilled"] = bool(made.get("backfilled", made["evidence"] != "primary"))
    made["missing"] = sorted(k for k in REQUIRED[kind] if made.get(k) in (None, "", []))
    return made


# --- the four derivations (pure: sources in, rows out) ------------------------


def claim_rows(claims: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """`lane.claimed` from the ledger. The ledger row IS the record written at claim time."""
    made = []
    for claim in claims:
        made.append(
            row(
                "lane.claimed",
                as_utc(claim.get("started"), naive="local"),
                lane=claim.get("lane"),
                paths=list(claim.get("paths") or []),
                sha=claim.get("sha") or None,
                branch=claim.get("branch") or None,
                cwd=claim.get("cwd") or None,
                evidence="primary",
            )
        )
    return made


def merge_rows(merges: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """`landing.merged` from `git log --merges`, lane by the `land(lane/x)` convention.

    A merge whose lane comes from a branch name instead is labelled `backfilled` and quarantined:
    branch names are reused between lanes, and the convention exists so that is not a guess.
    """
    made = []
    for merge in merges:
        subject = str(merge.get("subject") or "")
        lane, evidence = _lane_of(subject)
        if lane is None:
            continue  # counted by the caller as `unattributed`, never assigned by path overlap
        count = COMMIT_COUNT.search(subject)
        made.append(
            row(
                "landing.merged",
                as_utc(merge.get("ts")),
                lane=lane,
                merge_sha=merge.get("merge_sha"),
                branch=f"lane/{lane}",
                commits=int(count.group(1)) if (count and evidence == "primary") else None,
                subject=subject[:160],
                evidence=evidence,
            )
        )
    return made


def _lane_of(subject: str) -> tuple[str | None, str]:
    """(lane, evidence) from a merge subject: the convention is primary, a branch is inferred."""
    for pattern, evidence in (
        (CONVENTION, "primary"),
        (BRANCH_MERGE, "inferred"),
        (PR_MERGE, "inferred"),
    ):
        found = pattern.search(subject)
        if found:
            return found.group("lane").strip(), evidence
    return None, "inferred"


def green_rows(
    claims: Sequence[dict[str, Any]], runs: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """`lane.green`: the FIRST scoped-gate run that passed on the lane's own branch.

    Branch, not cwd: a worktree's path says nothing after it is deleted, and the claim already
    recorded the branch it was made on. A run with no git snapshot has no branch and cannot be
    attributed -- it is left out rather than credited to the lane that happened to be open.
    """
    first: dict[str, dict[str, Any]] = {}
    by_branch = {run.get("branch"): run for run in runs if run.get("green")}
    # Two lanes that claimed on one branch cannot both own the same passing run: the run happened
    # on a tree that held whichever of their work it held. The attribution is then a guess about
    # whose work was in it, so it is `inferred` and quarantined -- a false green shortens a lead
    # time, which is worse than an honest gap.
    lanes_per_branch: dict[str, int] = {}
    for claim in claims:
        if claim.get("lane") and claim.get("branch"):
            lanes_per_branch[claim["branch"]] = lanes_per_branch.get(claim["branch"], 0) + 1
    for claim in claims:
        lane, branch = claim.get("lane"), claim.get("branch")
        run = by_branch.get(branch)
        if not lane or run is None:
            continue
        shared = lanes_per_branch.get(str(branch), 0) > 1
        started = as_utc(run.get("started_at"))
        if lane in first and (first[lane].get("ts") or "") <= iso(started):
            continue
        first[lane] = row(
            "lane.green",
            started,
            lane=lane,
            sha=run.get("sha"),
            base=run.get("base"),
            run=run.get("run_id"),
            stage=run.get("stage"),
            evidence="inferred" if shared else "primary",
        )
    return list(first.values())


def regress_rows(
    flips: Sequence[dict[str, Any]], merges: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """`test.regressed`: a node the lake saw pass, then fail, at a sha later than a landing.

    `introduced_by` is the landing in the window between the green run and the red one, and it is
    null with `missing[]` when there is none or more than one -- a coin flip between two merges is
    not an attribution.
    """
    made = []
    for flip in flips:
        at = as_utc(flip.get("ts"))
        between = [
            merge
            for merge in merges
            if (merge.get("ts") or 0) <= (at.timestamp() if at else 0)
            and (merge.get("ts") or 0) > float(flip.get("prev_ts") or 0)
        ]
        branch = str(flip.get("branch") or "")
        made.append(
            row(
                "test.regressed",
                at,
                lane=branch[len("lane/") :] if branch.startswith("lane/") else None,
                node=flip.get("node"),
                sha=flip.get("sha"),
                introduced_by=between[-1]["merge_sha"] if len(between) == 1 else None,
                prev_run=flip.get("prev_run"),
                run=flip.get("run"),
                evidence="primary",
            )
        )
    return made


def derive(root: Path = ROOT) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """All four event types from the four existing sources, plus the counts the page needs."""
    claims = read_claims(root)
    merges = read_merges(root)
    runs = read_runs(root)
    flips, firsts = read_flips(root)
    rows = [
        *claim_rows(claims),
        *merge_rows(merges),
        *green_rows(claims, runs),
        *regress_rows(flips, merges),
    ]
    context = {
        "claims": len(claims),
        "merges": len(merges),
        "runs": len(runs),
        "flips": len(flips),
        "first_reds": len(firsts),
        "unattributed_merges": sum(
            1 for m in merges if _lane_of(str(m.get("subject") or ""))[0] is None
        ),
        "covered": landings(
            [m for m in merges if _lane_of(str(m.get("subject") or ""))[0] is not None], root
        ),
        "wip": wip(root),
        "classes": {str(c.get("lane")): lane_class(c.get("paths") or []) for c in claims},
    }
    return rows, context


def lane_class(paths: Sequence[str]) -> str:
    """What kind of work a claim is: docs, tests, or code. From the paths it named, nothing else.

    It exists because a docs lane and a code lane are different work, and one p50 over both hides
    the only comparison a manager can act on. It is a claim's shape, not a judgement of value:
    a lane that claims a `.md` and a `.py` is `code`, because the code is what can break.
    """
    files = [str(p) for p in paths]
    if not files:
        return "unknown"
    if all(path.endswith(".md") for path in files):
        return "docs"
    if all(
        "/tests/" in path
        or "/test_" in path
        or path.startswith("test_")
        or ".spec." in path
        or ".test." in path
        or path.endswith(".svelte.ts")
        for path in files
        if not path.endswith(".md")
    ):
        return "test"
    return "code"
