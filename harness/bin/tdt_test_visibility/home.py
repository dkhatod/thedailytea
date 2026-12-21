"""The visibility package's path for the home primitives, owned by `harness/core/home.py`.

`HOME_ENV`, `run_root` and the shared-checkout resolution moved into `harness/core/` so the
adapter's copy boundary is literally `harness/core/` + `harness/bin/` top level: no core module
imports this package. Every name this module exported still resolves here.
"""

from __future__ import annotations

import sys
from pathlib import Path

#: `harness/bin` is on `sys.path` without the checkout root in several callers (see `text.py`);
#: the root is inserted first so `import harness.core.home` resolves to the package, never to
#: `harness/bin/harness.py`.
_CHECKOUT = Path(__file__).resolve().parents[3]
if str(_CHECKOUT) not in sys.path:
    sys.path.insert(0, str(_CHECKOUT))

from harness.core.home import (  # noqa: E402  # pyrefly: ignore[missing-import]
    HOME_ENV,
    POINTER,
    _lake,
    _recorded,
    _remember,
    clone_root,
    git_dir,
    run_root,
    shared_checkout,
    shared_git_dir,
)

__all__ = [
    "HOME_ENV",
    "POINTER",
    "_lake",
    "_recorded",
    "_remember",
    "clone_root",
    "git_dir",
    "run_root",
    "shared_checkout",
    "shared_git_dir",
]
