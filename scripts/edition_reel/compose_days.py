"""Compose one real day with the product's own station, and time each stage.

No repository query is unscoped: the reel only reads the named day file. The corpus file
and its measured overlay are hashed before composition, so a cached bundle cannot outlive
its inputs or the engine that made it.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CURATED = REPO / "backend" / "app" / "curated"
DEFAULT_COMPOSE_CACHE = REPO / "harness-local" / "cache" / "compose"
sys.path.insert(0, str(REPO / "backend"))

import stages  # noqa: E402
from cached_bundle import read_valid_bundle  # noqa: E402
from day_input import (  # noqa: E402, F401
    bundle_input_key,
    file_sha256,
    input_key,
    resolve_day_input,
)
from served import unserved  # noqa: E402  (the reel's own module: what this run can serve)

from app.curated.contracts import block_rows  # noqa: E402
from app.curated.contracts.style import Style  # noqa: E402
from app.curated.critic.checks import Judge as RhythmJudge  # noqa: E402
from app.curated.critic.sequence import reason as sequence_reason  # noqa: E402
from app.curated.editor.edition_plan import make_plan_set  # noqa: E402
from app.curated.flow import FlowError, cuts_for  # noqa: E402
from app.curated.probes import review  # noqa: E402
from app.curated.styles import load_style  # noqa: E402


def style_sha256() -> str:
    """The content hash of the loaded house style."""
    return hashlib.sha256(load_style().model_dump_json().encode()).hexdigest()


COMPOSER_FILES: tuple[Path, ...] = (
    Path(__file__).resolve(),
    *(
        Path(__file__).with_name(name)
        for name in ("day_input.py", "cached_bundle.py", "probes_digest.py")
    ),
)


def composer_key(extra: tuple[Path, ...] = ()) -> str:
    """The content hash of the code that writes a bundle, so a composer edit cannot reuse one.

    `extra` is the caller's own file when its code shapes the bundle: `loop.py` post-processes
    the plan it composes, so a loop edit changes what prints (`loop12/` 12 pages, `loop13/` 13
    pages, one unchanged key, 30 Nov).
    """
    digest = hashlib.sha256()
    for path in (*COMPOSER_FILES, *extra):
        digest.update(path.name.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def engine_key(*, extra: tuple[Path, ...] = ()) -> str:
    """The stages one bundle depends on: its plan, its composer, and the composing code itself.

    A commit that touches no engine file must not bust the cache, and a commit that touches only
    `flow/` must not rebill the facts build or the editor (`stages.py`). `stages` walks the engine
    only, so the reel's own composer joins by its own digest: on 30 Nov the compose cache answered
    a bundle for a key that had not moved while the code that wrote it had (`main-article`
    EVIDENCE-13's 12-page and 13-page runs).
    """
    return f"{stages.bundle_key()}:{stages.probes_key()}:{composer_key(extra)}"


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes to one path through a temporary sibling and replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(data)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


def cached_compose(
    day: str,
    *,
    corpus_dir: Path,
    measured_dir: Path,
    engine_sha: str,
    style_hash: str,
    cache_dir: Path = DEFAULT_COMPOSE_CACHE,
    desks: bool = True,
    variant: str = "",
    compose_bundle: Callable[[], dict[str, Any]] | None = None,
    strict: bool = True,
    picture_cache: Path | None = None,
    expected_frames: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """One day's bundle, composed without the pictures this run cannot serve.

    A page states a photograph from facts measured long ago, and a rehearsal whose picture cache
    is cold has no file behind that address: the reader then draws the dashed `NO PICTURE` box,
    and a reader reads that as *broken* (ADR-0121). The plan's own printed addresses are what the
    shooter will ask for, so the second pass withholds exactly those and composes again — the
    cover re-negotiates to its type front, a plate or a column picture drops out, the words take
    the measure. With a warm cache the first pass finds nothing absent and nothing is composed
    twice.

    `picture_cache` is the shooter's own warm directory: the run's capability is read from the one
    place that serves the files, so a page and the reader cannot disagree about what is there.
    """
    first = _cached_once(
        day,
        corpus_dir=corpus_dir,
        measured_dir=measured_dir,
        engine_sha=engine_sha,
        style_hash=style_hash,
        cache_dir=cache_dir,
        desks=desks,
        variant=variant,
        compose_bundle=compose_bundle,
        strict=strict,
        expected_frames=expected_frames,
    )
    if picture_cache is None:
        return first
    withheld = unserved(first["bundle"], picture_cache)
    if not withheld:
        return first
    return _cached_once(
        day,
        corpus_dir=corpus_dir,
        measured_dir=measured_dir,
        engine_sha=engine_sha,
        style_hash=style_hash,
        cache_dir=cache_dir,
        desks=desks,
        variant=variant,
        compose_bundle=compose_bundle,
        strict=strict,
        cannot_serve=withheld,
        expected_frames=expected_frames,
    )


def _cached_once(
    day: str,
    *,
    corpus_dir: Path,
    measured_dir: Path,
    engine_sha: str,
    style_hash: str,
    cache_dir: Path = DEFAULT_COMPOSE_CACHE,
    desks: bool = True,
    variant: str = "",
    compose_bundle: Callable[[], dict[str, Any]] | None = None,
    strict: bool = True,
    cannot_serve: Collection[str] = (),
    expected_frames: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """One day's bundle from the shared cache, composed on a miss.

    The key binds the day, its resolved capture or measured input, the engine and probes
    contents, the style, `strict`, `variant`, the desks choice and which pictures this run
    could not serve. A cache file answers only when `read_valid_bundle` validates its bundle
    and frame plans against the expected frame ids. `compose_bundle` keeps a second
    composer's own semantics.
    """
    entry_input = resolve_day_input(day, corpus_dir, measured_dir)
    key = bundle_input_key(
        entry_input,
        engine_sha=engine_sha,
        style_sha256_value=style_hash,
        desks=desks,
        strict=strict,
        variant=variant,
        cannot_serve=cannot_serve,
    )
    entry = cache_dir / key
    bundle_path = entry / f"{day}.json"
    if bundle_path.is_file():
        frames = expected_frames
        if frames is None:
            frames = tuple(frame.frame_id for frame in load_style().frames)
        bundle = read_valid_bundle(entry, day, expected_frames=frames)
        if bundle is not None:
            return {
                "day": day,
                "bundle": bundle,
                "corpus_sha256": entry_input.corpus_sha256,
                "overlay_sha256": entry_input.overlay_sha256,
                "timings": {},
                "pages": {
                    frame["frame"]["frame_id"]: len(frame["plan"]["pages"]) if frame["plan"] else 0
                    for frame in bundle["frames"]
                },
                "input_key": key,
                "bundle_sha256": file_sha256(bundle_path),
                "cache_hit": True,
            }
    result: dict[str, Any]
    if compose_bundle is None:
        result = compose_one(
            day,
            corpus_dir=corpus_dir,
            measured_dir=measured_dir,
            desks=desks,
            strict=strict,
            cannot_serve=cannot_serve,
        )
    else:
        bundle = compose_bundle()
        result = {
            "day": day,
            "bundle": bundle,
            "corpus_sha256": entry_input.corpus_sha256,
            "overlay_sha256": entry_input.overlay_sha256,
            "timings": {},
            "pages": {
                frame["frame"]["frame_id"]: len(frame["plan"]["pages"]) if frame["plan"] else 0
                for frame in bundle["frames"]
            },
        }
    if resolve_day_input(day, corpus_dir, measured_dir) == entry_input:
        result.update(
            {
                "input_key": key,
                "bundle_sha256": write_bundle(entry, result)["bundle_sha256"],
                "cache_hit": False,
            }
        )
    else:
        payload = json.dumps(result["bundle"], ensure_ascii=False, separators=(",", ":")) + "\n"
        result.update(
            {
                "input_key": key,
                "bundle_sha256": hashlib.sha256(payload.encode()).hexdigest(),
                "cache_hit": False,
            }
        )
    return result


def compose_one(
    day: str,
    *,
    corpus_dir: Path,
    measured_dir: Path,
    desks: bool = True,
    strict: bool = True,
    restyle: Callable[[Style], Style] | None = None,
    cannot_serve: Collection[str] = (),
) -> dict[str, Any]:
    """One day's bundle, its input hashes and its stage timings (seconds).

    `restyle` changes the loaded style before it composes (a parameter test: change only data, and
    the paper changes). It is never part of the cache key, so a restyled day is never cached.
    """
    entry_input = resolve_day_input(day, corpus_dir, measured_dir)
    corpus_sha = entry_input.corpus_sha256
    overlay_sha = entry_input.overlay_sha256
    t0 = time.perf_counter()
    day_data = review.one_day_edition(day, directory=corpus_dir, desks=desks, measured=measured_dir)
    t_edit = time.perf_counter() - t0
    style = load_style()
    if restyle is not None:
        style = restyle(style)
    if strict:
        found = block_rows.check(style)
        if found:
            first = found[0]
            raise FlowError(
                f"the style's {first.params.get('block')} block states {first.code}: "
                f"{dict(first.params)}. The reader draws something nobody chose."
            )
    cuts = cuts_for(style)
    try:
        plan_set = make_plan_set(
            day_data.edition, cut_rule=style.body_cut, words_per_minute=238, style=style
        )
    except ValueError:
        plan_set = None
    composed: dict[str, float] = {}
    original = review.compose

    def timed_compose(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        try:
            kwargs["judge"] = RhythmJudge(
                style.judge_axes,
                style=style,
                editorial=kwargs.get("plan"),
                facts=kwargs.get("facts") or {},
            )
            kwargs["variants"] = plan_set.variants if plan_set is not None else ()
            kwargs.setdefault("sequence_reason", sequence_reason)
            kwargs.setdefault("cannot_serve", cannot_serve)
            kwargs.setdefault("strict", strict)
            return original(*args, **kwargs)
        finally:
            composed[str(kwargs.get("frame_id", "unknown"))] = time.perf_counter() - started

    review.compose = timed_compose
    try:
        t1 = time.perf_counter()
        bundle = review.bundle_of(
            kind="real",
            style=style,
            plan=day_data.plan,
            facts={item.item_id: item for item in day_data.pool},
            cuts=cuts,
            answer=None,
        )
        winner = next(
            (
                finding.get("params", {}).get("variant")
                for frame in bundle["frames"]
                for finding in (frame.get("plan") or {}).get("findings", [])
                if finding.get("code") == "arrangement.chosen"
            ),
            None,
        )
        if (
            plan_set is not None
            and isinstance(winner, int)
            and 0 <= winner < len(plan_set.variants)
        ):
            bundle["editorial"] = plan_set.variants[winner].plan.model_dump(mode="json")
        t_frames = time.perf_counter() - t1
    finally:
        review.compose = original

    timings = {
        "edit": round(t_edit, 3),
        **{f"compose_{name}": round(value, 3) for name, value in composed.items()},
        "critic_and_bundle": round(max(0.0, t_frames - sum(composed.values())), 3),
    }
    timings["total"] = round(sum(timings.values()), 3)
    return {
        "day": day,
        "bundle": bundle,
        "corpus_sha256": corpus_sha,
        "overlay_sha256": overlay_sha,
        "timings": timings,
        "pages": {
            frame["frame"]["frame_id"]: len(frame["plan"]["pages"]) if frame["plan"] else 0
            for frame in bundle["frames"]
        },
    }


def write_bundle(out_dir: Path, result: dict[str, Any]) -> dict[str, str]:
    """Write the station bundle plus one page-plan file per frame for the bare route."""
    out_dir.mkdir(parents=True, exist_ok=True)
    day = result["day"]
    bundle = result["bundle"]
    payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")) + "\n"
    _atomic_write_text(out_dir / f"{day}.json", payload)
    for frame in bundle["frames"]:
        frame_id = frame["frame"]["frame_id"]
        if frame["plan"] is None:
            continue
        plan = json.dumps(frame["plan"], ensure_ascii=False, separators=(",", ":")) + "\n"
        _atomic_write_text(out_dir / f"{day}-{frame_id}.json", plan)
    timings = result.get("timings")
    if timings:
        _atomic_write_text(
            out_dir / f"{day}-timings.json", json.dumps(timings, indent=1, sort_keys=True) + "\n"
        )
    return {"bundle_sha256": hashlib.sha256(payload.encode()).hexdigest()}
