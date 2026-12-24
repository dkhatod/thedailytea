"""Shape and privacy checks for the adviser sidecar records and outcome entries."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

RECORD_STATUSES = ("accepted", "abstained", "absent", "refused")
OUTCOME_EVENTS = ("compile", "late_proposal")
OUTCOMES = ("baseline", "compiled_as_advised", "fallback_baseline", "late_refused_ignored")
BASE_REFUSED_KEYS = frozenset({"decision_kind", "policy", "policy_version", "scope_digest", "why"})
PARAM_KEYS: dict[str, frozenset[str]] = {
    "editor.advice_accepted": frozenset(
        {
            "decision_kind",
            "knob",
            "option",
            "policy",
            "policy_version",
            "scope_digest",
            "proposal_digest",
        }
    ),
    "editor.advice_abstained": frozenset(
        {"decision_kind", "policy", "policy_version", "scope_digest", "abstain"}
    ),
    "editor.advice_absent": frozenset(
        {"decision_kind", "policy", "policy_version", "scope_digest", "why"}
    ),
    "editor.advice_refused_malformed": BASE_REFUSED_KEYS,
    "editor.advice_refused_unknown_decision": BASE_REFUSED_KEYS,
    "editor.advice_refused_stale_scope": BASE_REFUSED_KEYS,
    "editor.advice_refused_excess_options": BASE_REFUSED_KEYS | {"count", "limit"},
    "editor.advice_refused_duplicate_option": BASE_REFUSED_KEYS | {"count"},
    "editor.advice_refused_illegal_option": BASE_REFUSED_KEYS | {"menu_size"},
    "editor.advice_refused_unknown_code": BASE_REFUSED_KEYS | {"field"},
    "editor.advice_refused_fabricated_feature": BASE_REFUSED_KEYS | {"field"},
    "editor.advice_refused_late": BASE_REFUSED_KEYS,
    "editor.advice_fallback_baseline": frozenset(
        {"decision_kind", "option", "baseline_option", "cause"}
    ),
}
RECORD_KEYS = frozenset(
    {
        "record_version",
        "status",
        "decision_kind",
        "policy_version",
        "scoped_input_digest",
        "proposal_digest",
        "provenance",
        "reason",
    }
)
OUTCOME_KEYS = frozenset(
    {
        "outcome_version",
        "paper_scope",
        "decision_kind",
        "policy_version",
        "scoped_input_digest",
        "record_digest",
        "proposal_digest",
        "event",
        "outcome",
        "reason",
    }
)
SCALAR_TYPES = (str, int, float, bool)


@dataclass
class OutcomeLog:
    entries: list[dict[str, Any]] = field(default_factory=list)
    keys: set[tuple[Any, ...]] = field(default_factory=set)

    def append(self, entry: Mapping[str, Any]) -> dict[str, Any]:
        key = (
            entry["paper_scope"],
            entry["decision_kind"],
            entry["policy_version"],
            entry["scoped_input_digest"],
            entry["event"],
            entry["record_digest"],
            entry["proposal_digest"],
        )
        if key not in self.keys:
            self.keys.add(key)
            self.entries.append(copy.deepcopy(dict(entry)))
        return self.entries[-1]


def reason_errors(reason: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(reason, Mapping):
        return ["reason is not an object"]
    if set(reason) != {"kind", "code", "params"}:
        errors.append(f"reason keys {set(reason)}")
    if reason.get("kind") != "editor":
        errors.append("reason kind")
    code = reason.get("code")
    if code not in PARAM_KEYS:
        errors.append(f"reason code {code!r} not in closed sidecar vocabulary")
        return errors
    params = reason.get("params")
    if not isinstance(params, Mapping):
        errors.append("reason params not an object")
        return errors
    expected = PARAM_KEYS[code]
    if set(params) != expected:
        errors.append(f"reason params for {code}: {set(params) ^ expected}")
    for key, value in params.items():
        if not isinstance(value, SCALAR_TYPES):
            errors.append(f"reason param {key} is not a scalar")
    return errors


def record_errors(record: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(record, Mapping):
        return ["record is not an object"]
    keys = set(record)
    allowed = RECORD_KEYS | {"accepted_order"}
    if not keys <= allowed or not keys >= RECORD_KEYS:
        errors.append(f"record keys {keys}")
    if record.get("record_version") != "advice-record/1":
        errors.append("record_version")
    status = record.get("status")
    if status not in RECORD_STATUSES:
        errors.append("record status")
    if ("accepted_order" in record) != (status == "accepted"):
        errors.append("accepted_order presence")
    if status == "accepted":
        order = record.get("accepted_order")
        if (
            not isinstance(order, list)
            or not order
            or not all(isinstance(one, str) and one for one in order)
            or len(set(order)) != len(order)
        ):
            errors.append("accepted_order shape")
    if status in ("absent", "refused") and record.get("proposal_digest") is not None:
        errors.append("absent/refused proposal_digest")
    if status in ("accepted", "abstained") and not (
        isinstance(record.get("proposal_digest"), str)
        and str(record["proposal_digest"]).startswith("sha256:")
    ):
        errors.append("accepted/abstained proposal_digest")
    if not isinstance(record.get("decision_kind"), str):
        errors.append("record decision_kind")
    if not isinstance(record.get("policy_version"), str):
        errors.append("record policy_version")
    if not (
        isinstance(record.get("scoped_input_digest"), str)
        and str(record["scoped_input_digest"]).startswith("sha256:")
    ):
        errors.append("record scoped_input_digest")
    provenance = record.get("provenance")
    expected_provenance = {
        "strategy_id",
        "strategy_version",
        "contract_version",
        "budget",
        "captured_by",
    }
    if not isinstance(provenance, Mapping) or set(provenance) != expected_provenance:
        errors.append("provenance keys")
    else:
        if provenance.get("contract_version") != "proposal/1":
            errors.append("provenance contract_version")
        if not isinstance(provenance.get("budget"), int) or isinstance(
            provenance.get("budget"), bool
        ):
            errors.append("provenance budget")
        for field_name in ("strategy_id", "strategy_version", "captured_by"):
            if not isinstance(provenance.get(field_name), str):
                errors.append(f"provenance {field_name}")
    errors.extend(f"record {error}" for error in reason_errors(record.get("reason")))
    return errors


def outcome_errors(entry: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(entry, Mapping):
        return ["outcome is not an object"]
    if set(entry) != OUTCOME_KEYS:
        errors.append(f"outcome keys {set(entry) ^ OUTCOME_KEYS}")
    if entry.get("outcome_version") != "advice-outcome/1":
        errors.append("outcome_version")
    for field_name in ("paper_scope", "decision_kind", "policy_version"):
        if not isinstance(entry.get(field_name), str):
            errors.append(f"outcome {field_name}")
    if not (
        isinstance(entry.get("scoped_input_digest"), str)
        and str(entry["scoped_input_digest"]).startswith("sha256:")
    ):
        errors.append("outcome scoped_input_digest")
    if not (
        isinstance(entry.get("record_digest"), str)
        and str(entry["record_digest"]).startswith("sha256:")
    ):
        errors.append("outcome record_digest")
    proposal_digest = entry.get("proposal_digest")
    if proposal_digest is not None and not (
        isinstance(proposal_digest, str) and proposal_digest.startswith("sha256:")
    ):
        errors.append("outcome proposal_digest")
    event = entry.get("event")
    outcome = entry.get("outcome")
    if event not in OUTCOME_EVENTS:
        errors.append("outcome event")
    if outcome not in OUTCOMES:
        errors.append("outcome enum")
    if event == "late_proposal" and outcome != "late_refused_ignored":
        errors.append("late event must be late_refused_ignored")
    if event == "compile" and outcome == "late_refused_ignored":
        errors.append("compile cannot be late outcome")
    if outcome == "late_refused_ignored" and proposal_digest is None:
        errors.append("late outcome needs late proposal digest")
    if outcome in ("compiled_as_advised", "fallback_baseline") and proposal_digest is None:
        errors.append("accepted outcome needs proposal digest")
    errors.extend(f"outcome {error}" for error in reason_errors(entry.get("reason")))
    return errors
