"""Where the harness runs, and what its config says. THE ONE PLACE.

The harness resolves its root from its own location, once — the entry point does
that and hands it here. Everything else asks this module; a second `parents[2]`
anywhere is the bug this file exists to stop. `configure` is also how a test points
a copy of the harness at a fixture repo, so nothing has to thread a root and a
config through forty functions.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path()  # set by `configure`, before any command runs
CFG: dict[str, Any] = {}

_FALLBACK_CFG: dict[str, Any] = {
    "paths": {
        "corpus": "harness/corpus",
    },
    "seam_warn": {"enabled": False, "warn_paths": []},
    "domain_paths": {},
}


def configure(root: Path) -> None:
    """Point the harness at `root` and load its config.

    The entry point calls this once, before any command. A test may call it before
    invoking the harness, to point a copy at a fixture repo.
    """
    global ROOT, CFG
    ROOT = root.resolve()
    CFG = load_toml(ROOT)


def paths(kind: str) -> Path:
    """A configured directory relative to this checkout."""
    return ROOT / CFG["paths"][kind]


def load_toml(root: Path) -> dict[str, Any]:
    cfg_path = root / "harness/harness.toml"
    if not cfg_path.exists():
        return dict(_FALLBACK_CFG)
    try:
        import tomllib
    except ImportError:
        print("[error] Python 3.11+ required for tomllib", file=sys.stderr)
        sys.exit(2)
    try:
        raw = cfg_path.read_bytes()
    except OSError as e:
        print(f"[error] cannot read {cfg_path}: {e}", file=sys.stderr)
        sys.exit(2)
    try:
        user_cfg = tomllib.loads(raw.decode("utf-8"))
    except Exception as e:
        print(f"[error] harness.toml is malformed: {e}", file=sys.stderr)
        sys.exit(2)
    merged = dict(_FALLBACK_CFG)
    for k, v in user_cfg.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged
