"""Read-only reconciliation reducer: dispositions from bound observations."""

from __future__ import annotations

from typing import Any

from .reconcile import (
    COMPLETE_DECISION,
    KNOWN_OUTCOMES,
    PARTIAL_EDIT,
    Observation,
    _prerequisite,
)


def _problem_reason(run_id: str, code: str) -> str:
    messages = {
        "stale_tree": f"observation {run_id} does not bind this base, tree, policy or"
        " dirty snapshot",
        "unparseable_row": f"observation {run_id} carries an unreadable row",
        "corrupt_row": f"observation {run_id} contradicts its own recorded counts",
        "timeout": f"observation {run_id} timed out",
        "cancelled": f"observation {run_id} was cancelled",
        "interrupted": f"observation {run_id} was interrupted before a complete result",
    }
    return messages.get(code, f"observation {run_id} is {code}")


def _problem_next(code: str, base: str) -> str:
    if code == "stale_tree":
        return (
            f"make verify-changed BASE={base} (strict default) on this clean tree, then"
            " re-run the scoped explain; do not reuse stale evidence"
        )
    if code in ("unparseable_row", "corrupt_row"):
        return (
            "make visibility-ingest and repair the unreadable lake/receipt row, then"
            " re-run the scoped explain; do not treat it as evidence"
        )
    if code in ("timeout", "cancelled", "interrupted"):
        return (
            "rerun the interrupted owner command to completion on this exact tree and"
            " keep the first result"
        )
    return f"produce a bound observation with make verify-changed BASE={base}"


def _observation_problems(obs: Observation, identity: dict[str, Any], scope: str) -> list[str]:
    found = list(obs.problems)
    state = obs.state
    if state not in ("complete",):
        mapped = {
            "timeout": "timeout",
            "cancelled": "cancelled",
            "interrupted": "interrupted",
            "unparseable": "unparseable_row",
            "corrupt": "corrupt_row",
        }.get(state, "unparseable_row")
        found.append(mapped)
    if (
        obs.base != identity["base"]
        or obs.head != identity["head"]
        or obs.tree_sha != identity["tree_sha"]
        or obs.policy_sha256 != identity["policy_sha256"]
        or obs.selector_revision != identity["selector_revision"]
        or bool(obs.dirty) != bool(identity["dirty"])
    ):
        found.append("stale_tree")
    if obs.dirty and scope != "edit":
        found.append("stale_tree")
    if obs.trust_source == "local-dirty" and scope != "edit":
        found.append("stale_tree")
    for row in obs.rows:
        if row.outcome not in KNOWN_OUTCOMES or not row.nodeid or not row.file:
            found.append("unparseable_row")
    for check in obs.checks:
        if check.outcome not in KNOWN_OUTCOMES or not check.check_id:
            found.append("unparseable_row")
    return list(dict.fromkeys(found))


def _skipped_next(req: dict[str, Any], skip_reason: str) -> str:
    env = _prerequisite(skip_reason)
    prefix = f"{env}=<set> " if env else ""
    return f"{prefix}{req['command']}"


def _aggregate(
    outcomes: list[tuple[str, str, str, str, str]], req: dict[str, Any]
) -> dict[str, Any]:
    fails = [one for one in outcomes if one[0] == "fail"]
    if fails:
        _status, code, reason, _next, _run = fails[0]
        return {
            "status": "fail",
            "reason_code": code,
            "reason": reason,
            "next_action": req["command"],
        }
    passes = [one for one in outcomes if one[0] == "pass"]
    unknowns = [one for one in outcomes if one[0] == "unknown"]
    if unknowns and passes:
        _status, code, reason, next_action, _run = unknowns[0]
        return {
            "status": "unknown",
            "reason_code": "conflict",
            "reason": f"conflicting observations: pass and {code} ({reason})",
            "next_action": next_action,
        }
    if unknowns:
        _status, code, reason, next_action, _run = unknowns[0]
        return {
            "status": "unknown",
            "reason_code": code,
            "reason": reason,
            "next_action": next_action,
        }
    return {
        "status": "pass",
        "reason_code": "observed_pass",
        "reason": f"{len(passes)} observation(s) passed the required witness",
        "next_action": "",
    }


