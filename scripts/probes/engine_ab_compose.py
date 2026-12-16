"""Compose one corpus day, count what it cost, and draw every page through the reader.

The engine half of the A/B instrument (`scripts/probes/engine_ab.py` is the command; the artefact is
`scripts/probes/engine_ab_index.py`). Four things live here, and each has one job:

- **the pin** — a style copy whose ladder is one step (`pin_style`), or any style parameter at all
  (`restyle_style`). Both copy; neither edits the style it is handed, because `Style` is frozen
  but its lists are not (`styles/__init__.py:117`).
- **the safety wall** — a pinned paper is never written under the shipped style's cache key. The
  ladder run may read `cached_compose` (it *is* the shipped paper); every pinned run calls
  `compose_one(restyle=…)`, which takes no cache directory.
  `test_pinned_run_never_touches_the_shared_cache` fails if a pin is routed through the cache.
- **the meter** — compositions (`book._compose_at` calls, the fit lane's own unit), seconds and
  sampled peak RSS, so two engines are comparable on `book._compose_at` calls, not a
  stopwatch. (`fit_showcase`'s 265 -> 53 was the fit lane's reference reading; that tool was
  deleted by `lane/inventory` on 2026-12-15, so the number is a reading of a script that is
  only in git history — quote the current measurement, not this one.)
- **the sheets and the pictures** — `page_png.shoot` on the engine's own bundles, and one
  `warm.mjs` run for every picture the plans print, which states its own ceilings and names every
  address it could not reach.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REEL = ROOT / "scripts" / "edition_reel"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

import page_png  # noqa: E402  # pyrefly: ignore[missing-import]
from compose_days import (  # noqa: E402  # pyrefly: ignore[missing-import]
    DEFAULT_COMPOSE_CACHE,
    cached_compose,
    compose_one,
    engine_key,
    style_sha256,
    write_bundle,
)
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from pydantic import TypeAdapter  # noqa: E402

from app.curated.contracts.style import Style  # noqa: E402
from app.curated.flow import book  # noqa: E402

PICTURES = page_png.PICTURE_CACHE

# --------------------------------------------------------------------------- the day, twice


@dataclass(frozen=True)
class Engine:
    """One composition of one corpus day: the paper, what it cost, and where its sheets are."""

    label: str
    day: str
    desks: bool
    pin: float | None
    plan: dict[str, Any]
    composes: int
    seconds: float
    peak_mb: float
    cache_hit: bool
    fresh: bool
    out: Path
    variant: str = ""

    @property
    def slug(self) -> str:
        return slug_for(self.desks, self.pin, self.fresh, self.variant)

    @property
    def pages(self) -> list[dict[str, Any]]:
        return list(self.plan.get("pages") or ())

    @property
    def step(self) -> float:
        return float(self.plan.get("scale_step") or 0.0)

    def record(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "slug": self.slug,
            "day": self.day,
            "desks": self.desks,
            "pin": self.pin,
            "step": self.step,
            "pages": len(self.pages),
            "composes": self.composes,
            "seconds": self.seconds,
            "peak_mb": self.peak_mb,
            "cache_hit": self.cache_hit,
            "fresh": self.fresh,
            "variant": self.variant,
        }


def slug_for(desks: bool, pin: float | None, fresh: bool = False, variant: str = "") -> str:
    """The shot folder of one engine: the day is the corpus name, these are the paper.

    A variant is whatever else the engine changed (a style parameter other than the ladder), so two
    candidates of one day can never write their sheets over each other.
    """
    feet = "desks" if desks else "deskfree"
    tail = "ladder" if pin is None else f"pin{pin:+g}"
    if variant:
        tail = f"{tail}-{re.sub(r'[^a-z0-9.+-]+', '-', variant.lower()).strip('-')[:48]}"
    return f"{feet}-{tail}" + ("-fresh" if fresh else "")


def pin_style(step: float) -> Callable[[Style], Style]:
    """The settle's pin as data: the shipped ladder replaced by the one step the walk chose.

    One owner of the copy rule (`restyle_style`), so a pin and any other parameter can never
    disagree
    about whether they mutate the style they were handed. `Style` is frozen and its lists are not
    (`styles/__init__.py:117`), so a pin written as `style.fit.scale_steps[:] = [step]` would
    repin every composition after it in this process and the second engine would be measured
    against the first engine's pin, silently.
    """
    return restyle_style("fit.scale_steps", [step])


def restyle_style(path: str, value: Any) -> Callable[[Style], Style]:
    """Any style parameter as a *validated copy*: the pin is this with `fit.scale_steps=[step]`.

    The whole point of an A/B instrument is that B is data. `path` is a dotted path into the style
    (`fit.scale_steps`, `fit.slack_max_px`), `value` is JSON, and the value is validated against the
    field's own declared type before it is used: a typo raises `KeyError` naming the path it could
    not find, and a wrong type raises the contract's error, instead of composing a paper that
    silently ignored the parameter.

    Validating the *field* rather than the whole style is deliberate: `Style.model_validate` of a
    dumped style does not round-trip (nine `tokens.form` references resolve at load time from the
    token sheet), so a whole-style round trip would reject the shipped style itself. It never
    mutates the style it is handed — see `pin_style` for why that matters.
    """
    keys = path.split(".")

    def copy_at(model: Any, rest: Sequence[str]) -> Any:
        key = rest[0]
        fields = getattr(type(model), "model_fields", {})
        if key not in fields:
            raise KeyError(
                f"the style has no {path!r}: {key!r} is not a field of {type(model).__name__}"
            )
        child = getattr(model, key)
        if len(rest) > 1:
            return model.model_copy(update={key: copy_at(child, rest[1:])})
        changed = TypeAdapter(fields[key].annotation).validate_python(value)
        return model.model_copy(update={key: changed})

    def restyle(style: Style) -> Style:
        return copy_at(style, keys)

    return restyle


class Counter:
    """What one composition asked the engine for, in the fit lane's own units.

    `comp` is `book._compose_at` calls, plus wall and sampled peak RSS, so a pin's saving is a
    comparable count and not a stopwatch reading of a different machine.
    """

    def __init__(self) -> None:
        self.composes = 0
        self.seconds = 0.0
        self.peak_mb = _rss_mb()
        self.samples = 0
        self._stop = threading.Event()

    def sample(self) -> None:
        """Record the process's RSS until the run ends: a peak needs a sampler, not two reads."""
        while not self._stop.wait(0.25):
            self.peak_mb = max(self.peak_mb, _rss_mb())
            self.samples += 1


@contextmanager
def counted(compose: Callable[..., Any]) -> Iterator[Counter]:
    """Count the compositions `compose` serves, and the memory and seconds while it does.

    The engine is put back exactly as it was found, not as it was named: a caller may hand in a
    fake (that is how the cache wall is tested), and restoring the argument instead of the
    previous function would leave the fake installed for every test after it.
    """
    meter = Counter()
    began = time.perf_counter()
    previous = book._compose_at
    thread = threading.Thread(target=meter.sample, daemon=True, name="engine-ab-peak")
    thread.start()

    def charging(*args: Any, **kwargs: Any) -> Any:
        meter.composes += 1
        return compose(*args, **kwargs)

    book._compose_at = charging
    try:
        yield meter
    finally:
        book._compose_at = previous
        meter.peak_mb = round(max(meter.peak_mb, _rss_mb()), 1)
        meter.seconds = round(time.perf_counter() - began, 2)
        meter._stop.set()


def _rss_mb() -> float:
    """This process's resident set, in MB. psutil ships with the product, so no new dependency."""
    try:
        import psutil

        return psutil.Process().memory_info().rss / 1e6
    except Exception:  # pragma: no cover - a machine without psutil still reports composes
        return 0.0


def _frame_plan(bundle: dict[str, Any], frame: str) -> dict[str, Any]:
    """The one frame's page plan, which is the paper a reader of that frame gets."""
    for one in bundle.get("frames") or ():
        if one["frame"]["frame_id"] == frame and one.get("plan"):
            return one["plan"]
    raise SystemExit(f"engine_ab: the bundle has no plan for frame {frame!r}")


