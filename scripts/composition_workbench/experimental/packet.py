"""What an agent receives: the pages, the facts, the measurements, and the gaps.

An agent that reads a table of fill percentages will report on fill percentages.
It cannot see that a page has a headline with nothing under it, that the same
picture printed twice, or that a claim on the wall came from a build two turns
old. This module assembles the packet that makes a review possible: the plan's
own structured facts, the check results with their states, the renderer's
identity, and a short list of "inspect this" observations that are deliberately
not verdicts.

Three rules, learned from agents disagreeing about pages that no longer existed:

1. **Every packet names its revision.** Artifact hash, code revision, dirty state,
   plan hash, look. A screenshot without a revision is a claim about the past.
2. **A measurement that did not run says so.** `unknown` is a state, not a pass.
3. **The packet never judges taste.** It says where to look and what it could not
   verify. The owner's taste and the reviewer's eye remain the authority.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..model import Scenario
from . import roles
from .judge import Verdict, judge
from .look import Look
from .measure import Measure
from .plan import EditionPlan, plan_json
from .reading import TASKS, claims
from .verify import ORPHAN_ROWS, check

#: Rows with no region on them that are worth an eye. Below this a gap is air
#: between blocks; above it a reader notices a hole.
HOLE_ROWS = 6

#: A run of the same device this long is an observation, not a defect.
RUN_LENGTH = 3


@dataclass(frozen=True, slots=True)
class Observation:
    """Something to look at, with the evidence that produced it."""

    kind: str
    page: int
    note: str
    evidence: dict[str, Any] = field(default_factory=dict)


def _git() -> dict[str, Any]:
    """The code revision a packet belongs to, dirty tree included."""
    git = shutil.which("git")
    if git is None:
        return {"head": "unknown", "dirty": None}
    try:
        head = subprocess.run(  # noqa: S603 - a fixed git argument list
            [git, "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(  # noqa: S603 - a fixed git argument list
                [git, "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        )
        return {"head": head, "dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        return {"head": "unknown", "dirty": None}


def _digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:16]


def _holes(m: Measure, plan: EditionPlan) -> list[Observation]:
    """Rows a page prints nothing on, counted between printed blocks."""
    out: list[Observation] = []
    for page in plan.pages:
        capacity = m.capacity_for(page.number)
        inked: set[int] = set()
        for region in page.regions:
            inked.update(range(region.row, region.bottom))
        for label in page.labels:
            inked.update(range(label.row, label.row + label.rows))
        top = m.top_rows(page.number)
        run = 0
        worst = 0
        start = top
        for row in range(top, capacity):
            if row in inked:
                run = 0
            else:
                if run == 0:
                    start = row
                run += 1
                if run > worst:
                    worst, worst_start = run, start
        if worst >= HOLE_ROWS:
            out.append(
                Observation(
                    kind="unoccupied-band",
                    page=page.number,
                    note=(
                        f"page {page.number} prints nothing on {worst} rows in one band, "
                        f"from row {worst_start}. Inside a reserved box or on the sheet?"
                    ),
                    evidence={
                        "rows": worst,
                        "from_row": worst_start,
                        "capacity": capacity,
                        "used": page.used_rows,
                    },
                )
            )
    return out


def _repeats(plan: EditionPlan) -> list[Observation]:
    out: list[Observation] = []
    seen: dict[str, list[int]] = {}
    for page in plan.pages:
        for region in page.regions:
            seen.setdefault(region.part.item_id, []).append(page.number)
    for device in {page.device for page in plan.pages}:
        run: list[int] = []
        for page in plan.pages:
            if page.device != device:
                if len(run) >= RUN_LENGTH:
                    out.append(
                        Observation(
                            kind="device-run",
                            page=run[0],
                            note=(
                                f"pages {run[0]}-{run[-1]} all use {device}. "
                                "Right for one long read, monotonous otherwise."
                            ),
                            evidence={"device": device, "pages": list(run)},
                        )
                    )
                run = []
                continue
            run.append(page.number)
        if len(run) >= RUN_LENGTH:
            out.append(
                Observation(
                    kind="device-run",
                    page=run[0],
                    note=f"pages {run[0]}-{run[-1]} all use {device}.",
                    evidence={"device": device, "pages": list(run)},
                )
            )
    return out


def _short_titles(m: Measure, plan: EditionPlan) -> list[Observation]:
    out: list[Observation] = []
    for page in plan.pages:
        for region in page.regions:
            if region.role in {"story", "lead"} and region.rows <= ORPHAN_ROWS:
                out.append(
                    Observation(
                        kind="orphan-headline",
                        page=page.number,
                        note=(
                            f"page {page.number}: {region.part.item_id} gets "
                            f"{region.rows} rows, so its headline has no reading under it."
                        ),
                        evidence={"slot": region.slot, "rows": region.rows},
                    )
                )
    return out


def _jumps(plan: EditionPlan) -> list[Observation]:
    out: list[Observation] = []
    for index, page in enumerate(plan.pages[:-1]):
        for region in page.regions:
            if region.part.end < 0:
                continue
            item = region.part.item_id
            following = plan.pages[index + 1]
            resumed = any(
                later.part.item_id == item and later.part.start > region.part.end
                for later in following.regions
            )
            if resumed and region.role == "brief":
                out.append(
                    Observation(
                        kind="brief-continues",
                        page=page.number,
                        note=(
                            f"page {page.number}: a brief ({item}) continues on page "
                            f"{following.number}. A brief should print whole."
                        ),
                        evidence={"item": item, "next": following.number},
                    )
                )
    return out


def _slack(probe: dict[str, Any] | None) -> list[Observation]:
    """Air the browser found inside a reserved box, with the number."""
    out: list[Observation] = []
    for page in (probe or {}).get("pages") or ():
        slack = float(page.get("slack_rows") or 0)
        if slack < HOLE_ROWS:
            continue
        out.append(
            Observation(
                kind="measured-slack",
                page=int(str(page.get("page", "0")).lstrip("p") or 0),
                note=(
                    f"{page.get('page')}: the browser measured {slack:.1f} rows the plan "
                    "reserved and the text did not use, inside its regions."
                ),
                evidence={
                    "slack_rows": slack,
                    "rows": page.get("rows"),
                    "content_rows": page.get("content_rows"),
                },
            )
        )
    for page in (probe or {}).get("pages") or ():
        for clipped in page.get("clipped") or ():
            out.append(
                Observation(
                    kind="measured-clip",
                    page=int(str(page.get("page", "0")).lstrip("p") or 0),
                    note=(
                        f"{page.get('page')}: {clipped['item']} prints "
                        f"{clipped['rows']:.1f} rows past its box: text the reader "
                        "cannot see."
                    ),
                    evidence=dict(clipped),
                )
            )
    return out


def observations(
    m: Measure,
    plan: EditionPlan,
    verdict: Verdict,
    probe: dict[str, Any] | None = None,
) -> list[Observation]:
    """Everything worth an eye, in page order. Not a score."""
    found = [
        *_holes(m, plan),
        *_repeats(plan),
        *_short_titles(m, plan),
        *_jumps(plan),
        *_slack(probe),
    ]
    if len(plan.pages) == 1:
        found.append(
            Observation(
                kind="one-page-edition",
                page=1,
                note=(
                    "one page: fill and cells are reported, not graded, so a pass here "
                    "says nothing about how full the sheet is."
                ),
                evidence={"used": plan.pages[0].used_rows},
            )
        )
    return sorted(found, key=lambda obs: (obs.page, obs.kind))


def _pages(m: Measure, plan: EditionPlan) -> list[dict[str, Any]]:
    """The plan's own facts, one record per page, in reading order."""
    written = claims(m, plan)
    out: list[dict[str, Any]] = []
    for page, claim in zip(plan.pages, written, strict=True):
        out.append(
            {
                "page": page.number,
                "role": page.role,
                "role_reason": page.role_reason,
                "device": page.device,
                "used": page.used_rows,
                "capacity": m.capacity_for(page.number),
                "task": claim.task,
                "predicted_focus": claim.focus,
                "predicted_focus_reason": claim.focus_reason,
                "regions": [
                    {
                        "slot": region.slot,
                        "role": region.role,
                        "layout": region.layout,
                        "span": region.span,
                        "col": region.col,
                        "row": region.row,
                        "rows": region.rows,
                        "item": region.part.item_id,
                        "blocks": [region.part.start, region.part.end],
                        "event": (
                            "drop-cap"
                            if region.drop_cap
                            else "pull-quote"
                            if region.pull_quote
                            else "figure"
                            if region.figure
                            else None
                        ),
                    }
                    for region in page.regions
                ],
                "labels": [asdict(label) for label in page.labels],
            }
        )
    return out