def _evaluate_test(
    req: dict[str, Any], clean: list[Observation]
) -> tuple[dict[str, Any], list[str]]:
    file = req["file"]
    nodeid = req["nodeid"]
    examined: list[Observation] = []
    for obs in clean:
        selected = set(obs.selected_files)
        wildcard = "**" in selected or "*" in selected
        rows_for_file = [
            row for row in obs.rows if row.file == file or row.nodeid.startswith(f"{file}::")
        ]
        if wildcard or file in selected or nodeid in selected or rows_for_file:
            examined.append(obs)
    if not examined:
        return (
            {
                "status": "unknown",
                "reason_code": "no_required_case",
                "reason": f"no observed run executed {req['id']}",
                "next_action": req["command"],
            },
            [],
        )
    outcomes: list[tuple[str, str, str, str, str]] = []
    runs: list[str] = []
    for obs in examined:
        runs.append(obs.run_id)
        file_rows = [
            row for row in obs.rows if row.file == file or row.nodeid.startswith(f"{file}::")
        ]
        bad = [row for row in file_rows if row.outcome in ("failed", "error")]
        if nodeid:
            matches = [
                row
                for row in obs.rows
                if row.nodeid == nodeid or row.nodeid.startswith(f"{nodeid}[")
            ]
            failed_matches = [row for row in matches if row.outcome in ("failed", "error")]
            if failed_matches:
                failed = failed_matches[0]
                message = f"required case {failed.nodeid} failed"
                if failed.reason_code:
                    message += f" ({failed.reason_code})"
                outcomes.append(("fail", "failed", message, req["command"], obs.run_id))
                continue
            if bad:
                failed = bad[0]
                message = (
                    f"pre-existing hard breach in {failed.nodeid}: required witness file is red"
                )
                outcomes.append(("fail", "failed", message, req["command"], obs.run_id))
                continue
            if not matches:
                outcomes.append(
                    (
                        "unknown",
                        "missing_case",
                        f"required case {nodeid} was not executed (selected without its case)",
                        req["command"],
                        obs.run_id,
                    )
                )
                continue
            row = next((one for one in matches if one.outcome != "passed"), None)
            if row is None:
                outcomes.append(("pass", "observed_pass", "", "", obs.run_id))
                continue
        else:
            if bad:
                failed = bad[0]
                outcomes.append(
                    (
                        "fail",
                        "failed",
                        f"required witness {failed.nodeid} failed",
                        req["command"],
                        obs.run_id,
                    )
                )
                continue
            if not file_rows:
                outcomes.append(
                    (
                        "unknown",
                        "missing_case",
                        f"required witness file {file} has no observed case",
                        req["command"],
                        obs.run_id,
                    )
                )
                continue
            if all(one.outcome == "passed" for one in file_rows):
                outcomes.append(("pass", "observed_pass", "", "", obs.run_id))
                continue
            row = next((one for one in file_rows if one.outcome != "passed"), file_rows[0])
        if row.outcome == "passed":
            outcomes.append(("pass", "observed_pass", "", "", obs.run_id))
        elif row.outcome == "skipped":
            reason = f"required case {row.nodeid} skipped"
            if row.skip_reason:
                reason += f": {row.skip_reason}"
            outcomes.append(
                ("unknown", "skipped", reason, _skipped_next(req, row.skip_reason), obs.run_id)
            )
        elif row.outcome in ("xfail", "xpass"):
            outcomes.append(
                (
                    "unknown",
                    "unexpected_xfail",
                    f"required case {row.nodeid} produced {row.outcome}",
                    req["command"],
                    obs.run_id,
                )
            )
        elif row.outcome in ("failed", "error"):
            outcomes.append(
                ("fail", "failed", f"required case {row.nodeid} failed", req["command"], obs.run_id)
            )
        else:
            outcomes.append(
                (
                    "unknown",
                    "unparseable_row",
                    f"required case {row.nodeid} has unreadable outcome {row.outcome!r}",
                    req["command"],
                    obs.run_id,
                )
            )
    result = _aggregate(outcomes, req)
    return result, runs


def _evaluate_check(
    req: dict[str, Any], clean: list[Observation]
) -> tuple[dict[str, Any], list[str]]:
    if not req.get("reviewed"):
        return (
            {
                "status": "unknown",
                "reason_code": "unreviewed_check",
                "reason": "obligation names a check identifier that is not a reviewed owner"
                " call; no manifest command string is executed",
                "next_action": "add a reviewed owner call in"
                " tools/test_visibility/reconcile.py::REVIEWED_CHECKS",
            },
            [],
        )
    check_id = req["check_id"]
    examined: list[Observation] = []
    outcomes: list[tuple[str, str, str, str, str]] = []
    runs: list[str] = []
    for obs in clean:
        match = next((one for one in obs.checks if one.check_id == check_id), None)
        if match is None:
            continue
        examined.append(obs)
        runs.append(obs.run_id)
        if match.outcome == "passed":
            outcomes.append(("pass", "observed_pass", "", "", obs.run_id))
        elif match.outcome in ("failed", "error"):
            outcomes.append(
                ("fail", "failed", f"reviewed check {check_id} failed", req["command"], obs.run_id)
            )
        elif match.outcome == "skipped":
            outcomes.append(
                (
                    "unknown",
                    "skipped",
                    f"reviewed check {check_id} skipped"
                    + (f": {match.reason}" if match.reason else ""),
                    req["command"],
                    obs.run_id,
                )
            )
        elif match.outcome in ("xfail", "xpass"):
            outcomes.append(
                (
                    "unknown",
                    "unexpected_xfail",
                    f"reviewed check {check_id} produced {match.outcome}",
                    req["command"],
                    obs.run_id,
                )
            )
        else:
            outcomes.append(
                (
                    "unknown",
                    "unparseable_row",
                    f"reviewed check {check_id} has unreadable outcome {match.outcome!r}",
                    req["command"],
                    obs.run_id,
                )
            )
    if not examined:
        return (
            {
                "status": "deferred",
                "reason_code": "reported_check",
                "reason": f"reviewed owner call {req['command']} is reported, not executed by"
                " shadow reconciliation",
                "next_action": req["command"],
            },
            [],
        )
    return _aggregate(outcomes, req), runs


