"""The one private page this row reads: `STUDIES.md` → `sources/studies.json`.

A separate module because it is a different job from `facts.py`: that file *reads* a captured
artefact and never writes one, and this one writes the artefact and never renders. It exists at
all for the reason `harness/report/sources/` exists — the study table is captured, not read live,
so a page read from it is reproducible from a clone and `make scorecard ARGS=--check` has something
to compare. (The page itself is tracked now, at `docs/harness/STUDIES.md`; the capture stays because
it records the `sha` the table was taken at, not because the path is private.)

The captured document carries `sha` and `at`, and `facts.trust()` refuses one without them: a
bare number in a file is a transcription, not evidence.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from harness.scorecard.facts import (  # noqa: E402  # pyrefly: ignore[missing-import]
    STANDARD,
    STUDIES,
    WORKFLOW,
    Ran,
    Runner,
)

_STUDY_STATUS = re.compile(r"\[\[(Observed|Partial|Unstarted)\]\]")
_STUDY_ROW = re.compile(r"^\*\*S\d+")


def capture(root: Path = ROOT, run: Runner | None = None, out: Any = sys.stdout) -> int:
    """Re-take `sources/studies.json` from `STUDIES.md`, the page that owns the study table.

    Captured rather than read live for the reason `harness/report/sources/` exists: the capture
    records the `sha` the table was taken at, so a reader can tell whether the tree still owns it.
    The page is tracked at `docs/harness/STUDIES.md` (`facts.STANDARD`), not under `harness-local/`.
    """
    page = root / STANDARD / "STUDIES.md"
    try:
        text = page.read_text(encoding="utf-8", errors="replace")
    except OSError:
        print(f"capture: no {page} on this tree — nothing re-taken", file=out)
        return 2
    sha = (run or _default_run(root))(["git", "rev-parse", "HEAD"])
    studies = parse_studies(text, root)
    document = {
        "via": str(STANDARD / "STUDIES.md"),
        "sha": (sha.stdout if isinstance(sha.stdout, str) else "").strip(),
        "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "studies": studies,
    }
    target = root / STUDIES
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    print(f"capture: {len(studies)} study row(s) → {STUDIES}", file=out)
    return 0


def parse_studies(text: str, root: Path = ROOT) -> list[dict[str, str]]:
    """The seven-study table as data: id, status, the number, the kill criterion, the path.

    The `today` cell is prose and often long, so the row keeps the clause up to its first `;` or
    `.` — the part that opens with a number — and names the page the rest of it lives on.
    """
    studies: list[dict[str, str]] = []
    for line in text.splitlines():
        if not _STUDY_ROW.match(line):
            continue
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 5:
            continue
        ident = cells[0].replace("**", "").strip()
        today = cells[3].replace("**", "")
        marker = _STUDY_STATUS.search(today)
        number = re.split(r"(?<=[.;])\s+", _STUDY_STATUS.sub("", today).strip(" ,;"))[0].strip()
        studies.append(
            {
                "id": ident,
                "status": marker.group(1) if marker else "",
                "today": number,
                "kill": cells[4].replace("**", "").strip(),
                "path": _study_path(ident, root),
            }
        )
    return studies


def _study_path(ident: str, root: Path) -> str:
    """Where the study's own record lives: its result file when one exists, else the table's row."""
    directory = root / WORKFLOW / "evidence/studies"
    prefix = ident.split()[0].lower() if ident else ""
    found = (
        sorted(path for path in directory.glob(f"{prefix}*") if (path / "RESULT.md").is_file())
        if prefix and directory.is_dir()
        else []
    )
    if found:
        return str(found[-1].relative_to(root) / "RESULT.md")
    return f"{STANDARD}/STUDIES.md §{ident}"


def _default_run(root: Path) -> Runner:
    def run(argv: Sequence[str]) -> Ran:
        return proc.run(list(argv), cwd=root, timeout=60)

    return run
