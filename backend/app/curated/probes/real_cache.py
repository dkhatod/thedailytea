"""The shared cache for the station's real-day fixtures.

`review.real_day_plans` and `review.build_real_bundles` are read by many tests and by the
station command. This module keeps their inputs and outputs in the same content-keyed
cache the edition reel uses, so a second process reads the first one's work. The composer
stays the station's own: a fixture keeps the plan, facts and answer key it had before the
cache, only the repeated work disappears.

The helper lives in `scripts/edition_reel` because that is where the reel's key and bundle
writer already live. Import it lazily: a product module does not need a script on its import
path until a fixture actually asks for the cache.
"""

from __future__ import annotations

import hashlib
import json
import pickle
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from app.curated.probes.bundle_keys import plan_digest, station_keys

ROOT = Path(__file__).resolve().parents[4]
COMPOSE_CACHE = ROOT / "harness-local" / "cache" / "compose"


def _compose_days() -> Any:
    scripts = ROOT / "scripts" / "edition_reel"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import compose_days

    return compose_days


def style_hash(style: Any) -> str:
    """The same key the reel uses, for a style a caller states explicitly."""
    return hashlib.sha256(style.model_dump_json().encode()).hexdigest()


def cached_plans(
    compute: Callable[[], Sequence[tuple[str, Any, tuple[Any, ...]]]],
    *,
    paths: tuple[Path, Path, Path],
    house_style_hash: str,
) -> Sequence[tuple[str, Any, tuple[Any, ...]]]:
    """The edited plans and fact pools, shared across processes until an input changes."""
    helper = _compose_days()
    files = []
    for directory in paths:
        files.extend(
            sorted(path for path in directory.glob("*.json")) if directory.is_dir() else []
        )
    corpus_hash = hashlib.sha256()
    for path in files:
        corpus_hash.update(f"{path.parent.name}/{path.name}".encode())
        corpus_hash.update(helper.file_sha256(path).encode())
    key = helper.input_key(
        day="__real_day_plans_by_path__",
        engine_sha=_compose_days().stages.key("plan"),
        corpus_sha256=corpus_hash.hexdigest(),
        overlay_sha256=None,
        style_sha256_value=house_style_hash,
        desks=True,
    )
    entry = COMPOSE_CACHE / "plans" / f"{key}.pkl"
    if entry.is_file():
        try:
            return pickle.loads(entry.read_bytes())  # noqa: S301 - local, key-bound cache
        except (OSError, ValueError, TypeError, AttributeError, pickle.UnpicklingError):
            pass  # a torn or stale cache is a miss, never a reason to fail a fixture
    plans = compute()
    helper.atomic_write_bytes(entry, pickle.dumps(plans))
    return plans


def cached_bundle(
    name: str,
    plan: Any,
    pool: Sequence[Any],
    *,
    paths: tuple[Path, Path, Path],
    answers: Any,
    style: Any,
    cuts: Any,
    desks_of: Callable[[str], tuple[dict[str, str], bool]] | None = None,
) -> dict[str, Any]:
    """One station bundle: the station composes on a miss, every later reader reuses it.

    `desks_of` states the source desks the day file carries, so a cached bundle keeps the
    reader's own choice instead of the editor's guess.
    """
    from app.curated.probes.review import bundle_of

    def compose_bundle() -> dict[str, Any]:
        from app.curated.probes import measured as measured_overlay

        desks, stated = desks_of(name) if desks_of is not None else (None, True)
        return bundle_of(
            kind="real",
            style=style,
            plan=plan,
            facts={item.item_id: item for item in pool},
            cuts=cuts,
            answer=answers.get(name),
            source_desks=desks,
            desks_stated=stated,
            measured_reason=measured_overlay.stale(measured, f"{day}.json"),
        )

    helper = _compose_days()
    corpus, refetched, measured = paths
    day = name.removesuffix("-desks")
    source = next((root for root in (corpus, refetched) if (root / f"{day}.json").is_file()), None)
    if source is None:
        return compose_bundle()
    answer_hash = hashlib.sha256(
        json.dumps(answers, sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()
    variant = f"station:{name}:{style_hash(style)}:{answer_hash}:{plan_digest(plan, pool)}"
    result = helper.cached_compose(
        day,
        corpus_dir=source,
        measured_dir=measured,
        engine_sha=helper.engine_key(),
        style_hash=style_hash(style),
        variant=variant,
        desks=name.endswith("-desks"),
        compose_bundle=compose_bundle,
        expected_frames=tuple(frame.frame_id for frame in style.frames),
    )
    return result["bundle"]


def station_bundles(
    plans: Sequence[tuple[str, Any, Any]],
    *,
    paths: tuple[Path, Path, Path],
    answers: Any,
    style: Any,
    cuts: Any,
    desks_of: Callable[[str], tuple[dict[str, str], bool]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Every real-day bundle the station hands to its readers, one cached entry per variant."""
    return {
        key: cached_bundle(
            name,
            plan,
            pool,
            paths=paths,
            answers=answers,
            style=style,
            cuts=cuts,
            desks_of=desks_of,
        )
        for key, (name, plan, pool) in zip(station_keys(plans), plans, strict=True)
    }


def _named_source_desks(name: str) -> tuple[dict[str, str], bool]:
    """The stated desks of one captured day, from the day's own file."""
    from app.curated.probes.desk_provenance import named_source_desks
    from app.curated.probes.review import CORPUS, REFETCHED

    return named_source_desks(name, (REFETCHED, CORPUS))


def build_real_bundles(
    *, style: Any = None, names: tuple[str, ...] = ()
) -> dict[str, dict[str, Any]]:
    """Every captured day as a bundle; the house snapshot serves a later reader.

    A call that states its own style composes under that style, since its answer
    differs. Desk provenance lives in `desk_provenance`; this module keeps the
    composition, not the decision about which desk a source belongs to.

    `names` states the days to compose: a reader that inspects one kind of day does not pay for
    the rest (a cold corpus compose is a hundred seconds a desk day).

    The house composition is cached in `_house`, and every caller gets a `deepcopy` of
    it: a `functools.cache` here handed the same object to every caller, so an editor
    that edited its copy edited the next reader's too (found 1 Dec 2026, the exhibit
    snapshot test). One compose per process, one copy per caller.
    """
    from copy import deepcopy

    from app.curated.flow.book import cuts_for
    from app.curated.probes.review import (
        CORPUS,
        MEASURED,
        REFETCHED,
        answer_key,
        real_day_plans,
    )
    from app.curated.styles import load_style

    global _house

    if not CORPUS.is_dir() and not REFETCHED.is_dir():
        return {}
    if style is None and not names and _house is not None:
        return deepcopy(_house)
    house = style if style is not None else load_style()
    wanted = set(names)
    plans = [one for one in real_day_plans() if not wanted or one[0] in wanted]
    bundles = station_bundles(
        plans,
        paths=(CORPUS, REFETCHED, MEASURED),
        answers=answer_key(),
        style=house,
        cuts=cuts_for(house),
        desks_of=_named_source_desks,
    )
    if style is None and not names:
        _house = bundles
    return deepcopy(bundles) if style is None else bundles


#: The house-style bundles, composed once per process (the compose cache holds the road).
_house: dict[str, dict[str, Any]] | None = None
