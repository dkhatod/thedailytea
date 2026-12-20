"""The spread rhythm over the review station's bundles: one table, one score per edition.

`uv run python -m app.curated.probes.rhythm_report` measures every edition the station holds — the
fixture editions, the legacy plan of a real day, and its desk paper — with
`app.curated.critic.rhythm`, and prints the score, the failing spreads with their page
numbers, and the pacing series. It reads the station's own bundles
(`harness-local/review/*.json`), which is what the owner's review route draws, so the
measure judges the paper the owner can look at rather than a fresh composition. The
bundle's build stamp is printed first: a table of a stale bundle says so.

Nothing is written to disk and nothing is committed. `--all` measures every bundle in the
directory; the default is the three editions of the live day and the eight fixtures.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame
from app.curated.critic.rhythm import Rhythm, rhythm
from app.curated.styles import load_style

#: Where the review station writes its bundles (untracked).
REVIEW = Path(__file__).resolve().parents[4] / "harness-local" / "review"

#: The edited live day, its desk paper, and the desk paper built from re-fetched bodies.
LIVE = ("live-2026-11-16", "live-2026-11-16-desks", "live-2026-11-16-refetched-desks")

#: The files in the review directory that are not editions.
NOT_EDITIONS = ("review-index.json", "image-aspects.json", "notes.json")


def edition_names(root: Path = REVIEW, *, every: bool = False) -> tuple[str, ...]:
    """The editions to measure: the live day's three, or every fixture and live day."""
    if not root.is_dir():
        return ()
    names = []
    for path in sorted(root.glob("*.json")):
        if path.name in NOT_EDITIONS:
            continue
        kind, edition_id = _kind_and_id(path)
        if kind is None:
            continue
        if every or edition_id in LIVE or kind == "fixture":
            names.append(edition_id)
    return tuple(names)


def load(name: str, root: Path = REVIEW, frame_id: str = "a4") -> PagePlan:
    """One bundle's page plan in `frame_id`, as the station drew it."""
    document = json.loads((root / f"{name}.json").read_text())
    for frame in document.get("frames", []):
        if frame.get("frame", {}).get("frame_id") == frame_id and frame.get("plan") is not None:
            return PagePlan.model_validate(frame["plan"])
    raise LookupError(f"the bundle {name!r} holds no {frame_id} plan")


def stamp(root: Path = REVIEW) -> dict[str, str]:
    """When the station's bundles were built, and from which commit."""
    index = root / "review-index.json"
    if not index.is_file():
        return {}
    document = json.loads(index.read_text())
    return {key: str(document.get(key, "")) for key in ("built_at", "git_sha")}


def frame_for(plan: PagePlan) -> Frame | None:
    """The style's frame the plan was composed in, or None when the style lacks it."""
    return next((one for one in load_style().frames if one.frame_id == plan.frame_id), None)


def report(measured: Rhythm) -> list[str]:
    """One edition's table: the score, the pacing and fill series, and every failing spread."""
    total = len(measured.spreads)
    score = f"{len(measured.passing)}/{total}"
    pacing = " ".join(f"{weight:.2f}" for weight in measured.pacing)
    fills = " ".join(f"{fill:.2f}" for fill in measured.fills)
    front = " ".join(f"{one.pages[0]}:{one.fill:.2f}" for one in measured.front)
    lines = [
        f"{measured.edition_id:30s} score {score:>6s}  flatness {measured.flatness:.3f}"
        f"  exempt {len(measured.exempt)}",
        f"  pacing: {pacing}",
        f"  fill:   {fills}" + (f"   (front matter, not scored: {front})" if front else ""),
    ]
    for spread in measured.failing:
        codes = ", ".join(f"{row.code}({_params(row)})" for row in spread.failures)
        lines.append(f"  FAIL spread {spread.pages[0]}-{spread.pages[-1]}: {codes}")
    return lines


def _params(row: object) -> str:
    """A finding's params as `k=v`, so a failure reads as the numbers that produced it."""
    params = getattr(row, "params", {})
    return " ".join(f"{key}={value}" for key, value in params.items())


def _kind_and_id(path: Path) -> tuple[str | None, str]:
    """The bundle's corpus kind and edition id, or `(None, "")` for a file that is not one."""
    try:
        document = json.loads(path.read_text())
    except json.JSONDecodeError:
        return None, ""
    if not isinstance(document, dict) or "frames" not in document:
        return None, ""
    return str(document.get("kind", "")), str(document.get("edition_id") or path.stem)


def main(argv: Sequence[str] | None = None) -> None:
    """Print the rhythm table of the corpus the station holds."""
    parser = argparse.ArgumentParser(
        description="Measure spread rhythm over the station's bundles."
    )
    parser.add_argument("--root", type=Path, default=REVIEW, help="where the bundles live")
    parser.add_argument("--all", action="store_true", help="every bundle, not just the live day")
    parser.add_argument(
        "--edition", action="append", default=[], help="one edition id (repeatable)"
    )
    arguments = parser.parse_args(argv)
    names = tuple(arguments.edition) or edition_names(arguments.root, every=arguments.all)
    if not names:
        sys.stdout.write(f"no bundles: {arguments.root} is empty or absent\n")
        return
    built = stamp(arguments.root)
    if built:
        sys.stdout.write(f"bundles: {built.get('built_at', '?')} at {built.get('git_sha', '?')}\n")
    for name in names:
        plan = load(name, arguments.root)
        sys.stdout.write("\n".join(report(rhythm(plan, frame=frame_for(plan)))) + "\n")


if __name__ == "__main__":
    main()
