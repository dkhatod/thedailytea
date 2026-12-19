"""Which day file the build reads: a capture, or a measured overlay of its own shape.

The pinned captures under `harness-local/corpus/real/` are not rewritten (the standing trap):
a run that measures a day writes an overlay beside it, named for the shape it was measured under
(`dev.measured`), and the build prefers it, so the page composes from facts that state what its
pictures are.

A file this build cannot read is a **miss, not a crash** (manager ruling, 1 Dec 2026): an
overlay from another shape leaves the day unmeasured. `measured_state` makes that miss loud, so
the station's census and the nightly's sentence can say a day is stale instead of a page quietly
printing unmeasured pictures (NR1c).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.curated.probes import measured as measured_overlay

ROOT = Path(__file__).resolve().parents[4]

#: Measured copies of the captured days: a capture predates ingest's picture desk, so this
#: directory holds the same days after a run measured their pictures. `TDT_MEASURED_CORPUS`
#: points somewhere else. Untracked, and possibly absent.
MEASURED = Path(
    os.environ.get("TDT_MEASURED_CORPUS") or ROOT / "harness-local" / "corpus" / "measured"
)


def measured_day(path: Path, measured: Path | None = None) -> Path:
    """The measured copy of a captured day when this build can read one, else the capture.

    A file this build cannot read is a **miss, not a crash**: an overlay from another shape
    leaves the day unmeasured. `_day_document` is the test — a day states a name and a list of
    items, and anything else is not one.
    """
    found = measured_overlay.overlay(measured if measured is not None else MEASURED, path.name)
    if found is None:
        return path
    return found if _day_document(found) else path


def measured_state(path: Path, measured: Path | None = None) -> dict[str, Any] | None:
    """The drift this build would hide for one captured day: a stale overlay, as a reason.

    `measured_day` answers which file the build reads; this answers whether that answer is a
    miss. A day measured under another shape states `measured.stale` so the census and the
    nightly's sentence can say so, instead of a page that prints an unmeasured picture.
    """
    return measured_overlay.stale(measured if measured is not None else MEASURED, path.name)


def _day_document(path: Path) -> bool:
    """Whether a stored overlay is a day this build can pour; a shape it cannot read is no."""
    try:
        document = json.loads(path.read_text())
    except (OSError, ValueError):
        return False
    return (
        isinstance(document, dict)
        and isinstance(document.get("name"), str)
        and isinstance(document.get("items"), list)
    )


__all__ = ["MEASURED", "measured_day", "measured_state"]
