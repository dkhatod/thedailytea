"""Memoized name scans for repeated compose_ext checks in one test process."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import lru_cache
from pathlib import Path

import compose_ext_names  # pyrefly: ignore[missing-import]


def install() -> Callable[[], None]:
    original = compose_ext_names.mentioning

    @lru_cache(maxsize=256)
    def mentioned(
        files: tuple[Path, ...], names: tuple[str, ...]
    ) -> tuple[tuple[Path, int, str], ...]:
        return tuple(original(list(files), list(names)))

    def cached(files: Sequence[Path], names: Sequence[str]) -> list[tuple[Path, int, str]]:
        return list(mentioned(tuple(files), tuple(names)))

    compose_ext_names.mentioning = cached

    def restore() -> None:
        compose_ext_names.mentioning = original

    return restore
