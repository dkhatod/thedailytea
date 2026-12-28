"""Always-core nodeids from the checkout's seam_checks table.

Split from selector.py so the shadow selector stays within its recorded size budget.
"""

from __future__ import annotations

import shlex
from contextlib import suppress
from pathlib import Path
from typing import Any

from .config import seam_checks
from .selector_data import _discover_test_nodeids


def _seam_checks_table(root: Path) -> dict[str, Any]:
    _, checks = seam_checks(root)
    return checks


def _core_nodeids(root: Path, universe_by_file: dict[str, list[str]]) -> dict[str, str]:
    core: dict[str, str] = {}
    for prefix, commands in _seam_checks_table(root).items():
        if not isinstance(commands, list):
            continue
        for command in commands:
            if not isinstance(command, str):
                continue
            with suppress(ValueError):
                tokens = shlex.split(command)
                for tok in tokens:
                    if ".py::" in tok:
                        core[tok] = f"core:seam_checks:{prefix}"
                    elif tok.endswith(".py") and "test" in Path(tok).name:
                        reason = f"core:seam_checks:{prefix}"
                        discovered = _discover_test_nodeids(root, tok) or universe_by_file.get(
                            tok, []
                        )
                        for nid in discovered:
                            core[nid] = reason
    return core
