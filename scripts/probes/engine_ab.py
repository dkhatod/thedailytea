"""The command: compose one corpus day two ways, shoot every page of both, and name the difference.

This is the instrument a composition lane reuses. The same machine answers four different
questions, and every answer is pages rather than a number:

    # the pin: the ladder's own step (learned) vs a step it did not choose
    uv run python scripts/probes/engine_ab.py --day live-2026-11-16 --also-desk-free --pin 1

    # any style parameter as data, paired against the shipped ladder
    uv run python scripts/probes/engine_ab.py --day day-2026-11-30 \
        --restyle 'fit.scale_steps=[-0.5]'

    # an identity claim, as a test: red if any compared page moves
    uv run python scripts/probes/engine_ab.py --day live-2026-11-16 --expect identical

    # twenty pages of a night that is not in the corpus's `real/` (a bare date resolves)
    uv run python scripts/probes/engine_ab.py --day day-2026-11-30 --pages 1,2,3 --out /tmp/ab

Every engine is a **composition of the same day**, so no pair ever compares two papers: the desks
axis and the pin axis are held fixed within a pair, and the label states both. Two papers of one
corpus day are in play and that is itself the finding — with desks honoured `live-2026-11-16` is
30 pages at step -0.5; desk-free it is 42 pages at step +1, under the same day name.

Exit code: 1 when a picture is missing from the warm cache (the page is named and stays holed),
and 1 when the claim `--expect` asked for fails. `--expect control` is the default, because
"0 pages differ" means nothing until the same paper has been drawn identically twice.

Composition and shooting: `engine_ab_compose.py`. What changed: `engine_ab_index.py`. The page a
reviewer reads: `engine_ab_page.py` and its template. Nothing here is imported by the app, and no
product file, default or style row is touched.

    make engine-ab AB_DAY=live-2026-11-16 ARGS="--also-desk-free --pin 1"
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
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
from engine_ab_compose import (  # noqa: E402  # pyrefly: ignore[missing-import]
    DEFAULT_COMPOSE_CACHE,
    PICTURES,
    Engine,
    compose_engine,
    engine_key,
    restyle_style,
    shoot_engine,
    style_sha256,
    warm_pictures,
)
from engine_ab_index import (  # noqa: E402  # pyrefly: ignore[missing-import]
    Control,
    PageChange,
    Pair,
    Verdict,
    control_of,
    costs,
    day_class,
    pairs_for,
    pixel_findings,
    verdict,
)
from engine_ab_page import index_html  # noqa: E402  # pyrefly: ignore[missing-import]
from engine_ab_space import Space  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

from app.curated.styles import load_style  # noqa: E402

#: Where an evidence run writes: one path, stated once, resolved against the tree that reads it.
EVIDENCE = Path("harness-local") / "agent-workflow" / "evidence" / "engine-ab"


def _worktrees(start: Path) -> list[Path]:
    """Every checkout that shares `start`'s git directory, the primary one first.

    `git worktree list` is the only thing that knows this: the repository's common dir may live
    outside every checkout (`tea-pgstack` borrows `thedailytea/.git`), so a `.git` path is not a
    tree path, and `--show-toplevel` names the worktree you are standing in, which is the one place
    an owner does not look.
    """
    try:
        asked = proc.run(["git", "-C", str(start), "worktree", "list", "--porcelain"])
    except OSError:
        return []
    if asked.code != 0:
        return []
    return [
        Path(line.removeprefix("worktree "))
        for line in asked.stdout.splitlines()
        if line.startswith("worktree ")
    ]


def shared_root(start: Path = ROOT) -> Path:
    """The checkout whose `harness-local/` a reader looks in: never a worktree's private copy.

    A linked worktree gets its own `harness-local/`, gitignored and invisible to the owner, so
    composing from one used to write a fresh index and fifteen megabytes of sheets where nobody
    looks. The tree that answers is this one when it already holds the instrument's evidence,
    otherwise the checkout that holds it (the one the last run wrote), otherwise the repository's
    primary checkout. A directory outside a repository keeps `start`, and `--out` overrides.
    """
    trees = _worktrees(start)
    here = start / EVIDENCE
    if here.is_dir():
        return start
    holding = [tree for tree in trees if (tree / EVIDENCE).is_dir()]
    if holding:
        # The copy the last run wrote is the copy the owner is reading; a stale twin loses.
        return max(holding, key=lambda tree: (tree / EVIDENCE).stat().st_mtime)
    return trees[0] if trees else start


DEFAULT_OUT = shared_root() / EVIDENCE


# --------------------------------------------------------------------------- the run


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", default="", help="a corpus day name, or a bare date")
    parser.add_argument(
        "--pin",
        type=float,
        default=None,
        help="the guessed (cold) step; default: the step the other day class chose",
    )
    parser.add_argument(
        "--also-desk-free",
        action="store_true",
        help="repeat the ladder and the pin without desks (the brief's 30 of 42)",
    )
    parser.add_argument(
        "--restyle",
        action="append",
        default=[],
        metavar="PATH=JSON",
        help=(
            "one more composition with a style parameter changed, e.g. "
            "--restyle 'fit.scale_steps=[-0.5]' (repeatable; paired against the desked ladder)"
        ),
    )
    parser.add_argument(
        "--match",
        choices=("identity", "exact"),
        default="identity",
        help=(
            "page matching: identity (default) pairs by role, desk, section, feature or "
            "blocks and ordinal so page-number shifts stay diagnostic; exact pairs by page number"
        ),
    )
    parser.add_argument(
        "--expect",
        choices=("control", "identical", "none"),
        default="control",
        help=(
            "the claim this run tests: `control` (the default) the same paper shot twice is "
            "byte-identical, `identical` every pair has no changed page (a lane's "
            "identity-safety claim), `none` no verdict (an evidence run)"
        ),
    )
    parser.add_argument("--pages", default="", help="page numbers to draw (default: every page)")
    parser.add_argument("--frames", default="a4", help="the one frame to draw (default a4)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="the evidence directory")
    parser.add_argument(
        "--render-only",
        action="store_true",
        help=(
            "re-render index.html and README.md from costs.json and changes.json beside --out; "
            "composes nothing, so the ruling row can be rebuilt from the data it was made from"
        ),
    )
    parser.add_argument("--cache", default=str(PICTURES), help="the warmed picture cache")
    parser.add_argument(
        "--compose-cache",
        default=str(DEFAULT_COMPOSE_CACHE),
        help="the shipped compose cache the ladder run may read",
    )
    parser.add_argument(
        "--no-warm-pictures",
        action="store_true",
        help="never fetch a missing picture; say which pages stay holed",
    )
    parser.add_argument(
        "--allow-missing-pictures",
        action="store_true",
        help="exit 0 even when a page's picture did not draw (it is still named)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    out = Path(args.out).expanduser().resolve()
    if args.render_only:
        return render_saved(out)
    if not args.day:
        raise SystemExit("engine_ab: --day is required unless --render-only is given")
    (out / "shots").mkdir(parents=True, exist_ok=True)
    frames = [one.strip() for one in args.frames.split(",") if one.strip()]
    if len(frames) != 1:
        raise SystemExit(
            "engine_ab: name one frame per run (--frames a4, or phone). Two frames in one run "
            "would pair pages of two different papers."
        )
    frame = frames[0]
    styles = _restyles(args.restyle)
    day = page_png.resolve_day(args.day)
    engine_sha, style = engine_key(), style_sha256()
    print(f"day     {day.name} ({day.corpus_dir.name}/{day.name}.json)")
    print(f"engine  {engine_sha[:12]} style {style[:12]}")

    engines: list[Engine] = []
    desked = compose_engine(
        day,
        label="A · desks · ladder",
        desks=True,
        pin=None,
        out=out,
        cache=Path(args.compose_cache),
        frame=frame,
    )
    engines.append(desked)
    _announce(desked)
    free = None
    if args.also_desk_free:
        free = compose_engine(
            day,
            label="A · desk-free · ladder",
            desks=False,
            pin=None,
            out=out,
            cache=Path(args.compose_cache),
            frame=frame,
        )
        engines.append(free)
        _announce(free)

    # The pin at the step the ladder chose (learned, never typed) and at a step it did not
    # choose: for one day class the other class's step, which is exactly the guess a lane makes.
    wrong = args.pin
    if wrong is None:
        wrong = free.step if free is not None else _other_step(desked.step)
    wanted: list[tuple[Engine, float, str]] = []
    if free is not None:
        wanted += [(free, free.step, "B · desk-free"), (free, desked.step, "C · desk-free")]
    wanted += [(desked, desked.step, "B · desks"), (desked, wrong, "C · desks")]
    for ladder, pin, prefix in wanted:
        already = next(
            (one for one in engines if (one.desks, one.pin) == (ladder.desks, pin)), None
        )
        if already is not None:
            print(f"pin     {prefix} pin {pin:+g} already composed as {already.label}")
            continue
        engine = compose_engine(
            day, label=f"{prefix} · pin {pin:+g}", desks=ladder.desks, pin=pin, out=out, frame=frame
        )
        engines.append(engine)
        _announce(engine)

    # Any style parameter as data: the same A/B with the change in the style rows instead of the
    # ladder. This is what makes the command an instrument rather than a pin demonstration.
    for path, value in styles:
        variant = f"{path}={json.dumps(value, separators=(',', ':'))}"
        engine = compose_engine(
            day,
            label=f"R · {variant}",
            desks=True,
            pin=None,
            out=out,
            frame=frame,
            restyle=restyle_style(path, value),
            variant=variant,
        )
        engines.append(engine)
        _announce(engine)

    # One control per day class: the same ladder composed again into a throwaway cache. It is the
    # proof that the shooter draws one paper twice, and the only honest measure of what the ladder
    # costs when it is not a cache hit — a pin's saving may not be divided by 0 compositions.
    controls: list[Control] = []
    for ladder in (one for one in (desked, free) if one is not None):
        fresh = compose_engine(
            day,
            label=f"A · shot twice{'' if ladder.desks else ' (desk-free)'}",
            desks=ladder.desks,
            pin=None,
            out=out,
            fresh=True,
            frame=frame,
        )
        engines.append(fresh)
        _announce(fresh)

    pictures: dict[str, Any] = {}
    if not args.no_warm_pictures:
        pictures = warm_pictures(engines, pictures=Path(args.cache), days=[day.name])
        print(f"pictures {pictures.get('line', 'no report')}")

    holed: list[tuple[str, int, str]] = []
    drawn: dict[str, set[int]] = {}
    for engine in engines:
        shot = shoot_engine(engine, pictures=Path(args.cache), pages=args.pages, frame=frame)
        drawn[engine.slug] = {int(page["n"]) for page in shot.pages}
        holed.extend((engine.label, n, name) for n, name in shot.holed)
        print(f"shot    {engine.label:28} {len(shot.pages):>3} pages, {len(shot.holed)} holed")

    # A partial run (`--pages`) reviews those pages and says so: a row whose sheet was never
    # drawn would be a broken image, and a count over undrawn pages would be a guess.
    only = set().union(*drawn.values()) if drawn else set()
    for ladder in (one for one in (desked, free) if one is not None):
        second = next(one for one in engines if one.fresh and one.desks == ladder.desks)
        controls.append(
            control_of(
                ladder,
                second,
                frame=frame,
                pages=sorted(drawn[ladder.slug] & drawn[second.slug]),
            )
        )
    pairs = pairs_for(engines, desked, free, only=only, match=args.match)
    claim = verdict(pairs, controls, args.expect)
    picture_findings = pixel_findings(pairs, frame)
    notes = [
        "The pin is not landed: no product default, style row or reader path changed.",
        "A page's kind is read from the plan, not from the PNG. The PNG pair for a page marked "
        "identical is the reader's own check on that claim.",
        "The two day classes are never compared with each other: they are two different papers, "
        "and each pair below holds the day class fixed.",
    ]
    if args.match == "identity":
        notes.append(
            "Pages pair by editorial identity (role, desk, section, feature or blocks, ordinal); "
            "a page-number shift is a moved diagnostic, not a changed page."
        )
    if len(only) < len(desked.pages):
        notes.append(
            f"This run drew {len(only)} of {len(desked.pages)} pages (--pages); every count on "
            "this page is of the pages it drew, not of the paper."
        )
    for one in controls:
        if one.differing:
            notes.append(
                f"The {day_class(one.first)} control FAILED: the same paper drew differently on "
                f"pages {one.differing}. No row for that day class can be trusted."
            )
    (out / "costs.json").write_text(json.dumps(costs(engines, pictures), indent=1) + "\n")
    (out / "changes.json").write_text(
        json.dumps(
            {
                "schema": "tdt.engine-ab.changes.v2",
                "frame": frame,
                "match": args.match,
                "claim": {"code": claim.code, "line": claim.line},
                "notes": notes,
                "pairs": [
                    {
                        "title": pair.title,
                        "a": pair.a.slug,
                        "b": pair.b.slug,
                        "pages_differ": pair.pages_differ,
                        "space": pair.space,
                        "counts": pair.counts,
                        "rows": [
                            {
                                "n": one.n,
                                "kind": one.kind,
                                "text": one.text,
                                "a_n": one.a_n,
                                "b_n": one.b_n,
                                "identity": one.identity,
                                "a_space": one.space[0].record() if one.space[0] else None,
                                "b_space": one.space[1].record() if one.space[1] else None,
                            }
                            for one in pair.changes
                        ],
                    }
                    for pair in pairs
                ],
                "pixel_changed": picture_findings,
                "controls": [
                    {
                        "day_class": day_class(one.first),
                        "identical": one.identical,
                        "differing": one.differing,
                        "compared": one.compared,
                    }
                    for one in controls
                ],
            },
            indent=1,
        )
        + "\n"
    )
    (out / "index.html").write_text(
        index_html(
            engines=engines,
            pairs=pairs,
            costs=costs(engines, pictures),
            notes=notes,
            claimed=claim,
            frame=frame,
            controls=controls,
        )
    )
    (out / "README.md").write_text(_readme(engines, pairs, controls, pictures))
    print(f"index   {out / 'index.html'}")
    print(f"claim   {claim.line}")
    for one in controls:
        print(
            f"control {'byte-identical' if one.identical else 'DIFFERENT'} "
            f"({day_class(one.first)}) on {one.compared} pages"
        )
    for label, n, name in holed:
        print(f"holed   {label} page {n}: picture {name} is not in the warm cache")
    if holed and not args.allow_missing_pictures:
        return 1
    return claim.code


def _announce(engine: Engine) -> None:
    """One line per engine, so a reader of the log sees the day's two papers as they are built."""
    print(
        f"done    {engine.label:28} {len(engine.pages):>3}p step {engine.step:+g} "
        f"{engine.composes:>4} composes {engine.seconds:>6.1f}s peak {engine.peak_mb:.0f} MB"
        f"{'  (cache hit)' if engine.cache_hit else ''}"
    )


