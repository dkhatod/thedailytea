"""Render one reconciliation fact set for terminal, JSON and PR surfaces."""

from __future__ import annotations

import json
from typing import Any


def _identity_line(result: dict[str, Any]) -> str:
    ident = result["identity"]
    dirty = "dirty" if ident["dirty"] else "clean"
    return (
        f"scope {result['scope']} · base {ident['base']} · tree {ident['tree_sha']} ({dirty})"
        f" · policy {ident['policy_sha256']} · selector {ident['selector_revision']}"
        f" · witness {ident['witness_sha256']}"
    )


def render_terminal(result: dict[str, Any]) -> str:
    lines = [f"reconcile: {_identity_line(result)}"]
    if result.get("partial_banner"):
        lines.append(f"reconcile: {result['partial_banner']}")
    summary = result["summary"]
    counts = (
        f"{summary['pass']} pass · {summary['fail']} fail ·"
        f" {summary['not_applicable']} not applicable · {summary['deferred']} deferred ·"
        f" {summary['unknown']} unknown"
    )
    lines.append(
        f"reconcile: {result['decision']} · {counts} · owner review required; no computed approval"
    )
    if result.get("observations"):
        lines.append(
            "reconcile: observations — "
            + ", ".join(
                f"{obs['run_id']} ({obs['trust_source']}, attempt {obs['attempt']})"
                for obs in result["observations"]
            )
        )
    for claim in result["claims"]:
        flag = " · HOLD" if claim["hold"] else ""
        lines.append(f"  {claim['disposition']}{flag} · {claim['id']} · {claim['claim']}")
        if claim.get("deferred_to"):
            lines.append(f"    deferred_to: {claim['deferred_to']}")
        if claim.get("approval") == "owner":
            lines.append("    owner decision required; no computed approval")
        lines.append(f"    reason [{claim['reason_code']}]: {claim['reason']}")
        if claim.get("matched_paths") and claim["applicability"] == "applicable":
            lines.append(f"    matched: {', '.join(claim['matched_paths'])}")
        if claim.get("observed_runs"):
            lines.append(f"    observed: {', '.join(claim['observed_runs'])}")
        if claim.get("next_action"):
            lines.append(f"    next: {claim['next_action']}")
    return "\n".join(lines)


def render_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)


def render_pr(result: dict[str, Any]) -> str:
    lines = [
        f"## Reconciliation · {result['scope']}",
        "",
        f"**{result['decision']}** · owner review required; no computed approval",
        "",
        f"- identity: {_identity_line(result)}",
        f"- summary: {result['summary']['pass']} pass, {result['summary']['fail']} fail,"
        f" {result['summary']['not_applicable']} not applicable,"
        f" {result['summary']['deferred']} deferred, {result['summary']['unknown']} unknown",
    ]
    if result.get("partial_banner"):
        lines.append(f"- partial: {result['partial_banner']}")
    if result.get("observations"):
        lines.append(
            "- observations: "
            + ", ".join(
                f"{obs['run_id']} ({obs['trust_source']}, attempt {obs['attempt']})"
                for obs in result["observations"]
            )
        )
    for claim in result["claims"]:
        if claim.get("approval") == "owner":
            lines.append(f"- owner decision required (no computed approval): {claim['id']}")
    lines += [
        "",
        "| Claim | Disposition | Reason | Next action |",
        "| --- | --- | --- | --- |",
    ]
    for claim in result["claims"]:
        disposition = claim["disposition"] + (" + HOLD" if claim["hold"] else "")
        reason = f"{claim['reason_code']}: {claim['reason']}".replace("|", "/")
        next_action = (claim.get("next_action") or "-").replace("|", "/")
        lines.append(f"| {claim['id']} | {disposition} | {reason} | {next_action} |")
    return "\n".join(lines)


def render_plan_lines(plan_data: dict[str, Any]) -> list[str]:
    ident = plan_data["identity"]
    lines = [
        f"plan: scope {plan_data['scope']} · base {ident['base']} · tree {ident['tree_sha'][:12]}"
        f" · policy {ident['policy_sha256'][:12]} · witness {ident['witness_sha256'][:12]}"
    ]
    if plan_data.get("partial_banner"):
        lines.append(f"  {plan_data['partial_banner']}")
    for claim in plan_data["claims"]:
        if claim["id"] == "evidence-integrity":
            continue
        if claim["applicability"] != "applicable":
            lines.append(f"  not applicable {claim['id']} — {claim['applicability_reason']}")
            continue
        if claim.get("deferred_to"):
            lines.append(
                f"  deferred {claim['id']} -> {claim['deferred_to']} — lane {claim['lane']}"
                " needs a wider scope"
            )
            continue
        matched = ", ".join(claim["matched_paths"])
        required = [req for req in claim["requirements"] if not req.get("reported")]
        reported = [req for req in claim["requirements"] if req.get("reported")]
        suffix = (
            f" + {len(reported)} reported owner call(s)" if reported else ""
        )
        lines.append(
            f"  {claim['id']} [{claim['lane']}] <- {matched} ·"
            f" {len(required)} required witness(es){suffix}"
        )
        for req in required:
            if req["reviewed"] and req.get("command"):
                lines.append(f"      {req['command']}")
            else:
                lines.append("      unreviewed check identifier — no command executed")
        for req in reported:
            lines.append(f"      reported (not run): {req['command']}")
    return lines


def plan_exit_code(plan_data: dict[str, Any]) -> int:
    named = any(
        claim["applicability"] == "applicable"
        and not claim.get("deferred_to")
        and claim["id"] != "evidence-integrity"
        for claim in plan_data["claims"]
    )
    return 0 if named else 1
