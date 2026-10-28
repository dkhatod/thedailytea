"""Typed account-owned notebook appearance (ADR-0026)."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class NotebookPrefs:
    theme: Literal["light", "sepia", "night"] = "light"
    accent: Literal["default", "blue", "sage", "plum"] = "default"
    font: Literal["serif", "sans", "mono"] = "serif"
    size: int = 19
    width: Literal["focused", "full"] = "focused"
    density: Literal["comfortable", "compact"] = "comfortable"
    source_mode: bool = False


DEFAULT_PREFS = NotebookPrefs()
