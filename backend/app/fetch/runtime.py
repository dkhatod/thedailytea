"""The host-owned fetch runtime: shared robots cache, host budget and pacing."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from threading import Lock
from weakref import WeakKeyDictionary

from app.fetch.budget import HostBudget
from app.fetch.pacing import OriginPacer
from app.fetch.robots import RobotsCache


@dataclass
class FetchRuntime:
    """Per-origin robots, host budget and pacing shared by host-owned clients."""

    budget: HostBudget = field(default_factory=HostBudget)
    robots: RobotsCache = field(default_factory=RobotsCache)
    pacer: OriginPacer = field(default_factory=OriginPacer)


_RUNTIMES: WeakKeyDictionary[asyncio.AbstractEventLoop, FetchRuntime] = WeakKeyDictionary()
_RUNTIME_LOCK = Lock()
_FALLBACK_RUNTIME: FetchRuntime | None = None


def host_runtime() -> FetchRuntime:
    """The host fetch runtime for the running event loop (one loop per production process)."""
    global _FALLBACK_RUNTIME
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        with _RUNTIME_LOCK:
            if _FALLBACK_RUNTIME is None:
                _FALLBACK_RUNTIME = FetchRuntime()
            return _FALLBACK_RUNTIME
    with _RUNTIME_LOCK:
        runtime = _RUNTIMES.get(loop)
        if runtime is None:
            runtime = FetchRuntime()
            _RUNTIMES[loop] = runtime
        return runtime
