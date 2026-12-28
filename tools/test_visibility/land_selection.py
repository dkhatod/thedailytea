"""Record the landing's nodeid-level shadow selection with a collection universe."""

from __future__ import annotations

import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .collection_manifest import write_collection_manifest

ROOT = Path(__file__).resolve().parents[2]


def _head(root: Path, runner: Any) -> str:
    done = runner(("git", "rev-parse", "HEAD"), cwd=root, timeout=60)
    text = done.stdout if isinstance(done.stdout, str) else ""
    return text.strip() if done.code == 0 else ""


def record_landing_selection(
    base: str,
    root: Path,
    paths: Sequence[str],
    run: Any = None,
    python: str | None = None,
) -> tuple[int, str]:
    """Record the shadow selection at this tree's head sha, naming its collection universe."""
    from harness.core import proc

    runner = proc.run if run is None else run
    head = _head(root, runner)
    if not head:
        return 1, "no head sha in this tree — selection not recorded"
    exe = python or sys.executable
    observe = ROOT / "tools" / "observe"
    with tempfile.TemporaryDirectory(prefix="land-collect-") as tmp:
        manifest = Path(tmp) / "collected.json"
        argv = [exe, str(observe), "affected", "--base", base, "--head", head, "--pr", head]
        argv += ["--record", "--json"]
        if write_collection_manifest(root, runner, exe, manifest, paths):
            argv += ["--collection-manifest", str(manifest)]
        ran = runner(tuple(argv), cwd=root, timeout=600)
    if ran.code != 0:
        return ran.code, f"observe affected exited {ran.code} — selection not recorded"
    try:
        data = json.loads(ran.stdout)
    except ValueError:
        return 1, "observe affected printed no JSON — selection not recorded"
    selected = len(data.get("selected") or [])
    stats = data.get("stats") or {}
    fraction = stats.get("selected_fraction")
    shown = f"{fraction:.4f}" if isinstance(fraction, (int, float)) else "unknown"
    return 0, (
        f"recorded mode={data.get('mode')} · {selected} nodeid(s) at {head[:12]} (pr {head[:12]})"
        f" · universe={stats.get('universe_size')} source={stats.get('universe_source')}"
        f" selected_fraction={shown} valve={stats.get('safety_valve')}"
    )
