"""S2-E E1 pure contracts: canonical digest, key validation and typed Job.error."""

from __future__ import annotations

import hashlib
import json
import math
import uuid

import pytest


class Refusal(Exception):
    code = "curated-failed"

    def __init__(self, reason: object) -> None:
        self.reason = reason
        super().__init__("SECRET_MESSAGE_SHOULD_NOT_STORE")


class Weird(Exception):
    code = "not_a_safe code!"


class Unknown(Exception):
    code = "some_unknown_worker_code"


def test_canonical_digest_is_a_golden_sha256_over_the_scope() -> None:
    from app.core.job_digest import canonical_request, request_digest

    resource = uuid.UUID("11111111-1111-4111-8111-111111111111")
    canonical = canonical_request(
        method="POST",
        path=f"/v1/profiles/{resource}/editions",
        resource_id=resource,
        verb="compose",
        body={"b": 2, "a": "caf\u00e9"},
    )
    dumped = (
        '{"body":{"a":"caf\u00e9","b":2},"method":"POST",'
        f'"path":"/v1/profiles/{resource}/editions","resource_id":"{resource}","verb":"compose"}}'
    )
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert encoded == dumped
    expected = hashlib.sha256(dumped.encode("utf-8")).hexdigest()
    assert (
        request_digest(
            method="POST",
            path=f"/v1/profiles/{resource}/editions",
            resource_id=resource,
            verb="compose",
            body={"a": "caf\u00e9", "b": 2},
        )
        == expected
    )


def test_digest_changes_with_any_scope_field() -> None:
    from app.core.job_digest import request_digest

    resource = uuid.uuid4()
    path = f"/v1/profiles/{resource}/editions"
    digest = request_digest(method="POST", path=path, resource_id=resource, verb="compose")
    assert len(digest) == 64 and digest == digest.lower()
    others = (
        request_digest(method="PUT", path=path, resource_id=resource, verb="compose"),
        request_digest(method="POST", path="/v1/other", resource_id=resource, verb="compose"),
        request_digest(method="POST", path=path, resource_id=uuid.uuid4(), verb="compose"),
        request_digest(method="POST", path=path, resource_id=resource, verb="ingest"),
        request_digest(
            method="POST", path=path, resource_id=resource, verb="compose", body={"x": 1}
        ),
    )
    assert all(other != digest for other in others)


def test_compose_digest_is_the_canonical_compose_command() -> None:
    from app.core.job_digest import compose_digest, request_digest

    resource = uuid.uuid4()
    assert compose_digest(resource) == request_digest(
        method="POST",
        path=f"/v1/profiles/{resource}/editions",
        resource_id=resource,
        verb="compose",
        body={},
    )


@pytest.mark.parametrize(
    ("key", "valid"),
    [
        ("a", True),
        ("x" * 128, True),
        ("Key-123_abc.def:ghi", True),
        ("", False),
        ("x" * 129, False),
        ("has space", False),
        ("tab\there", False),
        ("caf\u00e9", False),
        ("line\nbreak", False),
    ],
)
def test_idempotency_key_validation(key: str, valid: bool) -> None:
    from app.core.job_digest import valid_idempotency_key

    assert valid_idempotency_key(key) is valid


def test_job_error_codes_map_to_kernel_categories_and_retryable() -> None:
    from app.core.errors import JOB_ERROR_CATEGORIES
    from app.core.job_error_contract import RETRYABLE_CATEGORIES, job_error
    from app.services.job_failures import error_payload, failure_error

    expected = {
        "compose_failed": ("internal", False),
        "bad_payload": ("validation", False),
        "edition_page_limit": ("validation", False),
        "curated-failed": ("validation", False),
        "stale_publish": ("conflict", False),
        "stale_running": ("dependency", True),
        "attempts_exhausted": ("dependency", True),
        "cancelled": ("cancelled", False),
    }
    assert frozenset({"rate_limit", "dependency", "unavailable"}) == RETRYABLE_CATEGORIES
    from app.platform.errors.spec import RETRYABLE, Category

    assert set(JOB_ERROR_CATEGORIES) == {category.value for category in Category}
    assert {category.value for category, flag in RETRYABLE.items() if flag} == RETRYABLE_CATEGORIES
    for code, (category, retryable) in expected.items():
        assert category in JOB_ERROR_CATEGORIES
        payload = job_error(code)
        assert payload == {"code": code, "category": category, "retryable": retryable}
        assert payload["retryable"] is (payload["category"] in RETRYABLE_CATEGORIES)
        assert error_payload(code) == payload
    assert failure_error(Refusal({"kind": "composer", "code": "curated-failed", "params": {}})) == {
        "code": "curated-failed",
        "category": "validation",
        "retryable": False,
        "reason": {"kind": "composer", "code": "curated-failed", "params": {}},
    }


def test_unknown_or_unsafe_codes_fall_back_to_the_safe_compose_error() -> None:
    from app.services.job_failures import error_payload, failure_error

    fallback = {"code": "compose_failed", "category": "internal", "retryable": False}
    assert failure_error(Weird()) == fallback
    assert failure_error(Unknown()) == fallback
    assert error_payload("not_a_safe code!") == fallback
    assert error_payload("something_unknown") == fallback


def test_reason_sanitizer_keeps_only_structured_safe_reasons() -> None:
    from app.services.job_failures import failure_error

    valid = {"kind": "composer", "code": "curated-failed", "params": {"stage": "compose"}}
    error = failure_error(Refusal(valid))
    assert error["reason"] == valid
    assert "SECRET_MESSAGE" not in json.dumps(error)

    for bad in (
        "a sentence with secret content",
        {"kind": "composer", "code": "curated-failed", "params": "prose"},
        {"kind": "", "code": "x", "params": {}},
        {"kind": "k", "code": "c", "params": {"x": float("nan")}},
        {"kind": "k", "code": "c", "params": {"x": "y" * 10_000}},
        {"kind": "k", "code": "c", "params": {}, "extra": "SECRET"},
        123,
        None,
    ):
        payload = failure_error(Refusal(bad))
        assert "reason" not in payload
        assert payload["code"] == "curated-failed"
        assert "SECRET" not in json.dumps(payload)


def test_reason_params_allow_nested_lists_and_mappings_but_not_nan() -> None:
    from app.services.job_failures import error_payload

    reason = {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "n": [1, 2]},
    }
    payload = error_payload({"code": "curated-failed", "reason": reason})
    assert payload is not None
    assert payload["reason"] == reason
    bad = error_payload(
        {"code": "curated-failed", "reason": {"kind": "k", "code": "c", "params": {"x": math.nan}}}
    )
    assert bad is not None
    assert "reason" not in bad
