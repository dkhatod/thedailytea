"""What identifies one Vitest row: the title fingerprint and the unit key.

Split out of ``vitest.py`` at the 700-line module budget. Two identities, and
they answer different questions:

- ``name_fingerprint`` (a.k.a. ``full_name_fingerprint`` in summaries) is the
  durable *flaky/cluster* identity: the same test title in the same file
  across runs. The lake stores it as ``name_fingerprint``, so it must never
  change shape.
- ``unit_key`` is the row identity inside one run: project + file + line +
  column + title fingerprint (+ an occurrence index for a rendered duplicate).
  The lake stores it as ``nodeid``, which is its primary key with ``run_id``.

``vt_fingerprint`` shortens an issue label; it is not an identity of a test.
"""

from __future__ import annotations

from typing import Any

from .common import canonical, digest_bytes

__all__ = ["name_fingerprint", "unit_key", "vt_fingerprint"]


def name_fingerprint(name: str) -> str:
    return digest_bytes(name.encode("utf-8"))[:16]


def unit_key(
    name: str, file: str, line: int, column: int, project: str = "", occurrence: int = 0
) -> str:
    payload: dict[str, Any] = {
        "project": project,
        "file": file,
        "line": line,
        "column": column,
        "full_name_fingerprint": digest_bytes(name.encode("utf-8")),
    }
    # Only a rendered duplicate carries an index, so every key that exists
    # today keeps its exact bytes (see `vitest.reconcile`'s expansion).
    if occurrence:
        payload["occurrence"] = occurrence
    return digest_bytes(canonical(payload).encode("utf-8"))[:16]


def vt_fingerprint(unit: str, kind: str, code: str) -> str:
    return digest_bytes(canonical(["vitest", unit, kind, code]).encode("utf-8"))[:12]
