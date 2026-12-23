"""Allowlisted reason codes shared by the core summary and the Vitest adapter."""

from __future__ import annotations

# The Vitest builder owns these names; the core summary only needs the
# allowlist. Keeping the set here lets a pytest observer run import no adapter.
VITEST_REASON_CODES = {
    "QUEUED_AT_END",
    "MODULE_NOT_STARTED",
    "HOOK_ERROR",
    "FILTER_DESELECTED",
    "INTERRUPTED",
    "RETRY_UNOBSERVABLE",
    "UNHANDLED_ERROR",
    "ORPHAN",
    "FLAKY",
    "SKIPPED",
    "TODO",
    "PENDING_OBSERVED",
    "SETUP_ERROR",
}
