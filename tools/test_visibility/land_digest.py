"""The landing receipt's content-addressed tree digest and the receipt paths it excludes.

One owner for the tree identity that both the landing floor and the read-only
reconciler bind evidence to; a product script imports this module, never the
reverse.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import proc

RECEIPT = ".cache/land/suite_green.json"
CORPUS_RECEIPT = ".cache/land/corpus_quality.json"
EVIDENCE = ".cache/land/precheck_obligations.json"


def tree_digest(root: Path, run: Callable[..., Any] = proc.run) -> str:
    """sha256 over sorted `git ls-files -s` lines, minus the receipt artifacts."""
    ran = run(("git", "ls-files", "-s"), cwd=root, timeout=60)
    if ran.code != 0:
        return ""
    lines = []
    for line in ran.stdout.splitlines():
        _meta, _, path = line.partition("\t")
        if line.strip() and path not in (RECEIPT, CORPUS_RECEIPT, EVIDENCE):
            lines.append(line)
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()
