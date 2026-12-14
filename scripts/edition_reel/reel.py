"""The edition reel: ten real days, composed by the tree under test, on one index page.

Two tiers. `warm` is the explicit network command that fills a picture cache. `run` is
offline: it composes (or reuses) bundles, shoots two sheets per day from the cache, diffs
the plan against the previous reel, and writes the index. No product file is changed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "backend"))

from compose_days import (  # noqa: E402
    DEFAULT_COMPOSE_CACHE,
    cached_compose,
    engine_key,
    file_sha256,
    input_key,
    style_sha256,
    write_bundle,
)
from index import build_index, write_index  # noqa: E402
from plan_diff import day_signature, diff_signatures, pixel_highlight  # noqa: E402
from routes_fired import routes_report  # noqa: E402
from verdict_server import serve  # noqa: E402

DEFAULT_OUT = REPO / "harness-local" / "evidence" / "edition-reel" / "latest"
DEFAULT_CORPUS = REPO / "harness-local" / "corpus" / "real"
DEFAULT_MEASURED = REPO / "harness-local" / "corpus" / "measured"
DEFAULT_CACHE = REPO / "harness-local" / "cache" / "edition-reel-pictures"
DEFAULT_LEDGER = REPO / "harness-local" / "agent-workflow" / "evidence" / "taste-ledger"
FRAMES = ("a4", "phone")


def git_sha() -> str:
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True)
    return result.stdout.strip() or "unknown"


def read_json(path: Path, fallback: Any) -> Any:
    return json.loads(path.read_text()) if path.is_file() else fallback


def corpus_days(corpus: Path, chosen: list[str] | None) -> list[str]:
    if not corpus.is_dir():
        raise FileNotFoundError(
            f"no real corpus at {corpus}; link harness-local/corpus into the tree"
        )
    # Only `day-*.json` are editions; `export-status.json` is a manifest of fetches.
    days = [path.stem for path in corpus.glob("day-*.json")]
    if chosen is not None:
        # A person types the date (`2026-11-30`), the file is `day-2026-11-30.json`, and the corpus
        # name (`live-2026-11-16`) is what the docstrings show. Accept both spellings rather than
        # refusing the one every other tool takes -- the third lane to lose a cycle to a named
        # interface that cannot succeed as named.
        by_name = {name.removeprefix("day-"): name for name in days} | {name: name for name in days}
        wanted = [by_name[name] for name in chosen if name in by_name]
        missing = sorted(set(chosen) - set(by_name))
        if missing:
            near = ", ".join(sorted(by_name)[:6])
            raise FileNotFoundError(
                f"no corpus day(s): {', '.join(missing)} -- {len(days)} day(s) here, e.g. {near}"
            )
        days = [day for day in days if day in wanted]
    if not days:
        # A command that warmed nothing must not exit 0 and say it warmed nothing (G41): the
        # real nights live in `corpus/measured`, and a folder with no `day-*.json` is one the
        # caller named, never a night with no paper.
        raise FileNotFoundError(
            f"no day-*.json in {corpus}: the real nights live in {DEFAULT_MEASURED} (pass"
            " --corpus, or leave it out and `warm` reads them there)"
        )
    return sorted(days, reverse=True)


def reuse_or_compose(
    days: list[str],
    *,
    out: Path,
    previous: Path,
    corpus: Path,
    measured: Path,
    engine_key: str,
    style_hash: str,
    workers: int,
    cache_dir: Path = DEFAULT_COMPOSE_CACHE,
    picture_cache: Path | None = None,
    strict: bool = True,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], float]:
    """Skip only days with an unchanged input/engine/style key and intact bundle files.

    Misses go through the shared compose cache, so two lanes with the same engine compose
    one bundle between them. `engine_key` hashes files, not the git commit.
    """
    state = read_json(previous / "STATE.json", {})
    before = state.get("days", {}) if isinstance(state, dict) else {}
    results: dict[str, dict[str, Any]] = {}
    reused: dict[str, dict[str, Any]] = {}
    same_dir = previous.resolve() == out.resolve()
    pending = []
    for day in days:
        corpus_sha = file_sha256(corpus / f"{day}.json")
        overlay = measured / f"{day}.json"
        overlay_sha = file_sha256(overlay) if overlay.is_file() else None
        key = input_key(
            day=day,
            engine_sha=engine_key,
            corpus_sha256=corpus_sha,
            overlay_sha256=overlay_sha,
            style_sha256_value=style_hash,
            desks=True,
        )
        old = before.get(day, {})
        intact = all((previous / f"{day}-{frame}.json").is_file() for frame in FRAMES)
        if old.get("input_key") == key and intact:
            if not same_dir:
                for name in [f"{day}.json", *(f"{day}-{frame}.json" for frame in FRAMES)]:
                    shutil.copy2(previous / name, out / name)
            bundle = json.loads((out / f"{day}.json").read_text())
            results[day] = {
                "day": day,
                "bundle": bundle,
                "corpus_sha256": corpus_sha,
                "overlay_sha256": overlay_sha,
                "timings": old.get("timings", {}),
                "pages": old.get("pages", {}),
                "input_key": key,
                "bundle_sha256": file_sha256(out / f"{day}.json"),
            }
            reused[day] = {"input_key": key, "reused": True}
        else:
            pending.append(day)
    started = time.perf_counter()
    if pending:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(
                    cached_compose,
                    day,
                    corpus_dir=corpus,
                    measured_dir=measured,
                    engine_sha=engine_key,
                    style_hash=style_hash,
                    cache_dir=cache_dir,
                    picture_cache=picture_cache,
                ): day
                for day in pending
            }
            for future in futures:
                result = future.result()
                write_bundle(out, result)
                results[result["day"]] = result
                if result["cache_hit"]:
                    reused[result["day"]] = {"input_key": result["input_key"], "reused": True}
    return results, reused, time.perf_counter() - started


def signatures_of(results: dict[str, dict[str, Any]], engine_sha: str) -> dict[str, Any]:
    return {
        day: {
            frame: day_signature(
                result["bundle"],
                frame,
                engine_sha=engine_sha,
                corpus_sha=result["corpus_sha256"],
                overlay_sha=result["overlay_sha256"],
                corpus_sha256=result["corpus_sha256"],
            )
            for frame in FRAMES
        }
        for day, result in results.items()
    }


def diff_reels(
    *, days: list[str], signatures: dict[str, Any], previous: Path, out: Path
) -> list[dict[str, Any]]:
    old_signatures = read_json(previous / "signatures.json", {})
    old_shoot = {
        (entry["day"], entry["frame"]): entry
        for entry in read_json(previous / "shoot-manifest.json", [])
    }
    rows: list[dict[str, Any]] = []
    for day in days:
        for frame in FRAMES:
            before = old_signatures.get(day, {}).get(frame) if old_signatures else None
            rows.extend(diff_signatures(before, signatures[day][frame]))
    for entry in read_json(out / "shoot-manifest.json", []):
        old_entry = old_shoot.get((entry["day"], entry["frame"]), {})
        previous_sha = old_entry.get("pixel_sha256") or old_entry.get("png_sha256")
        highlight = pixel_highlight(
            previous_sha,
            entry.get("pixel_sha256") or entry.get("png_sha256", ""),
            day=entry["day"],
            frame=entry["frame"],
        )
        if highlight is not None:
            rows.append(highlight)
    return rows


def free_port(port: int) -> int:
    for candidate in range(port, port + 40):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", candidate))
                return candidate
            except OSError:
                continue
    raise OSError(f"no free port from {port}")


def run(args: argparse.Namespace) -> None:
    started = time.perf_counter()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    previous = Path(args.previous or args.out).resolve()
    corpus = corpus_of(args)
    measured = Path(args.measured).resolve()
    engine = git_sha()
    style_hash = style_sha256()
    days = corpus_days(corpus, args.days.split(",") if args.days else None)
    results, reused, compose_seconds = reuse_or_compose(
        days,
        out=out,
        previous=previous,
        corpus=corpus,
        measured=measured,
        engine_key=engine_key(),
        style_hash=style_hash,
        workers=args.workers,
        # The shooter's own warm picture directory: the one place that knows which files this run
        # can serve, so the plan never prints a frame the reader cannot fill (ADR-0121 am.01).
        picture_cache=Path(args.cache).resolve(),
        strict=getattr(args, "strict", True),
    )
    if not days:
        raise ValueError("no days to reel")
    port = free_port(int(os.environ.get("PREVIEW_PORT", args.port)))
    shoot_started = time.perf_counter()
    command = [
        "node",
        str(HERE / "shoot.mjs"),
        "--bundles",
        str(out),
        "--out",
        str(out),
        "--cache",
        str(Path(args.cache).resolve()),
        "--tree",
        str(REPO),
        "--days",
        ",".join(days),
        "--frames",
        ",".join(FRAMES),
        "--port",
        str(port),
    ]
    if args.allow_missing_pictures:
        command.append("--allow-missing-pictures")
    subprocess.run(command, check=True)
    shoot_seconds = time.perf_counter() - shoot_started
    # Hash decoded pixels, not PNG metadata: a changed compression of the same pixels
    # is not a visual change.
    from PIL import Image

    manifest_path = out / "shoot-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for entry in manifest:
        # A frame that refused to compose has no sheet to hash. Its refusal is
        # already in the manifest and the index; do not invent a pixel for it.
        image_path = out / f"{entry['day']}-{entry['frame']}.png"
        if not image_path.is_file():
            continue
        image = Image.open(image_path).convert("RGB")
        entry["pixel_sha256"] = hashlib.sha256(image.tobytes()).hexdigest()
        entry["pixel_size"] = list(image.size)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

    previous_state = read_json(previous / "STATE.json", {})
    previous_provenance = read_json(previous / "provenance.json", {})
    cold_compose = (
        compose_seconds
        if len(reused) < len(days)
        else float(
            previous_state.get(
                "cold_compose_seconds",
                previous_provenance.get("compose_seconds", compose_seconds),
            )
        )
    )
    signatures = signatures_of(results, engine)
    route_reports = {
        day: {frame: routes_report(results[day]["bundle"], frame) for frame in FRAMES}
        for day in days
    }
    (out / "routes-fired.json").write_text(
        json.dumps(route_reports, indent=2, ensure_ascii=False) + "\n"
    )
    rows = diff_reels(days=days, signatures=signatures, previous=previous, out=out)
    (out / "signatures.json").write_text(
        json.dumps(signatures, indent=2, ensure_ascii=False) + "\n"
    )
    (out / "diff.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    )
    codes = read_json(Path(args.ledger) / "CODES.json", {"taste": {}, "uncertainty": {}})
    provenance = {
        "schema": "tdt.edition-reel.provenance.v1",
        "reel_id": args.id,
        "review_date": datetime.now(UTC).date().isoformat(),
        "engine_sha": engine,
        "style_sha256": style_hash,
        "days": days,
        "corpus_sha256": {day: results[day]["corpus_sha256"] for day in days},
        "overlay_sha256": {day: results[day]["overlay_sha256"] for day in days},
        "bundle_sha256": {day: results[day]["bundle_sha256"] for day in days},
        "day_timings": {day: results[day]["timings"] for day in days},
        "pages": {day: results[day]["pages"] for day in days},
        "compose_seconds": round(compose_seconds, 1),
        "cold_compose_seconds": round(cold_compose, 1),
        "shoot_seconds": round(shoot_seconds, 1),
        "wall_seconds": round(time.perf_counter() - started, 1),
        "days_reused": len(reused),
        "days_composed": len(days) - len(reused),
        "workers": args.workers,
        "offline": True,
        "allow_missing_pictures": args.allow_missing_pictures,
        "git_dirty_count": len(
            subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=no"],
                cwd=REPO,
                capture_output=True,
                text=True,
            ).stdout.splitlines()
        ),
    }
    (out / "provenance.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n"
    )
    write_index(
        out,
        build_index(
            days=[
                {
                    "day": day,
                    "date": results[day]["bundle"]["date"],
                    "pages": results[day]["pages"],
                    "timings": results[day]["timings"],
                    "scenario_label": (results[day]["bundle"].get("scenario") or {}).get("name"),
                    "shot_frames": [
                        entry["frame"]
                        for entry in manifest
                        if entry["day"] == day and entry.get("pages", 0) > 0
                    ],
                    "refusals": {
                        frame["frame"]["frame_id"]: frame.get("refusal")
                        for frame in results[day]["bundle"]["frames"]
                        if frame.get("refusal")
                    },
                }
                for day in days
            ],
            diff_rows=rows,
            provenance=provenance,
            codes=codes,
            routes=route_reports,
        ),
    )
    state = {
        "schema": "tdt.edition-reel.state.v1",
        "cold_compose_seconds": round(cold_compose, 1),
        "days": {
            day: {
                "input_key": results[day]["input_key"],
                "bundle_sha256": results[day]["bundle_sha256"],
                "timings": results[day]["timings"],
                "pages": results[day]["pages"],
            }
            for day in days
        },
    }
    (out / "STATE.json").write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    print(
        f"reel {args.id}: {len(days)} days ({len(reused)} reused), "
        + f"compose {compose_seconds:.1f}s, shoot {shoot_seconds:.1f}s, "
        + f"wall {provenance['wall_seconds']}s -> {out / 'index.html'}"
    )


def warm(args: argparse.Namespace) -> None:
    """The only network tier: fill the picture cache from this tree's bundles."""
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    corpus = corpus_of(args)
    measured = Path(args.measured).resolve()
    days = corpus_days(corpus, args.days.split(",") if args.days else None)
    _, reused, compose_seconds = reuse_or_compose(
        days,
        out=out,
        previous=Path(args.previous or args.out).resolve(),
        corpus=corpus,
        measured=measured,
        engine_key=engine_key(),
        style_hash=style_sha256(),
        workers=args.workers,
        picture_cache=Path(args.cache).resolve(),
        strict=getattr(args, "strict", True),
    )
    cache = Path(args.cache).resolve()
    subprocess.run(
        [
            "node",
            str(HERE / "warm.mjs"),
            "--bundles",
            str(out),
            "--days",
            ",".join(days),
            "--cache",
            str(cache),
        ],
        check=True,
    )
    print(
        f"warmed {len(days)} days from {corpus} ({len(reused)} bundles reused), "
        + f"compose {compose_seconds:.1f}s -> {cache}"
    )


