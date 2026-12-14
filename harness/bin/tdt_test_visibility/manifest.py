"""What a run is bound to: the manifest that `show` compares for staleness.

This is not bookkeeping, and moving it out of `run_core.py` is not a line count. The reader
is `summary.build_summary`, which refuses a run whose `raw_digest` or `binding_id` disagrees
with this file — a wrong field here does not lose a detail, it turns *every* run `unknown`.
Writer and reader are deliberately in different modules with different owners: the manifest
is what the run claims to be, and the summary is the reader that is allowed to disagree with
it loudly (`raw_digest_mismatch`, `binding_mismatch`).

The split was measured, not assumed: three existing runs were read through `observe show
--json` before and after, and all three answered byte-identically (binding, staleness,
verdict, killer) — see `harness-local/agent-workflow/evidence/progress/EVIDENCE.md`.

Runner-specific fields (`playwright`, `vitest`) are filled by the adapter that owns them,
after this returns: this module stays runner-neutral.
"""

from __future__ import annotations

from typing import Any

from .binding import CommandInfo, runner_versions
from .options import RunOptions


def build(
    *,
    run_id: str,
    stage: str,
    attempt: int,
    identifier: str,
    binding: dict[str, Any],
    input_hashes: dict[str, str],
    input_pairs: list[str],
    command: list[str],
    info: CommandInfo,
    options: RunOptions,
    versions: dict[str, Any],
    memguard_receipt: str | None,
) -> dict[str, Any]:
    """The manifest of a run that has not started executing yet."""
    return {
        "schema": 1,
        "renderer": {"version": "2"},
        "run": run_id,
        "stage": stage,
        "attempt": attempt,
        "binding_id": identifier,
        "git_sha": binding["git_sha"],
        "candidate_hash": binding["candidate_hash"],
        "input_hashes": input_hashes,
        "input_paths": {pair.partition("=")[0]: pair.partition("=")[2] for pair in input_pairs},
        "command": command,
        "command_digest": binding["command_digest"],
        "selection_inputs": info.selection_inputs,
        "workers": info.worker_class,
        "worker_class": info.worker_class,
        "retries": info.retry_class,
        "retry_class": info.retry_class,
        "runner_versions": {**runner_versions(), **versions},
        "db_class": info.db_class,
        "cache_class": info.cache_class,
        "is_pytest": info.is_pytest,
        "reporter_options": info.reporter_options,
        "runner": info.runner,
        "playwright_mode": options.playwright_mode,
        "playwright_ports": list(options.playwright_ports),
        "playwright": {},
        "vitest_mode": options.vitest_mode,
        "vitest": {},
        "process_checks": [],
        # Where the guard that kills this run will say so (read back by `show`/`resume`).
        "memguard_receipt": memguard_receipt,
        "native_files": (
            [{"path": "native/pytest.xml", "role": "pytest-junit"}] if info.is_pytest else []
        ),
    }