def _restyles(asked: Sequence[str]) -> list[tuple[str, Any]]:
    """`PATH=JSON` pairs, parsed once, so a malformed parameter fails before a 45-second compose."""
    parsed: list[tuple[str, Any]] = []
    for one in asked:
        path, sep, raw = one.partition("=")
        if not sep or not path.strip():
            raise SystemExit(
                f"engine_ab: --restyle {one!r}: want PATH=JSON, e.g. fit.scale_steps=[]"
            )
        try:
            parsed.append((path.strip(), json.loads(raw)))
        except json.JSONDecodeError as bad:
            raise SystemExit(
                f"engine_ab: --restyle {one!r}: the value is not JSON ({bad})"
            ) from bad
    return parsed


def _other_step(step: float) -> float:
    """A step the ladder did not choose: the first candidate that is not the answer."""
    for candidate in load_style().fit.scale_steps:
        if candidate != step:
            return float(candidate)
    return step


def _readme(
    engines: Sequence[Engine],
    pairs: Sequence[Pair],
    controls: Sequence[Control],
    pictures: dict[str, Any],
) -> str:
    lines = [
        "# engine-ab — one day, two engines, page by page",
        "",
        "Open `index.html`. It is generated by `scripts/probes/engine_ab.py`; nothing here is"
        " hand-edited.",
        "",
        "## How this was made",
        "",
        "```",
        "python scripts/probes/engine_ab.py --day live-2026-11-16 --also-desk-free --pin 1 \\",
        "    --out harness-local/agent-workflow/scratch/engine-ab",
        "```",
        "",
        "| engine | day class | step | pages | compositions | seconds | peak MB |",
        "|---|---|---|---|---|---|---|",
    ]
    for one in engines:
        lines.append(
            f"| {one.label} | {'desks' if one.desks else 'desk-free'} | {one.step:+g} | "
            f"{len(one.pages)} | {one.composes} | {one.seconds} | {one.peak_mb:.0f} |"
        )
    lines += ["", "## Pairs", ""]
    for pair in pairs:
        moved = f", {len(pair.moved)} renumbered" if pair.moved else ""
        lines.append(
            f"- **{pair.title}**: {len(pair.changed)} of {len(pair.changes)} pages differ "
            f"({pair.counts}){moved}"
        )
    if controls:
        lines += ["", "## The controls", ""]
        for one in controls:
            verdict = "byte-identical" if one.identical else "DIFFERENT"
            lines.append(
                f"- the {day_class(one.first)} paper, shot twice: **{verdict}** on "
                f"{one.compared} pages. This is the precondition for that day class's zeros."
            )
    if pictures:
        lines += [
            "",
            "## Pictures",
            "",
            f"{pictures.get('fetched', 0)} fetched, {pictures.get('reused', 0)} reused, "
            f"{pictures.get('added_kb', 0)} KB added, "
            f"{len(pictures.get('failures') or ())} failure(s).",
        ]
    lines += [
        "",
        "## The two papers trap",
        "",
        "`live-2026-11-16` composes into two different papers: with desks honoured it is 30 pages"
        " at one step, without desks 42 pages at another. Both are reachable by name from tools"
        " that say only `--day live-2026-11-16`. Every label in this evidence states the day"
        " class, and"
        " no number here compares the two classes with each other.",
        "",
        "## What is not proved here",
        "",
        "- The pin is not landed, and no product default changes.",
        "- `peak MB` is sampled process RSS for that engine's composition, not a full-run profile.",
        "- A page whose picture was missing from the warm cache is named in the run's output; the"
        " sheet still shows a stated plate, not the picture.",
        "",
    ]
    return "\n".join(lines)