def parser() -> argparse.ArgumentParser:
    """The command line: `run`, `warm` and `serve` over the same common arguments.

    `warm` defaults `--corpus` to the measured corpus, because the real nights live there
    (G41); a folder with no `day-*.json` fails loudly in `corpus_days` instead of warming
    nothing and exiting 0.
    """
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--out", default=str(DEFAULT_OUT))
    common.add_argument("--previous", default=None)
    common.add_argument(
        "--corpus",
        default=None,
        help="the corpus a command reads: `run` reads corpus/real, `warm` corpus/measured",
    )
    common.add_argument("--measured", default=str(DEFAULT_MEASURED))
    common.add_argument("--cache", default=str(DEFAULT_CACHE))
    common.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    common.add_argument("--days", default=None, help="comma list; default every real day")
    common.add_argument("--workers", type=int, default=3)
    common.add_argument("--port", default="4193")
    common.add_argument("--id", default=f"reel-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}")
    common.add_argument("--allow-missing-pictures", action="store_true")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "warm", "serve"):
        commands.add_parser(name, parents=[common])
    return parser


def corpus_of(args: argparse.Namespace) -> Path:
    """The corpus a command reads: the flag, else the one its own command names.

    `warm` is the network tier for the real nights, and those live in `corpus/measured` (G41);
    `run` composes the review station's days, which live in `corpus/real`. One resolver, so the
    default is stated where the command is, not in a shared flag.
    """
    chosen = args.corpus or (DEFAULT_MEASURED if args.command == "warm" else DEFAULT_CORPUS)
    return Path(chosen).resolve()


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    if args.command == "run":
        run(args)
    elif args.command == "warm":
        warm(args)
    else:
        serve(
            Path(args.out).resolve(),
            Path(args.ledger).resolve(),
            REPO,
            free_port(int(os.environ.get("PREVIEW_PORT", args.port))),
        )


if __name__ == "__main__":
    main()
