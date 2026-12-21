"""One measured-day resolver and the common cache-input identity."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def file_sha256(path: Path) -> str:
    """The content hash of one file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class DayInput:
    """One day's capture, the measured file selected for it, and their content identities."""

    day: str
    capture: Path
    selected: Path
    selected_role: str
    selected_filename: str
    corpus_sha256: str
    overlay_sha256: str | None
    selected_sha256: str


def resolve_day_input(day: str, corpus_dir: Path, measured_dir: Path) -> DayInput:
    """Select the file one day's compose reads and hash both capture and selection."""
    capture = corpus_dir / f"{day}.json"
    if not capture.is_file():
        raise FileNotFoundError(f"no corpus day {day!r} at {capture}")
    from app.curated.probes import day_source

    selected = day_source.measured_day(capture, measured_dir)
    corpus_sha = file_sha256(capture)
    if selected.resolve() == capture.resolve():
        return DayInput(
            day=day,
            capture=capture,
            selected=capture,
            selected_role="capture",
            selected_filename=capture.name,
            corpus_sha256=corpus_sha,
            overlay_sha256=None,
            selected_sha256=corpus_sha,
        )
    try:
        filename = selected.relative_to(measured_dir).as_posix()
    except ValueError:
        filename = selected.name
    overlay_sha = file_sha256(selected)
    return DayInput(
        day=day,
        capture=capture,
        selected=selected,
        selected_role="measured",
        selected_filename=filename,
        corpus_sha256=corpus_sha,
        overlay_sha256=overlay_sha,
        selected_sha256=overlay_sha,
    )


def input_key(
    *,
    day: str,
    engine_sha: str,
    corpus_sha256: str,
    overlay_sha256: str | None,
    style_sha256_value: str,
    desks: bool,
    strict: bool = True,
    selected_role: str | None = None,
    selected_filename: str | None = None,
    selected_sha256: str | None = None,
    cannot_serve: Collection[str] = (),
) -> str:
    """The only key that may reuse a bundle: inputs, engine, style, paper version, strictness,
    the selected measured file, and which picture files this run could not serve.

    The absence set is part of the key because it changes the paper: two runs over one day, one
    with a warm picture cache and one without it, must never read each other's bundle. It is
    folded in only when it is not empty, so every key written before this existed still answers.
    """
    payload: list[Any] = [
        day,
        engine_sha,
        corpus_sha256,
        overlay_sha256,
        style_sha256_value,
        desks,
        strict,
    ]
    if selected_role is not None:
        payload.extend(["selected", selected_role, selected_filename, selected_sha256])
    if cannot_serve:
        payload.append(["cannot_serve", *sorted(cannot_serve)])
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def bundle_input_key(
    entry: DayInput,
    *,
    engine_sha: str,
    style_sha256_value: str,
    desks: bool = True,
    strict: bool = True,
    variant: str = "",
    cannot_serve: Collection[str] = (),
) -> str:
    """The cache key for one resolved day input under a given engine, style and variant."""
    return input_key(
        day=entry.day,
        engine_sha=f"{engine_sha}:{variant}" if variant else engine_sha,
        corpus_sha256=entry.corpus_sha256,
        overlay_sha256=entry.overlay_sha256,
        style_sha256_value=style_sha256_value,
        desks=desks,
        strict=strict,
        selected_role=entry.selected_role,
        selected_filename=entry.selected_filename,
        selected_sha256=entry.selected_sha256,
        cannot_serve=cannot_serve,
    )