def packet(
    scenario: Scenario,
    plan: EditionPlan,
    *,
    look: Look,
    corpus: str,
    renderer: str = "experimental proof renderer",
    probe: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One revision-specific record of an edition, for an agent to review."""
    m = Measure(scenario, chosen_look=look)
    scenario = m.scenario
    verdict = judge(scenario, plan, drift=(probe or {}).get("pages"))
    problems = check(scenario, plan)
    raw = plan_json(plan)
    return {
        "corpus": corpus,
        "renderer": renderer,
        "revision": {
            "code": _git(),
            "artifact": _digest(raw),
            "plan": _digest(raw),
            "look": {
                "name": look.name,
                "devices": sorted(look.devices),
                "weights": look.weights,
            },
            "scenario": _digest(
                {
                    "name": scenario.name,
                    "origin": scenario.origin,
                    "items": {
                        key: list(item.body)
                        for key, item in scenario.items.items()
                    },
                }
            ),
        },
        "checks": [
            {"name": check_.name, "state": check_.state, "detail": check_.detail}
            for check_ in verdict.checks
        ],
        "numbers": verdict.numbers,
        "problems": problems,
        "probe": probe
        or {
            "state": "not run",
            "note": (
                "the browser drift probe has not run for this edition: planned rows "
                "are not proof of the drawn page, and every height here is a claim"
            ),
        },
        "page_claims": {str(claim.page): {"task": claim.task} for claim in claims(m, plan)},
        "pages": _pages(m, plan),
        "sequence": {
            "roles": [page.role for page in plan.pages],
            "problems": roles.sequence_problems(plan.pages),
            "notes": list(plan.notes),
        },
        "observations": [asdict(obs) for obs in observations(m, plan, verdict, probe)],
        "tasks": TASKS,
    }


def write(packet_data: dict[str, Any], out: Path) -> Path:
    """Write the packet where an agent can read it, and a short summary beside it."""
    out.mkdir(parents=True, exist_ok=True)
    # A corpus name can hold a slash ("harbour / paper-7"), which is a directory
    # separator on disk: the first packet wrote into a path that did not exist.
    key = re.sub(r"[^a-z0-9]+", "-", packet_data["corpus"].lower()).strip("-")
    (out / f"{key}.json").write_text(json.dumps(packet_data, indent=1, sort_keys=False))
    (out / f"{key}.md").write_text(summary(packet_data))
    return out / f"{key}.json"


def summary(data: dict[str, Any]) -> str:
    """Six lines an agent can read before opening the evidence."""
    numbers = data["numbers"]
    grades = " (fill and cells not graded) " if numbers.get("single_page") else ""
    failed = [check_["name"] for check_ in data["checks"] if check_["state"] == "fail"]
    unknown = [check_["name"] for check_ in data["checks"] if check_["state"] == "unknown"]
    lines = [
        f"# {data['corpus']}",
        "",
        f"- revision: code {data['revision']['code']['head']} "
        f"({'dirty' if data['revision']['code']['dirty'] else 'clean'}), "
        f"plan {data['revision']['artifact']}, look {data['revision']['look']['name']}",
        f"- renderer: {data['renderer']}",
        f"- {numbers['pages']} pages · rows {numbers['fill']:.0%} · "
        f"cells {numbers['cells']:.0%} · worst gap {numbers['worst_gap']}{grades}",
        f"- fails: {', '.join(failed) or 'none'} · unknown: {', '.join(unknown) or 'none'} "
        f"· problems: {len(data['problems'])}",
        f"- probe: {data['probe']['state']}",
        "",
        "## Inspect these",
        "",
    ]
    lines += [f"- page {obs['page']}: {obs['note']}" for obs in data["observations"]] or [
        "- nothing flagged"
    ]
    return "\n".join(lines) + "\n"


__all__ = ["HOLE_ROWS", "Observation", "observations", "packet", "summary", "write"]
