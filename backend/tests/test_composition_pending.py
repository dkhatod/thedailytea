"""Composer and retention rules that need their services to exist first.

**These are documented stubs, not skipped-by-accident tests.**

**Ownership: these three rules belong to sub-project 3 (Composition), not to
foundation.** `docs/ARCHITECTURE.md` §7 assigns "composer, rankers, reasons,
editions, retention" to sub-project 3; TASK-0006 (which added this file) is a
foundation task. The rules arrived here because the external review
(TASK-0005) named them together, not because they share a task boundary. When
`app/services/` is built, these tests move to that sub-project's task and this
file is deleted — they are not foundation debt.

The rules need components that are still empty packages:

- **(D) retention floor.** Never prune an item's latest version; keep the prune
  floor above the longest allowed window plus a margin, and retry a compose
  once on `23503` (foreign key violation) when retention races it.
  Needs: the retention job (`app/services/retention.py`, not written).
- **(E) edition-number allocation.** `SELECT ... FROM profiles WHERE id = $1
  FOR UPDATE` at compose start, which also serialises composes per paper.
  Needs: the compose service (`app/services/compose.py`, not written).
- **(L) one owner for `next_compose_at`.** The composer and the API (on a
  schedule or timezone change) both write it; one function must own the
  computation, and the worker must skip and record an invalid timezone rather
  than crash. Needs: the compose service and the API layer.

Each test below fails **loudly and specifically** the moment its prerequisite
lands, rather than passing vacuously. That is the same pattern
`test_retention.py` used while `item_versions` did not exist yet: state the
premise, and assert against it.

Do not delete this module without writing those tests for real. When a service
lands, move its test into that service's test file and delete the stub here.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.retention import RETENTION_REGISTRY

BACKEND = Path(__file__).resolve().parents[1]
APP = BACKEND / "app"


def _prerequisite(relative: str) -> Path:
    return APP / relative


# --- (D) retention floor ----------------------------------------------------


def test_retention_service_is_still_unwritten() -> None:
    """Premise for the (D) tests below.

    When `app/services/retention.py` appears, this fails on purpose: it is the
    signal that the retention-floor tests must be written for real, against the
    service, and this stub removed. Ownership transfers to sub-project 3
    (Composition) at that point.
    """
    service = _prerequisite("services/retention.py")
    assert not service.exists(), (
        f"{service} now exists. Write the retention-floor tests for real "
        "(finding D: never prune an item's latest version; floor above the "
        "longest window plus margin; one retry on 23503) and delete this stub."
    )


@pytest.mark.skip(reason="needs app/services/retention.py (finding D) — see the stub above")
def test_retention_never_prunes_the_latest_version_of_an_item() -> None:
    """The composer may be about to reference it; pruning it is an FK race.

    Unskipped when the retention service lands. The shape:

        - seed an item with two versions
        - run retention with a cutoff that would prune both by age
        - assert the newest version survives
    """


@pytest.mark.skip(reason="needs app/services/retention.py (finding D) — see the stub above")
def test_retention_floor_sits_above_the_longest_allowed_window() -> None:
    """A version inside any permitted window must not be prunable."""


@pytest.mark.skip(reason="needs app/services/compose.py (finding D) — compose retry on 23503")
def test_compose_retries_once_when_retention_races_it() -> None:
    """A 23503 during compose retries once, then succeeds or fails cleanly."""


# --- (E) edition-number allocation under FOR UPDATE -------------------------


def test_compose_service_is_still_unwritten() -> None:
    """Premise for the (E) and (L) tests below.

    Same signal as above: when the compose service lands, write these for real.
    """
    service = _prerequisite("services/compose.py")
    assert not service.exists(), (
        f"{service} now exists. Write the edition-number and next_compose_at "
        "tests for real (findings E and L) and delete this stub."
    )


@pytest.mark.skip(reason="needs app/services/compose.py (finding E) — see the stub above")
def test_concurrent_composes_of_one_profile_do_not_reuse_an_edition_number() -> None:
    """`FOR UPDATE` on the profile row serialises composes per paper.

    Two sessions compose the same profile concurrently; both must get distinct
    numbers, and the unique `(profile_id, number)` must never be violated.
    """


# --- (L) one owner for next_compose_at -------------------------------------


@pytest.mark.skip(reason="needs app/services/compose.py (finding L) — see the stub above")
def test_next_compose_at_has_a_single_writer() -> None:
    """The composer and the API must call one function, not each compute it."""


@pytest.mark.skip(reason="needs the schedule/worker layer (finding L)")
def test_invalid_timezone_is_skipped_and_recorded_not_raised() -> None:
    """An invalid stored timezone must not crash the scheduler.

    The worker skips that profile for the slot and records why, so one bad
    paper cannot stop every other paper's editions (principle 4: fail small).
    """


# --- The registry the (D) tests will exercise -------------------------------


def test_retention_registry_names_the_item_version_referencing_tables() -> None:
    """Sanity: the registry (D) will iterate exists and is populated.

    Not a stub: this is real and passes today. `d2`/the baseline migration gave
    both referencing tables composite FKs, and `test_retention.py` asserts the
    live schema agrees.
    """
    assert {"edition_items", "edition_cuts"} <= set(RETENTION_REGISTRY)
