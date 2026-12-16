"""One page of one night, always at this worktree's engine: `--day`, `--pages`, PNGs.

Every visual lane needs the same thing: "show me page N of night D, A4 and phone, as the reader
draws it, from the code in this worktree". The nightly export answered it in seven minutes and
shot contact sheets; two of its PNGs disagreed with the `day-*.json` beside them (CV1b's
sighting), and lanes crop pages out of reel sheets. This command composes one day with THIS
worktree's engine, writes the page plans the dev route draws, and saves each asked page at the
frame's own pixels through the real SvelteKit reader.

    uv run python scripts/page_png.py --day live-2026-11-16 --pages 9,10 --frames a4,phone
    uv run python scripts/page_png.py --day 2026-11-30 --pages 2 --no-cache --out /tmp/pg1

A day is a corpus name (`live-2026-11-16`, `live-2026-11-16-refetched-desks`) or a bare date that
resolves to exactly one file (`day-2026-11-30` in `corpus/measured` or `corpus/nightly`, the real
nights every lane uses). The compose is the reel's own (`compose_days.cached_compose`), so the
cache key is the one that binds the day, its measured overlay, the engine's stage keys and the
whole style sheet; `--no-cache` composes into a throwaway directory instead. Nothing is fetched:
the shooter serves every picture from the warm cache, and a picture that is not there is counted,
named and printed — an empty frame is never silent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REEL = ROOT / "scripts" / "edition_reel"
sys.path.insert(0, str(REEL))
sys.path.insert(0, str(ROOT / "backend"))

from compose_days import (  # noqa: E402
    DEFAULT_COMPOSE_CACHE,
    cached_compose,
    engine_key,
    style_sha256,
    write_bundle,
)

CORPUS = ROOT / "harness-local" / "corpus"
#: Where a day may live, in the order a bare name is looked for. `real` and `refetched` hold the
#: review station's days; `measured` and `nightly` hold the real nights the export writes.
DAY_DIRS = ("real", "refetched", "measured", "nightly")
#: The picture cache the offline router serves from, warmed by `make reel REEL_MODE=warm`.
PICTURE_CACHE = ROOT / "harness-local" / "cache" / "edition-reel-pictures"
DEFAULT_OUT = ROOT / "harness-local" / "evidence" / "page-render" / "latest"
PORT_SLOT = 4193


@dataclass(frozen=True)
class Day:
    """One corpus day: its name, the directory that holds it, and its measured overlay."""

    name: str
    corpus_dir: Path
    measured_dir: Path


def _day_file(directory: Path, name: str) -> Path | None:
    """`<directory>/<name>.json`, or the nightly shape `<directory>/day-<name>.json`."""
    for candidate in (directory / f"{name}.json", directory / f"day-{name}.json"):
        if candidate.is_file():
            return candidate
    return None


def resolve_day(asked: str, roots: tuple[Path, ...] = ()) -> Day:
    """The one day `asked` names, by corpus name or by a bare date that matches exactly one.

    A name is looked up in `DAY_DIRS` in order. A date (`2026-11-30`) matches `day-<date>` and
    `*-<date>*` in every directory; two matches is an error that lists them, never a guess.
    """
    bases = roots or tuple(CORPUS / part for part in DAY_DIRS)
    for directory in bases:
        found = _day_file(directory, asked)
        if found is not None:
            return Day(found.stem, directory, _measured_for(directory))
    hits: list[tuple[Path, str]] = []
    for directory in bases:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            if asked in path.stem:
                hits.append((directory, path.stem))
    if len(hits) == 1:
        directory, name = hits[0]
        return Day(name, directory, _measured_for(directory))
    if not hits:
        raise SystemExit(f"page_png: no day named {asked!r} in {', '.join(str(d) for d in bases)}")
    names = ", ".join(f"{name} ({directory.name})" for directory, name in hits)
    raise SystemExit(f"page_png: {asked!r} names {len(hits)} days: {names}. Name one exactly.")


def lend_pictures(day: Day, lends: list[str]) -> Day:
    """A throwaway copy of `day` where each `TARGET=DONOR` item wears its donor's picture (GAP-64).

    A form that wants a photograph cannot be seen on a night whose story has none. The loan copies
    the donor's picture facts and payload image onto the target, in a temporary corpus, so the
    engine reads a real, measured, warm-cached picture through its one path. The measured overlay
    is copied under the new name; nothing in the corpus moves.
    """
    import json as _json
    import shutil

    path = day.corpus_dir / f"{day.name}.json"
    bundle = _json.loads(path.read_text())
    items = {one["item_id"]: one for one in bundle["items"]}
    for lend in lends:
        target, _, donor = lend.partition("=")
        donor, _, from_day = donor.partition("@")
        pool = items
        if from_day:
            pool = {
                one["item_id"]: one
                for one in _json.loads(
                    resolve_day(from_day)
                    .corpus_dir.joinpath(f"{resolve_day(from_day).name}.json")
                    .read_text()
                )["items"]
            }
        if target not in items or donor not in pool:
            raise SystemExit(f"page_png: --lend {lend!r}: target and donor must be items")
        for key in ("picture_url", "picture_px", "picture_blocks"):
            items[target]["facts"][key] = pool[donor]["facts"].get(key)
        for key in ("image", "body"):
            if key in pool[donor]["payload"]:
                items[target]["payload"][key] = pool[donor]["payload"][key]
    name = f"{day.name}-lent"
    corpus = Path(tempfile.mkdtemp(prefix="page-png-lent-"))
    (corpus / f"{name}.json").write_text(_json.dumps(bundle))
    measured = corpus / "measured"
    measured.mkdir()
    from compose_days import measured_overlay

    # The loan wears the donor day's measurements when the day has none: a picture is measured by
    # its address, so the donor's overlay is the one that knows this picture.
    donors = [resolve_day(lend.partition("@")[2]) for lend in lends if "@" in lend]
    overlay = measured_overlay(day.measured_dir, day.name)
    if overlay is None and donors:
        overlay = measured_overlay(donors[0].measured_dir, donors[0].name)
    if overlay is not None:
        shutil.copy(overlay, measured / f"{name}.json")
    return Day(name, corpus, measured)


def _measured_for(directory: Path) -> Path:
    """The measured overlay beside a corpus directory, when the corpus grew one."""
    beside = directory.parent / "measured"
    return beside if beside.is_dir() else directory / "measured"


def miss_reason(day: Day, *, no_cache: bool, cache_dir: Path, engine_sha: str, style: str) -> str:
    """Why this run composed instead of reading the cache: the one axis a reader can act on.

    `cached_compose` tells us only hit or miss. The reason is readable from the key it computes:
    an absent entry is a changed input, and an entry that exists but lost a frame file is the one
    the composer repairs (`compose_days.py:144-148` is the intactness test).
    """
    if no_cache:
        return "--no-cache"
    from compose_days import file_sha256, input_key, measured_overlay

    overlay = measured_overlay(day.measured_dir, day.name)
    key = input_key(
        day=day.name,
        engine_sha=engine_sha,
        corpus_sha256=file_sha256(day.corpus_dir / f"{day.name}.json"),
        overlay_sha256=file_sha256(overlay) if overlay is not None else None,
        style_sha256_value=style,
        desks=True,
    )
    entry = cache_dir / key
    if not entry.is_dir():
        return "no entry (day, engine, style or measured inputs moved)"
    # The composer repairs an entry whose frame plans are not all on disk (`compose_days.py:144`),
    # so name the frame that is absent rather than calling the whole entry stale.
    missing = [
        frame["frame"]["frame_id"]
        for frame in json.loads((entry / f"{day.name}.json").read_text())["frames"]
        if frame["plan"] is not None
        and not (entry / f"{day.name}-{frame['frame']['frame_id']}.json").is_file()
    ]
    if not missing:
        return "entry present but unreadable (the composer recomposed it)"
    return f"incomplete entry ({', '.join(one or 'a frame' for one in missing)} plan absent)"


def free_port(start: int = PORT_SLOT) -> int:
    """The first port from `start` that nothing is listening on."""
    for port in range(start, start + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise SystemExit(f"page_png: no free port from {start}")


def section_pages(plan: dict[str, Any], asked: str) -> list[int]:
    """The page numbers a `--sections` list names, in page order.

    A page's own `section` is its form route (`lead`, `article`, `exhibit`, `watch_grid`,
    `more`, `end`, …); a continuation page prints none, so its desk is what matches. Naming a
    section a paper does not print is not an error — the caller sees the empty list.
    """
    wanted = {one.strip() for one in asked.split(",") if one.strip()}
    return [
        int(page["n"])
        for page in plan.get("pages") or ()
        if str(page.get("section") or "") in wanted or str(page.get("desk") or "") in wanted
    ]


def picture_names(bundle: dict[str, Any]) -> dict[str, str]:
    """Every picture's name on this day, by the hash of its address: alt, else its item.

    The shooter reports a picture that did not draw by the hash of the URL it asked for (no URL
    reaches a log). The plan knows which story that picture belongs to, so the report can name it.
    """
    names: dict[str, str] = {}
    for frame in bundle["frames"]:
        plan = frame.get("plan") or {}
        for page in plan.get("pages", []):
            for part in page["primitives"]:
                src = part.get("src")
                if not src:
                    continue
                name = part.get("alt") or part.get("picture_item_id") or part.get("item_id") or ""
                names.setdefault(hashlib.sha256(src.encode()).hexdigest()[:16], name)
    return names


def engine_sha() -> str:
    """The worktree's HEAD, for a line a person can read (the cache key is `engine_key`)."""
    result = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607 - git is on PATH
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or "unknown"