def _evaluate_claim(
    claim: dict[str, Any],
    clean: list[Observation],
    all_observations: list[Observation],
    identity: dict[str, Any],
) -> dict[str, Any]:
    applicability = claim["applicability"]
    if applicability != "applicable":
        return {
            "disposition": "not applicable",
            "reason_code": "non_match",
            "reason": claim["applicability_reason"],
            "next_action": "",
            "observed_runs": [],
        }
    if claim.get("deferred_to"):
        return {
            "disposition": "deferred",
            "reason_code": "deferred_scope",
            "reason": f"lane {claim['lane']} is deferred to scope {claim['deferred_to']}",
            "next_action": f"make verify-changed ARGS='--scope {claim['deferred_to']}"
            f" --explain {claim['id']}'",
            "observed_runs": [],
        }
    if claim["id"] == "evidence-integrity":
        if not all_observations:
            return {
                "disposition": "unknown",
                "reason_code": "no_required_case",
                "reason": "no observed run is bound to this plan",
                "next_action": "produce a bound observation: run make verify-changed"
                ' (strict default) or make tests FILES="<required file>"',
                "observed_runs": [],
            }
        bad: list[tuple[str, str]] = []
        for obs in all_observations:
            problems = _observation_problems(obs, identity, claim.get("scope", ""))
            for problem in problems:
                bad.append((obs.run_id, problem))
        if bad:
            run_id, code = bad[0]
            return {
                "disposition": "unknown",
                "reason_code": code,
                "reason": _problem_reason(run_id, code),
                "next_action": _problem_next(code, identity["base"]),
                "observed_runs": [obs.run_id for obs in all_observations],
            }
        return {
            "disposition": "pass",
            "reason_code": "observed_pass",
            "reason": f"{len(all_observations)} observation(s) bound to base/tree/policy/witness",
            "next_action": "",
            "observed_runs": [obs.run_id for obs in all_observations],
        }
    if not clean:
        if all_observations:
            bad_obs = all_observations[0]
            problems = _observation_problems(bad_obs, identity, claim.get("scope", "domain"))
            code = problems[0] if problems else "stale_tree"
            return {
                "disposition": "unknown",
                "reason_code": code,
                "reason": _problem_reason(bad_obs.run_id, code),
                "next_action": _problem_next(code, identity["base"]),
                "observed_runs": [obs.run_id for obs in all_observations],
            }
        first = (
            claim["requirements"][0]["command"] if claim["requirements"] else "make verify-changed"
        )
        return {
            "disposition": "unknown",
            "reason_code": "no_required_case",
            "reason": f"no observed run executed the required witnesses for {claim['id']}",
            "next_action": first or "make verify-changed",
            "observed_runs": [],
        }
    results = []
    runs: list[str] = []
    for req in claim["requirements"]:
        if req["kind"] == "test":
            outcome, seen_runs = _evaluate_test(req, clean)
        elif req["kind"] == "check":
            outcome, seen_runs = _evaluate_check(req, clean)
        else:
            outcome, seen_runs = (
                {
                    "status": "unknown",
                    "reason_code": "unparseable_row",
                    "reason": "unrecognised requirement kind",
                    "next_action": req.get("command") or "make verify-changed",
                },
                [],
            )
        results.append(outcome)
        runs.extend(seen_runs)
    if any(one["status"] == "fail" for one in results):
        failed = next(one for one in results if one["status"] == "fail")
        return {
            "disposition": "fail",
            "reason_code": failed["reason_code"],
            "reason": failed["reason"],
            "next_action": failed["next_action"],
            "observed_runs": sorted(set(runs)),
        }
    if any(one["status"] == "unknown" for one in results):
        unknown = next(one for one in results if one["status"] == "unknown")
        return {
            "disposition": "unknown",
            "reason_code": unknown["reason_code"],
            "reason": unknown["reason"],
            "next_action": unknown["next_action"],
            "observed_runs": sorted(set(runs)),
        }
    passes = [one for one in results if one["status"] == "pass"]
    reported = [one for one in results if one["status"] == "deferred"]
    if passes:
        return {
            "disposition": "pass",
            "reason_code": "observed_pass",
            "reason": f"all {len(passes)} required witness(es) observed",
            "next_action": "",
            "observed_runs": sorted(set(runs)),
        }
    if reported:
        return {
            "disposition": "deferred",
            "reason_code": "reported_checks",
            "reason": f"{len(reported)} reviewed owner call(s) reported, not executed by"
            " shadow reconciliation",
            "next_action": " ; ".join(
                one["next_action"] for one in reported if one.get("next_action")
            ),
            "observed_runs": sorted(set(runs)),
        }
    return {
        "disposition": "deferred",
        "reason_code": "no_shadow_witness",
        "reason": "claim has no test witness observed by shadow reconciliation",
        "next_action": "make verify-changed",
        "observed_runs": sorted(set(runs)),
    }


