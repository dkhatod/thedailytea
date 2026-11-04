"""Safe exception metadata for operator logs; never include exception text."""

import re
import traceback
from pathlib import Path
from types import TracebackType


def safe_exception(exc: BaseException) -> dict[str, object]:
    tb: TracebackType | None = exc.__traceback__
    result: dict[str, object] = {
        "type": type(exc).__name__,
        "frames": [
            {"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
            for frame in traceback.extract_tb(tb)
        ],
    }
    state = getattr(getattr(exc, "orig", None), "sqlstate", None)
    if isinstance(state, str) and re.fullmatch(r"[0-9A-Z]{5}", state):
        result["sqlstate"] = state
    return result
