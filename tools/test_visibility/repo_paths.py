"""The repository root, for paths that must mean one thing from any cwd.

Coverage ingests are started wherever the operator is: an observed Vitest run
has to start in ``frontend/`` (discovery resolves ``src/...`` there) and a
pytest run starts at the root, yet both must store the same repository-
relative ``source_file`` keys (``frontend/src/…``, ``backend/app/…``) because
that is what the selector and the reports join on.

The marker is the layout this package already assumes elsewhere
(``coverage_collect``'s source prefixes): a directory holding ``frontend/src``.
Nearest ancestor wins, and ``cwd`` is the fallback so a fixture-shaped tree
that has no such layout behaves exactly as before.
"""

from __future__ import annotations

from pathlib import Path

__all__ = ["repo_root"]

FRONTEND_SOURCE = ("frontend", "src")


def repo_root(cwd: Path) -> Path:
    """Nearest ancestor of ``cwd`` that holds ``frontend/src``, else ``cwd``."""
    cwd = Path(cwd)
    for candidate in (cwd, *cwd.parents):
        if candidate.joinpath(*FRONTEND_SOURCE).is_dir():
            return candidate
    return cwd