def reconcile(
    plan_data: dict[str, Any], observations: list[Observation] | tuple[Observation, ...]
) -> dict[str, Any]:
    """Join observed evidence to the plan; unknown always holds, never a computed approval."""
    identity = dict(plan_data["identity"])
    scope = plan_data["scope"]
    observations = list(observations)
    evaluated = []
    for obs in observations:
        if _observation_problems(obs, identity, scope):
            evaluated.append((obs, False))
        else:
            evaluated.append((obs, True))
    clean = [obs for obs, ok in evaluated if ok]
    evidence_problems: dict[str, list[str]] = {}
    for obs, ok in evaluated:
        if not ok:
            evidence_problems[obs.run_id] = _observation_problems(obs, identity, scope)
    claims: list[dict[str, Any]] = []
    for raw in plan_data["claims"]:
        claim = {
            **raw,
            "requirements": [dict(req) for req in raw["requirements"]],
            "scope": scope,
        }
        outcome = _evaluate_claim(claim, clean, observations, identity)
        claim.pop("scope", None)
        blocking = claim["severity"] == "hard"
        hold = blocking and outcome["disposition"] == "unknown"
        claim.update(
            {
                "disposition": outcome["disposition"],
                "reason_code": outcome["reason_code"],
                "reason": outcome["reason"],
                "next_action": outcome["next_action"],
                "observed_runs": outcome["observed_runs"],
                "hold": hold,
            }
        )
        claims.append(claim)
    summary = {
        "total": len(claims),
        "pass": sum(1 for one in claims if one["disposition"] == "pass"),
        "fail": sum(1 for one in claims if one["disposition"] == "fail"),
        "not_applicable": sum(1 for one in claims if one["disposition"] == "not applicable"),
        "deferred": sum(1 for one in claims if one["disposition"] == "deferred"),
        "unknown": sum(1 for one in claims if one["disposition"] == "unknown"),
    }
    hold_any = any(one["hold"] for one in claims)
    fail_hard = any(one["disposition"] == "fail" and one["severity"] == "hard" for one in claims)
    evaluated_product = any(
        one["disposition"] in ("pass", "fail") and one["id"] != "evidence-integrity"
        for one in claims
    )
    partial = plan_data.get("partial_banner", "")
    if fail_hard:
        decision = "FAIL"
        exit_code = 1
    elif hold_any:
        decision = "HOLD"
        exit_code = 2
    elif scope == "edit" and not evaluated_product:
        decision = partial or PARTIAL_EDIT
        exit_code = 2
    elif scope == "edit":
        decision = partial or PARTIAL_EDIT
        exit_code = 0
    else:
        decision = COMPLETE_DECISION
        exit_code = 0
    return {
        "kind": "reconcile",
        "scope": scope,
        "identity": identity,
        "partial_banner": partial,
        "decision": decision,
        "computed_approval": False,
        "owner_review_required": True,
        "summary": summary,
        "claims": claims,
        "observations": [
            {
                "run_id": obs.run_id,
                "trust_source": obs.trust_source,
                "attempt": obs.attempt,
                "dirty": obs.dirty,
                "state": obs.state,
                "problems": list(evidence_problems.get(obs.run_id, [])),
            }
            for obs in observations
        ],
        "exit_code": exit_code,
    }


def explain(result: dict[str, Any], claim_id: str) -> dict[str, Any] | None:
    """The explained view keeps the same claim object; it never re-renders facts."""
    match = next((one for one in result["claims"] if one["id"] == claim_id), None)
    if match is None:
        return None
    return {**result, "claims": [match], "explained_claim": claim_id}
