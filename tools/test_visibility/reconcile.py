"""Read-only plan and reconciliation for the shadow pilot (Design B, no second runner).

The manifest in `pyproject.toml [tool.tdt.obligations]` supplies each claim's identity, owner,
path set, exact test files, required cases and named checks. This module plans from the
base+candidate change union, resolves named checks only through reviewed owner calls in code,
joins observed run rows to that plan, and renders one fact set for terminal, JSON and PR use.
It never executes a child, never writes a lake or receipt, and never computes an approval.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

from . import obligations

ENGINE_REVISION = "reconcile-v1"
SCOPES = ("edit", "domain", "prepush", "candidate", "audit")
SCOPE_LANES = {
    "edit": frozenset({"fast", "docs-static"}),
    "domain": frozenset({"fast", "docs-static", "db", "seam", "derived"}),
    "prepush": frozenset({"fast", "docs-static", "db", "seam", "derived", "print-a11y"}),
    "candidate": frozenset(obligations.LANES),
    "audit": frozenset(obligations.LANES),
}
NEXT_SCOPE = {
    "edit": "domain",
    "domain": "prepush",
    "prepush": "candidate",
    "candidate": "audit",
}
PARTIAL_EDIT = "EDIT ONLY — candidate not evaluated"
COMPLETE_DECISION = "EVIDENCE COMPLETE — OWNER REVIEW REQUIRED"
KNOWN_OUTCOMES = ("passed", "failed", "error", "skipped", "xfail", "xpass")
PROBLEM_CODES = (
    "stale_tree",
    "unparseable_row",
    "corrupt_row",
    "timeout",
    "cancelled",
    "interrupted",
)
ENV_NAME = re.compile(r"\b[A-Z][A-Z0-9_]{2,}\b")


@dataclass(frozen=True)
class ReviewedCall:
    id: str
    owner: str
    command: str


REVIEWED_CHECKS: dict[str, ReviewedCall] = {
    "uv run harness/bin/harness.py check --fail-on-seam": ReviewedCall(
        id="seam-check",
        owner="harness/bin/harness.py",
        command="uv run harness/bin/harness.py check --fail-on-seam",
    ),
    "make verify-docs": ReviewedCall(
        id="verify-docs",
        owner="Makefile:verify-docs",
        command="make verify-docs",
    ),
    "make walls-refresh": ReviewedCall(
        id="walls-refresh",
        owner="Makefile:walls-refresh",
        command="make walls-refresh",
    ),
}


@dataclass(frozen=True)
class ObservedCase:
    nodeid: str
    file: str
    outcome: str
    reason_code: str = ""
    skip_reason: str = ""


@dataclass(frozen=True)
class ObservedCheck:
    check_id: str
    outcome: str
    reason: str = ""


@dataclass(frozen=True)
class Observation:
    run_id: str
    base: str
    head: str
    tree_sha: str
    dirty: bool = False
    state: str = "complete"
    selected_files: tuple[str, ...] = ()
    rows: tuple[ObservedCase, ...] = ()
    checks: tuple[ObservedCheck, ...] = ()
    problems: tuple[str, ...] = ()
    trust_source: str = "lake"
    policy_sha256: str = ""
    selector_revision: str = ""
    attempt: int = 1


def resolve_check(identifier: str) -> ReviewedCall | None:
    """The reviewed owner call a manifest check identifier names, or None."""
    return REVIEWED_CHECKS.get(identifier)


def _sha(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _policy_sha(manifest: obligations.Manifest) -> str:
    rows = [
        {
            "id": entry.id,
            "lane": entry.lane,
            "claim": entry.claim,
            "applies_to": list(entry.applies_to),
            "tests": list(entry.tests),
            "checks": list(entry.checks),
            "enforced": list(entry.enforced),
            "owner": entry.owner,
            "why": entry.why,
            "required_cases": list(entry.required_cases),
            "severity": entry.severity,
            "approval": entry.approval,
        }
        for entry in manifest.entries
    ]
    return _sha(rows)


def _next_scope(scope: str, lane: str) -> str:
    order = list(SCOPES)
    start = order.index(scope) + 1
    for candidate in order[start:]:
        if lane in SCOPE_LANES[candidate]:
            return candidate
    return "audit"


def _test_owner_call(file: str) -> tuple[str, str]:
    runner = obligations.runner_of(file)
    target = "tests-fe" if runner == "frontend" else "tests"
    return target, f'make {target} FILES="{file}"'


def _prerequisite(skip_reason: str) -> str:
    match = ENV_NAME.search(skip_reason or "")
    return match.group(0) if match else ""


def _requirements(entry: obligations.Entry) -> list[dict[str, Any]]:
    reqs: list[dict[str, Any]] = []
    if entry.required_cases:
        for nodeid in entry.required_cases:
            file = nodeid.split("::", 1)[0]
            _target, command = _test_owner_call(file)
            reqs.append(
                {
                    "kind": "test",
                    "id": nodeid,
                    "file": file,
                    "nodeid": nodeid,
                    "case": nodeid.split("::", 1)[1],
                    "owner_call": command,
                    "command": command,
                    "prerequisite": "",
                    "reviewed": True,
                }
            )
    else:
        for file in entry.tests:
            _target, command = _test_owner_call(file)
            reqs.append(
                {
                    "kind": "test",
                    "id": file,
                    "file": file,
                    "nodeid": "",
                    "case": "",
                    "owner_call": command,
                    "command": command,
                    "prerequisite": "",
                    "reviewed": True,
                }
            )
    for identifier in entry.checks:
        call = resolve_check(identifier)
        if call is None:
            reqs.append(
                {
                    "kind": "check",
                    "id": identifier,
                    "check_id": "",
                    "owner_call": "",
                    "command": "",
                    "prerequisite": "",
                    "reviewed": False,
                    "reported": False,
                    "owner": "",
                }
            )
        else:
            reqs.append(
                {
                    "kind": "check",
                    "id": call.id,
                    "check_id": call.id,
                    "declared": identifier,
                    "owner_call": call.command,
                    "command": call.command,
                    "prerequisite": "",
                    "reviewed": True,
                    "reported": True,
                    "owner": call.owner,
                }
            )
    return reqs


def plan(
    manifest: obligations.Manifest,
    changed: tuple[str, ...],
    scope: str,
    *,
    base: str,
    head: str,
    tree_sha: str | None = None,
    dirty: bool = False,
    policy_sha256: str | None = None,
) -> dict[str, Any]:
    """Build the read-only plan: applicability, required witnesses and binding identity."""
    if scope not in SCOPES:
        raise ValueError(f"scope {scope!r} is not one of {', '.join(SCOPES)}")
    policy = policy_sha256 or _policy_sha(manifest)
    tree = tree_sha or head
    evaluation = obligations.evaluate(manifest, changed)
    claims: list[dict[str, Any]] = []
    for match in evaluation.matches:
        entry = match.entry
        applicable = match.state == "selected"
        deferred_to = ""
        if applicable and entry.lane not in SCOPE_LANES[scope]:
            deferred_to = _next_scope(scope, entry.lane)
        claims.append(
            {
                "id": entry.id,
                "claim": entry.claim,
                "owner": entry.owner,
                "lane": entry.lane,
                "severity": entry.severity,
                "approval": entry.approval,
                "applies_to": list(entry.applies_to),
                "matched_paths": list(match.matched),
                "applicability": "applicable" if applicable else "not applicable",
                "applicability_reason": match.detail,
                "requirements": _requirements(entry),
                "deferred_to": deferred_to,
            }
        )
    claims.append(
        {
            "id": "evidence-integrity",
            "claim": "Every required case is observed in evidence bound to this base, tree"
            " and policy.",
            "owner": "tools/test_visibility/reconcile.py",
            "lane": "fast",
            "severity": "hard",
            "approval": "owner",
            "applies_to": ["**"],
            "matched_paths": ["*"],
            "applicability": "applicable",
            "applicability_reason": "unconditional control",
            "requirements": [
                {
                    "kind": "control",
                    "id": "evidence-binding",
                    "check_id": "evidence-binding",
                    "owner_call": "make verify-changed",
                    "command": "make verify-changed",
                    "prerequisite": "",
                    "reviewed": True,
                    "owner": "tools/test_visibility/reconcile.py",
                }
            ],
            "deferred_to": "",
        }
    )
    witness = _sha(
        [
            {
                "id": claim["id"],
                "requirements": [
                    [req["kind"], req["id"], req.get("command", ""), req.get("reviewed")]
                    for req in claim["requirements"]
                ],
            }
            for claim in claims
        ]
    )
    return {
        "kind": "plan",
        "scope": scope,
        "identity": {
            "base": base,
            "head": head,
            "tree_sha": tree,
            "dirty": dirty,
            "policy_sha256": policy,
            "selector_revision": ENGINE_REVISION,
            "witness_sha256": witness,
        },
        "partial_banner": PARTIAL_EDIT if scope == "edit" else "",
        "computed_approval": False,
        "owner_review_required": True,
        "claims": claims,
    }


def plan_root(*args: Any, **kwargs: Any) -> dict[str, Any]:
    from .reconcile_evidence import plan_root as load

    return load(*args, **kwargs)


def load_observations(*args: Any, **kwargs: Any) -> list[Observation]:
    from .reconcile_evidence import load_observations as load

    return load(*args, **kwargs)


def reconcile(*args: Any, **kwargs: Any) -> dict[str, Any]:
    from .reconcile_reduce import reconcile as reduce_plan

    return reduce_plan(*args, **kwargs)


def explain(*args: Any, **kwargs: Any) -> dict[str, Any] | None:
    from .reconcile_reduce import explain as explained

    return explained(*args, **kwargs)


def render_terminal(*args: Any, **kwargs: Any) -> str:
    from .reconcile_render import render_terminal as render

    return render(*args, **kwargs)


def render_json(*args: Any, **kwargs: Any) -> str:
    from .reconcile_render import render_json as render

    return render(*args, **kwargs)


def render_pr(*args: Any, **kwargs: Any) -> str:
    from .reconcile_render import render_pr as render

    return render(*args, **kwargs)


def render_plan_lines(*args: Any, **kwargs: Any) -> list[str]:
    from .reconcile_render import render_plan_lines as render

    return render(*args, **kwargs)


def plan_exit_code(*args: Any, **kwargs: Any) -> int:
    from .reconcile_render import plan_exit_code as code

    return code(*args, **kwargs)


def run_scoped(*args: Any, **kwargs: Any) -> int:
    from .reconcile_cli import run_scoped as run

    return run(*args, **kwargs)
