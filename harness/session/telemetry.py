"""Read the standard telemetry file -- or say that nobody installed a source.

`make session-report` never invents a producer. It looks for the one path the contract names
(`TDTOBS_TELEMETRY`, else `$XDG_STATE_HOME/tdt/telemetry.jsonl`,
else `~/.local/state/tdt/telemetry.jsonl`)
and, finding nothing, prints `NOT MEASURED` with the reason and the plugin checklist reference.
That is the whole extensibility claim: **a harness with no adapter contributes nothing and says
so**, and no column becomes a zero that reads like a measurement.

A malformed row is not skipped silently: `load()` returns the rows plus `problems()` per line, and
the report prints the first few. A file whose rows cannot be trusted is worse than an absent one,
because an absent one is honest.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import schema  # pyrefly: ignore[missing-import]

#: Where a telemetry plugin should drop its file when the developer configures nothing. Under
#: `$XDG_STATE_HOME` because these are derived, disposable, per-machine counts -- not config
#: (which belongs in `$XDG_CONFIG_HOME`) and not durable evidence (which is the committed pin).
DEFAULT_REL = Path("tdt") / "telemetry.jsonl"

#: The variable a developer or an installer sets when the file lives elsewhere. One name, so a
#: plugin author has one thing to document.
ENV_VAR = "TDTOBS_TELEMETRY"


@dataclass(slots=True)
class Telemetry:
    """The rows and the cut they came from. `rows == []` is a measured empty, never a guess."""

    path: Path
    pin: dict[str, Any]
    rows: list[dict[str, Any]] = field(default_factory=list)
    bad: list[str] = field(default_factory=list)

    def by_session(self) -> dict[str, list[dict[str, Any]]]:
        """Sessions keyed by `source.session`; an unnamed session is one key, not dropped."""
        out: dict[str, list[dict[str, Any]]] = {}
        for row in self.rows:
            key = (row.get("source") or {}).get("session") or "<unnamed>"
            out.setdefault(key, []).append(row)
        return out


def default_path() -> Path:
    """The documented default, resolved for this machine."""
    state = os.environ.get("XDG_STATE_HOME")
    base = Path(state) if state else Path.home() / ".local" / "state"
    return base / DEFAULT_REL


def source_path(explicit: str | os.PathLike[str] | None = None) -> Path | None:
    """The file to read, or None when no source is installed. Explicit beats env beats default."""
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get(ENV_VAR)
    if env:
        return Path(env).expanduser()
    candidate = default_path()
    return candidate if candidate.is_file() else None


def load(explicit: str | os.PathLike[str] | None = None) -> Telemetry | None:
    """Every parseable line and the pin; None when no telemetry source is installed.

    A torn or non-JSON line is kept in `bad` rather than dropped, so the report can print the
    count. Reading is bounded by the file itself -- one pass, no per-row file access.
    """
    path = source_path(explicit)
    if path is None or not path.is_file():
        return None
    rows: list[dict[str, Any]] = []
    bad: list[str] = []
    for number, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            bad.append(f"line {number}: not JSON")
            continue
        found = schema.problems(row)
        if found:
            bad.append(f"line {number}: {'; '.join(found)}")
            continue
        rows.append(row)
    return Telemetry(path=path, pin=schema.pin(path), rows=rows, bad=bad)