def shoot(
    *,
    bundles: Path,
    out: Path,
    cache: Path,
    day: str,
    frame: str,
    pages: str,
    port: int,
    missing: bool,
) -> dict[str, Any]:
    """Draw the asked pages through `page.mjs`; its one JSON line is the report."""
    command = [
        "node",
        str(REEL / "page.mjs"),
        "--bundles",
        str(bundles),
        "--out",
        str(out),
        "--cache",
        str(cache),
        "--tree",
        str(ROOT),
        "--day",
        day,
        "--frame",
        frame,
        "--port",
        str(port),
    ]
    if pages:
        command += ["--pages", pages]
    if missing:
        command += ["--allow-missing-pictures"]
    done = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    line = next((one for one in reversed(done.stdout.splitlines()) if one.startswith("{")), "")
    if not line:
        raise SystemExit(f"page_png: page.mjs printed no report\n{done.stderr[-2000:]}")
    return json.loads(line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", required=True, help="a corpus day name, or a bare date")
    parser.add_argument("--pages", default="", help="page numbers, comma separated (default: all)")
    parser.add_argument(
        "--sections",
        default="",
        help=(
            "plan sections, comma separated (`lead,article,exhibit`, default: every page); a "
            "page's own `section`, else its desk, is what matches"
        ),
    )
    parser.add_argument(
        "--lend",
        action="append",
        default=[],
        metavar="TARGET=DONOR",
        help="item ids (donor ID@DAY): the target wears the donor's picture, in a throwaway copy",
    )
    parser.add_argument("--frames", default="a4,phone", help="frames to draw (default a4,phone)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output directory")
    parser.add_argument(
        "--no-cache", action="store_true", help="compose again, never read the cache"
    )
    parser.add_argument("--cache", default=str(PICTURE_CACHE), help="the warmed picture cache")
    parser.add_argument("--port", type=int, default=0, help="dev server port (default: first free)")
    parser.add_argument(
        "--allow-missing-pictures",
        action="store_true",
        help="exit 0 when a picture is not in the warm cache (it is still counted and named)",
    )
    args = parser.parse_args(argv)

    started = time.perf_counter()
    day = resolve_day(args.day)
    if args.lend:
        day = lend_pictures(day, args.lend)
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    engine = engine_key()
    style = style_sha256()
    print(f"day     {day.name} ({day.corpus_dir.name}/{day.name}.json)")
    print(f"engine  {engine_sha()} style {style[:12]} engine-key {engine[:12]}")

    scratch = (
        Path(tempfile.mkdtemp(prefix="page-png-cache-")) if args.no_cache else DEFAULT_COMPOSE_CACHE
    )
    try:
        result = cached_compose(
            day.name,
            corpus_dir=day.corpus_dir,
            measured_dir=day.measured_dir,
            engine_sha=engine,
            style_hash=style,
            cache_dir=scratch,
            desks=True,
            # The warm directory the shooter serves from: a picture it holds no file for is absent
            # material, and the page re-negotiates rather than printing a frame nobody can fill
            # (ADR-0121 am.01). The count below still names every one of them.
            picture_cache=Path(args.cache).expanduser().resolve(),
        )
    finally:
        if args.no_cache:
            shutil.rmtree(scratch, ignore_errors=True)
    why = miss_reason(
        day,
        no_cache=args.no_cache,
        cache_dir=DEFAULT_COMPOSE_CACHE,
        engine_sha=engine,
        style=style,
    )
    verdict = "hit" if result["cache_hit"] else f"miss ({why})"
    print(f"cache   {verdict}  key {result['input_key'][:12]}")

    bundles = out / "bundles"
    write_bundle(bundles, result)
    plan_out = out / "plan.json"
    plan_out.write_text(json.dumps(result["bundle"], ensure_ascii=False, indent=1) + "\n")
    print(f"plan    {plan_out}")

    port = args.port or free_port()
    names = picture_names(result["bundle"])
    selected = {
        frame["frame"]["frame_id"]: section_pages(frame.get("plan") or {}, args.sections)
        for frame in result["bundle"]["frames"]
    }
    failures = 0
    for frame in [one.strip() for one in args.frames.split(",") if one.strip()]:
        pages = args.pages
        if args.sections:
            picked = selected.get(frame) or []
            if not picked:
                print(f"{frame:6}  no page in section(s) {args.sections}")
                continue
            pages = ",".join(str(one) for one in picked)
            print(f"{frame:6}  sections {args.sections} -> pages {pages}")
        shot = shoot(
            bundles=bundles,
            out=out / frame,
            cache=Path(args.cache).expanduser().resolve(),
            day=day.name,
            frame=frame,
            pages=pages,
            port=port,
            missing=args.allow_missing_pictures,
        )
        if "error" in shot:
            print(f"{frame:6}  ERROR {shot['error']}")
            failures += 1
            continue
        for page in shot["pages"]:
            print(
                f"{frame:6}  page {page['n']:>2}  {page['path']}"
                f"  pictures {page['printed']}/{page['pictures']} drawn"
                f"  broken {page['broken']}"
            )
            for missing in page["missing"]:
                # A picture that did not draw is named, never left as a silent empty frame.
                name = missing["name"] or names.get(missing["hash"]) or "(no name)"
                print(f"        missing picture {name}  {missing['hash']}")
        # A page's own pictures are the authority: `broken` is a frame the reader would see
        # empty, and it fails the run unless the caller tolerates it (the reel's own flag).
        broken = sum(page["broken"] for page in shot["pages"])
        failures += 0 if args.allow_missing_pictures else broken
        if shot.get("uncached"):
            print(
                f"{frame:6}  {shot['uncached']} uncached picture request(s) this run"
                " (pages this command did not shoot)"
            )
    print(f"done    {time.perf_counter() - started:.1f}s -> {out}")
    if failures:
        print(
            "        a picture is not in the warm cache: "
            f"uv run python scripts/edition_reel/reel.py warm --corpus {day.corpus_dir} "
            f"--days {day.name}"
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
