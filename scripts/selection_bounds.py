"""Bound selected verify-changed runs that include unmarked real-corpus tests."""

from __future__ import annotations

from dataclasses import dataclass

from land_suite_config import CORPUS_QUALITY_FILES  # pyrefly: ignore[missing-import]

CORPUS_WORKERS = "2"
CORPUS_TIMEOUT_S = 1800


@dataclass(frozen=True)
class SelectionBounds:
    corpus_files: tuple[str, ...]
    env: dict[str, str]
    timeout: str | None

    def receipt(self, timeout: str | None) -> str:
        return (
            f"bounded corpus selection: {len(self.corpus_files)} corpus-referencing test file(s)"
            f" · workers {CORPUS_WORKERS} · TIMEOUT={timeout}"
        )

    def stage(
        self, argv: list[str], base_env: dict[str, str], owner_timeout: str | None
    ) -> tuple[list[str], dict[str, str], str | None]:
        timeout = self.timeout or owner_timeout
        if timeout is not None:
            argv.append(f"TIMEOUT={timeout}")
        receipt = f"verify-changed: {self.receipt(timeout)}" if self.corpus_files else None
        return argv, {**base_env, **self.env}, receipt


def bounds_for(tests: tuple[str, ...], owner_timeout: str | None) -> SelectionBounds:
    known = frozenset(CORPUS_QUALITY_FILES)
    corpus = tuple(path for path in tests if path in known)
    if not corpus:
        return SelectionBounds((), {}, None)
    timeout = str(CORPUS_TIMEOUT_S)
    if owner_timeout is not None:
        try:
            timeout = str(max(1, min(int(owner_timeout), CORPUS_TIMEOUT_S)))
        except ValueError:
            timeout = str(CORPUS_TIMEOUT_S)
    return SelectionBounds(corpus, {"LAND_SUITE_WORKERS": CORPUS_WORKERS}, timeout)
