"""The selector's declared data-edge channel: a file read by path, not imported.

``selector_closure`` resolves static AST imports only, so a test that reads a data file
(a baseline or config) or that spans global source files with ``rglob`` (a reason-code
census, an error registry) has no import edge to the changed file. The checkout declares
those edges in ``pyproject.toml [[tool.tdt.visibility.data_edges]]``; this module turns a
changed path matching a row into the row's declared test nodeids. It is the shadow-selector
sibling of ``scripts/impact.py``'s declared rung, read from the same config rows so the
two selectors cannot disagree.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from .selector_closure import DataEdge, data_edges


def _discover_test_nodeids(root: Path, rel_file: str) -> list[str]:
    """AST-discover test nodeids in a python test file (no pytest run)."""
    if not rel_file.endswith(".py"):
        return []
    path = root / rel_file
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return []
    nodeids: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                nodeids.append(f"{rel_file}::{node.name}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                    sub.name.startswith("test_")
                ):
                    nodeids.append(f"{rel_file}::{node.name}::{sub.name}")
    return nodeids


def matching_edges(path: str, edges: tuple[DataEdge, ...]) -> tuple[DataEdge, ...]:
    """The declared rows whose glob matches this whole repo-relative path."""
    return tuple(
        edge for edge in edges if edge.tests and edge.glob and Path(path).full_match(edge.glob)
    )


def add_declared_edges(
    sel: Any,
    root: Path,
    changed_files: list[str],
    universe_by_file: dict[str, list[str]],
    universe: set[str],
) -> dict[str, int]:
    """Add every declared test nodeid a changed path reaches; return the channel's own counts.

    A declared test already in the lake uses its known nodeids; a test file the lake has
    never run is AST-discovered (the same fail-soft rule the changed-test channel uses).
    The data files selected stay bounded by the declared rows: a path no row names adds
    nothing here, so the channel never widens to a whole suite.
    """
    edges = data_edges(root)
    matched: set[str] = set()
    selected: set[str] = set()
    discovered: set[str] = set()
    for path in changed_files:
        hits = matching_edges(path, edges)
        if hits:
            matched.add(path)
        for edge in hits:
            for test in edge.tests:
                nodeids = universe_by_file.get(test) or _discover_test_nodeids(root, test)
                for nid in nodeids:
                    sel.add(nid, f"data-edge:{edge.glob}")
                    selected.add(nid)
                    if nid not in universe:
                        universe.add(nid)
                        discovered.add(nid)
    return {
        "matched_files": len(matched),
        "selected_nodeids": len(selected),
        "discovered_nodeids": len(discovered),
    }
