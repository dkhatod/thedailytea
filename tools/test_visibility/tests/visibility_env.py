"""Environment for visibility tests that launch their own guard and observer.

A parent `make tests` exports guard and observer settings (the guard receipt,
pytest counts, observer run identity). A test owns its own settings, so
visibility tests build their child environment through this helper.
"""

from __future__ import annotations

import os
from pathlib import Path

_INHERITED_GUARD_ENV = (
    "MEMGUARD_RECEIPT",
    "MEMGUARD_RECEIPTS",
    "TDTOBS_RUN_ID_OUT",
    "TDTOBS_TESTS_OBSERVE",
    "TDTOBS_PYTEST_COUNTS",
    "TDTOBS_RUN_DIR",
    "TDTOBS_RUN_ID",
    "TDTOBS_BINDING_ID",
    "TDTOBS_STAGE",
    "TDTOBS_ATTEMPT",
)


def visibility_env(home: Path, **extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["VISIBILITY_HOME"] = str(home)
    env.pop("VISIBILITY_HOME_HINT", None)
    for key in _INHERITED_GUARD_ENV:
        env.pop(key, None)
    env.update(extra)
    return env