def _recorded_engine(one: dict[str, Any], out: Path) -> Engine:
    """An engine as its costs.json record, enough for the page to label and price it."""
    return Engine(
        label=one["label"],
        day=one["day"],
        desks=bool(one["desks"]),
        pin=one["pin"],
        plan={"scale_step": one["step"], "pages": [{} for _ in range(int(one["pages"]))]},
        composes=int(one["composes"]),
        seconds=float(one["seconds"]),
        peak_mb=float(one["peak_mb"]),
        cache_hit=bool(one["cache_hit"]),
        fresh=bool(one["fresh"]),
        out=out / "shots",
        variant=str(one.get("variant") or ""),
    )


def _recorded_side(row: dict[str, Any], side: str) -> int | None:
    key = "a_n" if side == "a" else "b_n"
    if key in row:
        return row[key]
    n = int(row["n"])
    if side == "a" and row["kind"] == "page_added":
        return None
    if side == "b" and row["kind"] == "page_removed":
        return None
    return n


def _recorded_space(raw: dict[str, Any] | None) -> Space | None:
    """One pane's three numbers out of changes.json; `None` where the page has no space."""
    if not raw:
        return None
    between = tuple(raw.get("between") or ())
    return Space(
        foot_px=int(raw["foot_px"]),
        air_px=int(raw["air_px"]),
        hole_px=int(raw["hole_px"]),
        between=(*between, "", "")[:2],  # type: ignore[arg-type]
    )