def compose_engine(
    day: page_png.Day,
    *,
    label: str,
    desks: bool,
    pin: float | None,
    out: Path,
    cache: Path | None = None,
    fresh: bool = False,
    frame: str = "a4",
    restyle: Callable[[Style], Style] | None = None,
    variant: str = "",
) -> Engine:
    """One engine's paper, its bundles under `out` and nothing written anywhere else.

    A pin goes to `compose_one(restyle=...)`, which has no cache directory to read or write, so a
    pinned paper cannot be cached under the shipped style's key. `fresh` is the control: the same
    ladder composed into a throwaway cache, so its sheets prove the shooter draws one paper twice.
    """
    engine_out = Path(out) / "shots" / slug_for(desks, pin, fresh, variant)
    engine_out.mkdir(parents=True, exist_ok=True)
    restyle = restyle if restyle is not None else (None if pin is None else pin_style(pin))
    common = {
        "corpus_dir": day.corpus_dir,
        "measured_dir": day.measured_dir,
        "desks": desks,
    }
    with counted(book._compose_at) as meter:
        if restyle is not None:
            result = compose_one(day.name, restyle=restyle, **common)
            hit = False
        elif fresh:
            scratch = Path(tempfile.mkdtemp(prefix="engine-ab-control-"))
            try:
                result = cached_compose(
                    day.name,
                    engine_sha=engine_key(),
                    style_hash=style_sha256(),
                    cache_dir=scratch,
                    **common,
                )
            finally:
                shutil.rmtree(scratch, ignore_errors=True)
            hit = False
        else:
            result = cached_compose(
                day.name,
                engine_sha=engine_key(),
                style_hash=style_sha256(),
                cache_dir=cache or DEFAULT_COMPOSE_CACHE,
                **common,
            )
            hit = bool(result.get("cache_hit"))
    write_bundle(engine_out / "bundles", result)
    plan = _frame_plan(result["bundle"], frame)
    (engine_out / f"plan-{frame}.json").write_text(json.dumps(plan, ensure_ascii=False) + "\n")
    return Engine(
        label=label,
        day=result["day"],
        desks=desks,
        pin=pin,
        plan=plan,
        composes=meter.composes,
        seconds=meter.seconds,
        peak_mb=meter.peak_mb,
        cache_hit=hit,
        fresh=fresh,
        out=engine_out,
        variant=variant,
    )


# --------------------------------------------------------------------------- the classifier


def shoot_engine(
    engine: Engine,
    *,
    pictures: Path,
    port: int = 0,
    root: Path = ROOT,
    pages: str = "",
    frame: str = "a4",
) -> Shot:
    """Draw every page of one engine through the reader; name any page whose picture is holed."""
    port = port or page_png.free_port()
    report = page_png.shoot(
        bundles=engine.out / "bundles",
        out=engine.out / frame,
        cache=Path(pictures),
        day=engine.day,
        frame=frame,
        pages=pages,
        port=port,
        missing=True,
    )
    if "error" in report:
        raise SystemExit(f"engine_ab: {engine.label}: {report['error']}")
    holed = []
    for page in report["pages"]:
        if page["broken"]:
            missing = page.get("missing") or [{}]
            name = missing[0].get("name") or missing[0].get("hash") or "?"
            holed.append((int(page["n"]), str(name)))
    return Shot(
        engine=engine, pages=report["pages"], holed=holed, uncached=int(report.get("uncached") or 0)
    )


@dataclass(frozen=True)
class Shot:
    """One engine's sheets: what was drawn, and the holed pages a reader would see empty."""

    engine: Engine
    pages: list[dict[str, Any]]
    holed: list[tuple[int, str]]
    uncached: int


def warm_pictures(
    engines: Sequence[Engine], *, pictures: Path, days: Sequence[str]
) -> dict[str, Any]:
    """Fill the picture cache for every engine's plans in **one** network run.

    `warm.mjs` reads one directory of `<anything>-<frame>.json`, so the engines' plan files are
    staged under names that keep them apart (`<slug>-<day>-a4.json`). The run states its own
    ceilings (600 items / 600 s, two attempts each, 15 s per item); every URL it could not reach
    is named by hash and cause, and a page missing one is reported holed by the shoot, never
    silently drawn empty.
    """
    stage = Path(tempfile.mkdtemp(prefix="engine-ab-warm-"))
    try:
        for engine in engines:
            for plan in (engine.out / "bundles").glob("*.json"):
                if plan.stem.endswith(("-a4", "-phone")):
                    shutil.copy(plan, stage / f"{engine.slug}-{plan.name}")
        before = _cache_bytes(pictures)
        # node is on PATH and the argv is a literal list this caller builds: the same shape
        # `reel.py warm` uses, and no shell.
        node = shutil.which("node") or "node"
        done = proc.run(
            [
                node,
                str(REEL / "warm.mjs"),
                "--bundles",
                str(stage),
                "--cache",
                str(pictures),
                "--days",
                ",".join(days),
            ],
        )
        manifest = pictures / "warm-manifest.json"
        stated = json.loads(manifest.read_text()) if manifest.is_file() else {}
        return {
            "urls": stated.get("urls", 0),
            "fetched": stated.get("fetched", 0),
            "reused": stated.get("reused", 0),
            "failures": stated.get("failures", []),
            "added_kb": round((_cache_bytes(pictures) - before) / 1024, 1),
            "seconds": stated.get("seconds", 0),
            "exit": done.code,
            "line": next(
                (one for one in done.stdout.splitlines() if one.startswith("picture cache:")), ""
            ),
        }
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def _cache_bytes(directory: Path) -> int:
    if not directory.is_dir():
        return 0
    return sum(one.stat().st_size for one in directory.iterdir() if one.is_file())
