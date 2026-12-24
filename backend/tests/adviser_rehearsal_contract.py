"""The offline adviser contract: fail-closed validator, sealed record and outcome evidence.

Pure typed rules over the declared fixture scope, using the product JCS byte owner. No product
runtime, schema, API, writer or model exists in this module.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.services.jcs import jcs_bytes

SCOPE_DIGEST = "sha256:22b584a5199284737757fa30830df0667a0a2db720ec2a4452866987cbfbe0fd"
PROPOSAL_DIGEST = "sha256:70b3b8800ac52ca1ff5d2a808a61d6d6b0671b8124f3328315bb235aa5c95b98"
ALLOWED_REASON_REFS: dict[str, frozenset[str]] = {
    "editor.advice_weight": frozenset({"weight"}),
    "editor.advice_minutes": frozenset({"minutes"}),
    "editor.advice_mode": frozenset({"mode"}),
    "editor.advice_kind": frozenset({"kind"}),
    "editor.advice_desk": frozenset({"desk"}),
    "editor.advice_rule": frozenset({"rule"}),
}
ALLOWED_ENVELOPE = frozenset(
    {
        "proposal_version",
        "decision_kind",
        "policy_version",
        "scoped_input_digest",
        "order",
        "rationale",
        "abstain",
    }
)
ABSTAIN_CODES = ("no_preference", "menu_inadequate")


@dataclass(frozen=True)
class Verdict:
    status: str
    code: str
    params: dict[str, Any]
    accepted_order: tuple[str, ...] | None = None
    proposal_digest: str | None = None
    abstain: str | None = None


@dataclass(frozen=True)
class Delivery:
    verdict: Verdict
    record: dict[str, Any]
    sealed_before: dict[str, Any] | None
    sealed_after: dict[str, Any] | None
    late_entry: dict[str, Any] | None


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(jcs_bytes(value)).hexdigest()


def merge_patch(target: Any, patch: Any) -> Any:
    if not isinstance(patch, Mapping):
        return copy.deepcopy(patch)
    base = target if isinstance(target, Mapping) else {}
    out = copy.deepcopy(dict(base))
    for key, value in patch.items():
        if value is None:
            out.pop(key, None)
        else:
            out[key] = merge_patch(out.get(key), value)
    return out


def _base_params(scope: Mapping[str, Any], scope_digest: str, why: str) -> dict[str, Any]:
    return {
        "decision_kind": scope["decision_kind"],
        "policy": scope["policy"]["id"],
        "policy_version": scope["policy"]["version"],
        "scope_digest": scope_digest,
        "why": why,
    }


def _refused(
    scope: Mapping[str, Any],
    scope_digest: str,
    code: str,
    why: str,
    **extra: Any,
) -> Verdict:
    params = _base_params(scope, scope_digest, why)
    params.update(extra)
    return Verdict("refused", code, params)


def validate_proposal(
    proposal: Any,
    scope: Mapping[str, Any],
    scope_digest: str,
) -> Verdict:
    if isinstance(proposal, (bytes, bytearray)):
        try:
            proposal = json.loads(bytes(proposal).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    if not isinstance(proposal, Mapping):
        return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    try:
        size = len(jcs_bytes(proposal))
    except Exception:
        return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    if size > 4096:
        return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    if not set(proposal) <= ALLOWED_ENVELOPE:
        return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    for required in ("proposal_version", "decision_kind", "policy_version", "scoped_input_digest"):
        if not isinstance(proposal.get(required), str):
            return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    if proposal["proposal_version"] != "1":
        return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    has_order = "order" in proposal
    has_abstain = "abstain" in proposal
    if has_order == has_abstain:
        return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    if has_abstain:
        if "rationale" in proposal or proposal["abstain"] not in ABSTAIN_CODES:
            return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
    else:
        order = proposal["order"]
        if (
            not isinstance(order, list)
            or not order
            or not all(isinstance(one, str) and one for one in order)
        ):
            return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
        if "rationale" in proposal:
            rationale = proposal["rationale"]
            if not isinstance(rationale, list) or len(rationale) > len(order):
                return _refused(scope, scope_digest, "editor.advice_refused_malformed", "malformed")
            seen: set[str] = set()
            for entry in rationale:
                if not isinstance(entry, Mapping) or set(entry) != {
                    "option_id",
                    "code",
                    "feature_refs",
                }:
                    return _refused(
                        scope, scope_digest, "editor.advice_refused_malformed", "malformed"
                    )
                option_id = entry["option_id"]
                if not isinstance(option_id, str) or option_id not in order or option_id in seen:
                    return _refused(
                        scope, scope_digest, "editor.advice_refused_malformed", "malformed"
                    )
                seen.add(option_id)
                if not isinstance(entry["code"], str):
                    return _refused(
                        scope, scope_digest, "editor.advice_refused_malformed", "malformed"
                    )
                refs = entry["feature_refs"]
                if (
                    not isinstance(refs, list)
                    or not 1 <= len(refs) <= 2
                    or not all(isinstance(ref, str) for ref in refs)
                ):
                    return _refused(
                        scope, scope_digest, "editor.advice_refused_malformed", "malformed"
                    )
    if proposal["decision_kind"] != scope["decision_kind"]:
        return _refused(
            scope, scope_digest, "editor.advice_refused_unknown_decision", "unknown_decision"
        )
    if (
        proposal["policy_version"] != scope["policy"]["version"]
        or proposal["scoped_input_digest"] != scope_digest
    ):
        return _refused(scope, scope_digest, "editor.advice_refused_stale_scope", "stale_scope")
    proposal_digest = digest(proposal)
    if has_abstain:
        return Verdict(
            "abstained",
            "editor.advice_abstained",
            {},
            proposal_digest=proposal_digest,
            abstain=proposal["abstain"],
        )
    order = proposal["order"]
    limit = scope["policy"]["order_limit"]
    if len(order) > limit:
        return _refused(
            scope,
            scope_digest,
            "editor.advice_refused_excess_options",
            "excess_options",
            count=len(order),
            limit=limit,
        )
    if len(set(order)) != len(order):
        return _refused(
            scope,
            scope_digest,
            "editor.advice_refused_duplicate_option",
            "duplicate_option",
            count=len(order),
        )
    menu = {option["option_id"]: option["features"] for option in scope["menu"]}
    if any(option_id not in menu for option_id in order):
        return _refused(
            scope,
            scope_digest,
            "editor.advice_refused_illegal_option",
            "illegal_option",
            menu_size=len(menu),
        )
    for entry in proposal.get("rationale", []):
        if entry["code"] not in ALLOWED_REASON_REFS:
            return _refused(
                scope,
                scope_digest,
                "editor.advice_refused_unknown_code",
                "unknown_code",
                field="code",
            )
    for entry in proposal.get("rationale", []):
        allowed = ALLOWED_REASON_REFS[entry["code"]]
        option_keys = set(menu[entry["option_id"]])
        for ref in entry["feature_refs"]:
            if ref not in allowed or ref not in option_keys:
                return _refused(
                    scope,
                    scope_digest,
                    "editor.advice_refused_fabricated_feature",
                    "fabricated_feature",
                    field="feature_refs",
                )
    return Verdict(
        "accepted",
        "editor.advice_accepted",
        {},
        accepted_order=tuple(order),
        proposal_digest=proposal_digest,
    )


def seal_record(
    scope: Mapping[str, Any],
    scope_digest: str,
    verdict: Verdict,
) -> dict[str, Any]:
    if verdict.status == "accepted":
        assert verdict.accepted_order is not None
        first = verdict.accepted_order[0]
        params = {
            "decision_kind": scope["decision_kind"],
            "knob": "lead_order",
            "option": first,
            "policy": scope["policy"]["id"],
            "policy_version": scope["policy"]["version"],
            "scope_digest": scope_digest,
            "proposal_digest": verdict.proposal_digest,
        }
        record = _record(
            scope,
            scope_digest,
            "accepted",
            verdict.proposal_digest,
            "fixture-recorded-order",
            "1",
            1,
            "editor.advice_accepted",
            params,
        )
        record["accepted_order"] = list(verdict.accepted_order)
        return record
    if verdict.status == "abstained":
        params = {
            "decision_kind": scope["decision_kind"],
            "policy": scope["policy"]["id"],
            "policy_version": scope["policy"]["version"],
            "scope_digest": scope_digest,
            "abstain": verdict.abstain,
        }
        return _record(
            scope,
            scope_digest,
            "abstained",
            verdict.proposal_digest,
            "fixture-recorded-order",
            "1",
            1,
            "editor.advice_abstained",
            params,
        )
    return _record(
        scope,
        scope_digest,
        "refused",
        None,
        "none",
        "0",
        0,
        verdict.code,
        verdict.params,
    )


def _record(
    scope: Mapping[str, Any],
    scope_digest: str,
    status: str,
    proposal_digest: str | None,
    strategy_id: str,
    strategy_version: str,
    budget: int,
    code: str,
    params: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "record_version": "advice-record/1",
        "status": status,
        "decision_kind": scope["decision_kind"],
        "policy_version": scope["policy"]["version"],
        "scoped_input_digest": scope_digest,
        "proposal_digest": proposal_digest,
        "provenance": {
            "strategy_id": strategy_id,
            "strategy_version": strategy_version,
            "contract_version": "proposal/1",
            "budget": budget,
            "captured_by": "host-sidecar-fixture",
        },
        "reason": {"kind": "editor", "code": code, "params": dict(params)},
    }


def absent_record(
    scope: Mapping[str, Any],
    scope_digest: str,
    why: str,
) -> dict[str, Any]:
    params = _base_params(scope, scope_digest, why)
    return _record(
        scope,
        scope_digest,
        "absent",
        None,
        "none",
        "0",
        0,
        "editor.advice_absent",
        params,
    )


def outcome_entry(
    scope: Mapping[str, Any],
    scope_digest: str,
    record: Mapping[str, Any],
    proposal_digest: str | None,
    event: str,
    outcome: str,
    reason_code: str,
    params: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "outcome_version": "advice-outcome/1",
        "paper_scope": scope["captured_inputs"]["paper_scope"],
        "decision_kind": scope["decision_kind"],
        "policy_version": scope["policy"]["version"],
        "scoped_input_digest": scope_digest,
        "record_digest": digest(record),
        "proposal_digest": proposal_digest,
        "event": event,
        "outcome": outcome,
        "reason": {"kind": "editor", "code": reason_code, "params": dict(params)},
    }


def late_outcome(
    scope: Mapping[str, Any],
    scope_digest: str,
    sealed_record: Mapping[str, Any],
    late_proposal_digest: str,
) -> dict[str, Any]:
    params = _base_params(scope, scope_digest, "after_seal")
    return outcome_entry(
        scope,
        scope_digest,
        sealed_record,
        late_proposal_digest,
        "late_proposal",
        "late_refused_ignored",
        "editor.advice_refused_late",
        params,
    )


def deliver(
    proposal: Any,
    scope: Mapping[str, Any],
    scope_digest: str,
    *,
    sealed_record: Mapping[str, Any] | None = None,
) -> Delivery:
    """Classify one proposal; a sealed slot stays byte-identical.

    Rules 1-3 still refuse a malformed, unknown or stale proposal after a seal, but no
    late_proposal outcome entry is written for it because rule 4 is reached only after
    rules 1-3 pass. A valid late proposal appends only late_refused_ignored evidence.
    """
    verdict = validate_proposal(proposal, scope, scope_digest)
    if sealed_record is not None:
        before = copy.deepcopy(dict(sealed_record))
        if verdict.status == "refused":
            return Delivery(
                verdict,
                dict(sealed_record),
                before,
                dict(sealed_record),
                None,
            )
        assert verdict.proposal_digest is not None
        late = late_outcome(scope, scope_digest, sealed_record, verdict.proposal_digest)
        return Delivery(
            verdict,
            dict(sealed_record),
            before,
            dict(sealed_record),
            late,
        )
    return Delivery(verdict, seal_record(scope, scope_digest, verdict), None, None, None)