def _recorded_controls(record: dict[str, Any], engines: Sequence[Engine]) -> list[Control]:
    """The controls out of changes.json, their two engines found in the cost table."""
    found: list[Control] = []
    for one in record.get("controls") or []:
        desked = one["day_class"] == "desks honoured"
        same = [engine for engine in engines if engine.desks == desked]
        first = next((engine for engine in same if engine.pin is None and not engine.fresh), None)
        second = next((engine for engine in same if engine.fresh), None)
        if first is None or second is None:
            continue
        found.append(
            Control(
                first=first,
                second=second,
                identical=bool(one["identical"]),
                differing=list(one["differing"]),
                compared=int(one["compared"]),
            )
        )
    return found


def render_saved(out: Path) -> int:
    """Re-render the artefact from `costs.json` and `changes.json`: the ruling as data.

    A reviewer, or a later lane, must be able to rebuild the row that says 3.1x and 0 of 30 pages
    without paying for the day twice. Every number on the page therefore comes from those two
    records — including the page count a saving kept and the three space numbers — and this path
    composes, shoots and measures nothing.
    """
    spent = json.loads((out / "costs.json").read_text())
    record = json.loads((out / "changes.json").read_text())
    engines = {one["slug"]: _recorded_engine(one, out) for one in spent.get("engines") or []}
    pairs = [
        Pair(
            title=one["title"],
            a=engines[one["a"]],
            b=engines[one["b"]],
            changes=[
                PageChange(
                    n=int(row["n"]),
                    kind=row["kind"],
                    text=row["text"],
                    space=(
                        _recorded_space(row.get("a_space")),
                        _recorded_space(row.get("b_space")),
                    ),
                    a_n=_recorded_side(row, "a"),
                    b_n=_recorded_side(row, "b"),
                    identity=str(row.get("identity") or ""),
                )
                for row in one["rows"]
            ],
        )
        for one in record.get("pairs") or []
    ]
    frame = str(record.get("frame") or "a4")
    claim = record.get("claim")
    controls = _recorded_controls(record, list(engines.values()))
    (out / "index.html").write_text(
        index_html(
            engines=list(engines.values()),
            pairs=pairs,
            costs=spent,
            notes=record.get("notes") or [],
            claimed=Verdict(**claim) if claim else None,
            frame=frame,
            controls=controls,
        )
    )
    (out / "README.md").write_text(
        _readme(list(engines.values()), pairs, controls, spent.get("pictures") or {})
    )
    print(f"index   {out / 'index.html'}")
    for one in pairs:
        print(f"pair    {one.title}: {one.pages_differ} of {len(one.changes)} pages differ")
        spent_room = one.space
        print(
            "space   "
            + "   ".join(
                f"{side.upper()} {spent_room[side]['foot_px']} · {spent_room[side]['air_px']}"
                f" · {spent_room[side]['hole_px']}"
                for side in ("a", "b")
            )
            + "   (foot · air · hole px)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
