"""The check-write-verify step every generated-doc writer answers through.

Split from `rederive_docs.py` when the context map joined its owned paths and the module
sat at its recorded line budget: one seam, imported as `rederive_docs._step`.
"""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from harness.core import proc  # pyrefly: ignore[missing-import]


def pass_cache() -> None:
    """Give this pass's children one shared scan cache (`reachable.judged`, fingerprint-keyed).

    A rederive pass runs six writer processes, then census, then reachability in the parent; three
    of them judge the same tree with the same inputs. One env directory lets each result be computed
    once and reused while the content stat/HEAD fingerprint is unchanged (any edit, commit or
    generator write is a new key). No file survives this process: atexit removes the directory.
    """
    if os.environ.get("TDT_PASS_CACHE_DIR"):
        return
    directory = tempfile.mkdtemp(prefix="tdt-rederive-pass-")
    os.environ["TDT_PASS_CACHE_DIR"] = directory
    atexit.register(shutil.rmtree, directory, True)


def step(
    root: Path,
    say: Callable[[str, str], None],
    name: str,
    script: str,
    paths: tuple[str, ...],
    flags: tuple[str, ...] = (),
) -> int:
    """`--check` first, `--write` on drift, then `--check`; `flags` reach all three."""
    pass_cache()
    checked = proc.run([sys.executable, script, "--check", *flags], cwd=root, timeout=300)
    if checked.code == 0:
        say(name, f"{', '.join(paths)} unchanged (--check green)")
        return 0
    if checked.code != 1:
        detail = str(checked.stderr).strip()[-400:] or str(checked.stdout).strip()[-400:]
        say(name, f"refused (--check exit {checked.code}): {detail}")
        return 2
    ran = proc.run([sys.executable, script, "--write", *flags], cwd=root, timeout=300)
    if ran.code != 0:
        detail = str(ran.stderr).strip()[-400:] or str(ran.stdout).strip()[-400:]
        say(name, f"writer failed (exit {ran.code}): {detail}")
        return 2
    again = proc.run([sys.executable, script, "--check", *flags], cwd=root, timeout=300)
    if again.code != 0:
        say(name, f"still drifted after writing (--check exit {again.code})")
        return 2
    say(name, f"updated {', '.join(paths)} (--check drifted, now green)")
    return 0
