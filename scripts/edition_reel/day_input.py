"""One corpus-day selection operation and measured-day input identity."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_DAY_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_BARE_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class DayChoice:
    """One eligible day a request matched: its exact stem and the corpus root holding it."""

    stem: str
    corpus_root: Path


class DaySelectionError(FileNotFoundError):
    """A request that names no eligible day, or more than one."""


class DayNotFound(DaySelectionError):
    """No eligible day in the declared scope matches the request."""

    def __init__(self, asked: str, roots: Sequence[Path], available: Sequence[str]) -> None:
        self.asked = asked
        self.roots = tuple(roots)
        names = sorted(set(available))
        near = ", ".join(names[:6])
        suffix = f" -- {len(names)} day(s) here, e.g. {near}" if near else ""
        super().__init__(
            f"no day named {asked!r} in {', '.join(str(root) for root in roots)}{suffix}"
        )


class DayAmbiguous(DaySelectionError):
    """Two or more eligible days match a request; the choices are listed, never guessed."""

    def __init__(self, asked: str, choices: Sequence[DayChoice]) -> None:
        self.asked = asked
        self.choices = tuple(choices)
        names = ", ".join(f"{one.stem} ({one.corpus_root.name})" for one in self.choices)
        super().__init__(f"{asked!r} names {len(self.choices)} days: {names}. Name one exactly.")


@dataclass(frozen=True)
class DaySelection:
    """One eligible day selected in a declared corpus scope, and how the request matched."""

    stem: str
    corpus_root: Path
    measured_partner: Path
    matched: str


def measured_partner_for(corpus_root: Path) -> Path:
    """The measured overlay directory paired with one corpus root."""
    beside = corpus_root.parent / "measured"
    return beside if beside.is_dir() else corpus_root / "measured"


def _day_document(path: Path) -> bool:
    from app.curated.probes.day_source import _day_document as day_shape

    return day_shape(path)


def day_stems(corpus: Path, *, day_prefix_only: bool = True) -> tuple[str, ...]:
    """The eligible day stems in one corpus root, in deterministic sorted order."""
    if not corpus.is_dir():
        return ()
    found = [
        path.name.removesuffix(".json")
        for path in corpus.iterdir()
        if path.is_file()
        and path.name.endswith(".json")
        and _DAY_DATE.search(path.name)
        and (not day_prefix_only or path.name.startswith("day-"))
        and _day_document(path)
    ]
    return tuple(sorted(found))


def _day_candidates(roots: Sequence[Path], *, day_prefix_only: bool) -> list[tuple[str, Path]]:
    seen: set[Path] = set()
    found: list[tuple[str, Path]] = []
    for root in roots:
        key = root.resolve()
        if key in seen:
            continue
        seen.add(key)
        found.extend((stem, root) for stem in day_stems(root, day_prefix_only=day_prefix_only))
    return found


def _selection(stem: str, root: Path, matched: str) -> DaySelection:
    return DaySelection(stem, root, measured_partner_for(root), matched)


def select_day(
    asked: str,
    *,
    roots: Sequence[Path],
    day_prefix_only: bool = False,
) -> DaySelection:
    """Select one eligible day in the declared roots and say how the request matched.

    Exact eligible full stem wins in declared root order. A bare date must match one eligible
    day across the whole declared scope. Other shorthand is accepted only when it matches one
    day. Ambiguity raises DayAmbiguous listing every choice; nothing is warmed, fetched,
    rendered or written.
    """
    bases = tuple(roots)
    if not bases:
        raise ValueError("select_day needs at least one corpus root")
    candidates = _day_candidates(bases, day_prefix_only=False)
    for stem, root in candidates:
        if stem == asked:
            return _selection(stem, root, "exact")
    if day_prefix_only:
        candidates = [(stem, root) for stem, root in candidates if stem.startswith("day-")]
    if _BARE_DATE.fullmatch(asked):
        hits = [
            (stem, root)
            for stem, root in candidates
            if re.search(rf"(?<!\d){re.escape(asked)}(?!\d)", stem)
        ]
        if len(hits) == 1:
            return _selection(hits[0][0], hits[0][1], "date")
        if hits:
            raise DayAmbiguous(asked, [DayChoice(stem, root) for stem, root in hits])
        raise DayNotFound(asked, bases, [stem for stem, _ in candidates])
    hits = [(stem, root) for stem, root in candidates if stem == f"day-{asked}" or asked in stem]
    if len(hits) == 1:
        stem, root = hits[0]
        matched = "day-prefix" if stem == f"day-{asked}" else "shorthand"
        return _selection(stem, root, matched)
    if hits:
        raise DayAmbiguous(asked, [DayChoice(stem, root) for stem, root in hits])
    raise DayNotFound(asked, bases, [stem for stem, _ in candidates])


def resolve_days(days: Sequence[str], corpora: Sequence[Path]) -> dict[Path, list[str]]:
    """Group requested day names by the corpus root each resolves to."""
    groups: dict[Path, list[str]] = {}
    for day in days:
        found = select_day(day, roots=corpora)
        groups.setdefault(found.corpus_root, []).append(found.stem)
    return groups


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
