"""Build one morning review page from the nightly reel.

Reads the reel's A4 plan, capture bundle, manifest and words.json; writes native
page crops, an interactive HTML page, a static HTML page and sealed prediction
facts to the durable evidence root. Stdlib only; sips is the macOS image cutter.
"""
# ruff: noqa: S603, S607 - long HTML/CSS lines; sips is a fixed native argv.

from __future__ import annotations

import argparse
import json
import re
import struct
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

import findings as judge_findings  # pyrefly: ignore[missing-import]
import gallery  # pyrefly: ignore[missing-import]
import marks  # pyrefly: ignore[missing-import]
import nightly  # pyrefly: ignore[missing-import]
from reason_words import has_words, render  # pyrefly: ignore[missing-import]

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "edition_reel"))

from sheet_geometry import page_crop, sheet_pad  # noqa: E402

DURABLE = Path("/Users/dkat/Documents/cs/thedailytea/harness-local/evidence/morning-review")
DEFAULT_WORDS = REPO / "backend" / "app" / "curated" / "styles" / "magazine" / "words.json"
FONT_NAMES = (
    "fraunces-600-opsz96.woff2",
    "fraunces-600-opsz44.woff2",
    "newsreader-400-opsz16.woff2",
)
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
CODE = re.compile(r"\b[a-z][a-z0-9_]*\.[a-z][a-z0-9_.]*\b")
SECTION_WORDS = {
    "cover": "The cover",
    "contents": "In this edition",
    "lead": "The lead",
    "exhibit": "One exhibit",
    "watch_grid": "To watch",
    "more": "More",
    "colophon": "The colophon",
}
SPILL_CODES = (
    "more.curated_out",
    "more.to_more",
    "more.length_unprintable",
    "more.length_unstated",
    "more.grouped_source",
)


@dataclass(frozen=True)
class Spread:
    index: int
    label: str
    pages: tuple[int, ...]
    rows: tuple[tuple[str, str], ...]
    flagged: bool
    missing_pictures: int
    marks: tuple[str, ...] = ()


@dataclass(frozen=True)
class BuiltPage:
    interactive: Path
    static: Path
    facts: Path
    crops: tuple[Path, ...]
    spreads: tuple[Spread, ...]
    before_crops: tuple[Path, ...] = ()
    viewers: tuple[Path, ...] = ()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text())


def png_size(path: Path) -> tuple[int, int]:
    """IHDR size, so a crop is checked without another image dependency."""
    with path.open("rb") as handle:
        head = handle.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"not a PNG: {path}")
    return struct.unpack(">II", head[16:24])


def geometry(
    entry: dict[str, Any], frame: dict[str, Any], sheet: tuple[int, int]
) -> dict[str, int]:
    """The sheet's grid and where the sheet itself puts its first page.

    The pad is the sheet's own, measured by its one author (`sheet_geometry.sheet_pad`): the
    shooter's CSS pad is 24 px and its shot adds 25 px of viewport chrome, so a crop that
    trusts the CSS constant takes 25 px of the sheet's background down the page's left edge.
    """
    grid = entry["grid"]
    width = int(grid["width"])
    gap = int(grid["gap"])
    columns = int(grid["columns"])
    height = int(frame["height_px"])
    if min(width, gap, columns, height) < 1:
        raise ValueError("bad reel geometry")
    pad_x, pad_y = sheet_pad(grid, sheet=sheet, pages=int(entry["pages"]), height_px=height)
    expected_height = 2 * pad_y + ((entry["pages"] + columns - 1) // columns) * height
    expected_height += max(0, (entry["pages"] - 1) // columns) * gap
    return {
        "width": width,
        "height": height,
        "gap": gap,
        "columns": columns,
        "pad_x": pad_x,
        "pad_y": pad_y,
        "expected_height": expected_height,
    }


def crop_pages(source: Path, target_dir: Path, geo: dict[str, int], count: int) -> tuple[Path, ...]:
    target_dir.mkdir(parents=True, exist_ok=True)
    out: list[Path] = []
    for index in range(count):
        x, y, _width, _height = page_crop(geo, geo["height"], index, (geo["pad_x"], geo["pad_y"]))
        if x == 0 or y == 0:  # sips reads (0,0) as centre, never as top-left
            raise ValueError("crop offset must be nonzero")
        target = target_dir / f"page-{index + 1:02d}.png"
        subprocess.run(
            [
                "sips",
                "-c",
                str(geo["height"]),
                str(geo["width"]),
                "--cropOffset",
                str(y),
                str(x),
                str(source),
                "--out",
                str(target),
            ],
            check=True,
            capture_output=True,
        )
        if png_size(target) != (geo["width"], geo["height"]):
            raise ValueError(f"bad crop size: {target}")
        out.append(target)
    return tuple(out)


def items_on(plan: dict[str, Any], pages: tuple[int, ...]) -> set[str]:
    found: set[str] = set()
    for number in pages:
        page = plan["pages"][number - 1]
        found.update(str(item) for item in page.get("feats", []))
        found.update(str(item) for item in (page.get("refs") or {}))
        for primitive in page.get("primitives", []):
            if primitive.get("item_id"):
                found.add(str(primitive["item_id"]))
    return found


def feature_sentences(bundle: dict[str, Any], ids: set[str], words: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for feature in bundle.get("editorial", {}).get("features", []):
        if str(feature.get("item_id")) not in ids:
            continue
        for row in feature.get("reasons", []):
            sentence = render(str(row.get("code", "")), row.get("params") or {}, words)
            if sentence and sentence not in out:
                out.append(sentence)
    return out


def cut_sentences(plan: dict[str, Any], ids: set[str]) -> list[str]:
    """One line per cut body this frame printed; no record means no line."""
    records = plan.get("printed_bodies") or {}
    out: list[str] = []
    for item_id, body in records.items():
        if item_id not in ids:
            continue
        page = max(
            (
                page["n"]
                for page in plan["pages"]
                for prim in page.get("primitives", [])
                if str(prim.get("item_id")) == item_id
                and str(prim.get("group_id", "")).startswith("body:")
            ),
            default=0,
        )
        out.append(
            f"Printed {body['printed_words']} of {body['body_words']} words; "
            f"the ending is on page {page}."
        )
    return out


def spill_sentences(findings: list[dict[str, Any]], words: dict[str, Any]) -> list[str]:
    """Every spill-to-More reason, once, under the More spread."""
    out: list[str] = []
    counts = Counter(
        str(row.get("code")) for row in findings if str(row.get("code")) in SPILL_CODES
    )
    labels = words.get("labels", {})
    if counts.get("more.to_more"):
        out.append(labels["colophon.reason.more.to_more"].format(n=counts["more.to_more"]))
    for code in (
        "more.curated_out",
        "more.length_unprintable",
        "more.length_unstated",
        "more.grouped_source",
    ):
        if not counts.get(code):
            continue
        row = next(row for row in findings if row.get("code") == code)
        sentence = render(code, row.get("params") or {}, words)
        if sentence:
            out.append(sentence)
    return out


def _picture_name(row: Any) -> str:
    """A missing picture in the reader's words: its story's title and desk, else its id."""
    if isinstance(row, Mapping):
        title = str(row.get("title") or "").strip()
        desk = str(row.get("desk") or "").strip()
        name = f"{title} ({desk.title()})" if title and desk else title
        return name or str(row.get("item") or "a picture")
    return str(row)


def _picture_cause(row: Any) -> str:
    """Why the bytes are not there, in the warm's own vocabulary (`not-warmed`, `http-404`)."""
    cause = str(row.get("cause") or "") if isinstance(row, Mapping) else ""
    return "" if not cause or cause == "not-warmed" else cause


def spread_rows(
    plan: dict[str, Any],
    bundle: dict[str, Any],
    frame_findings: list[dict[str, Any]],
    pages: tuple[int, ...],
    words: dict[str, Any],
    *,
    is_more: bool,
    missing_pages: Mapping[str, Sequence[Any]] | None = None,
) -> tuple[tuple[tuple[str, str], ...], bool, int, tuple[str, ...]]:
    rows: list[tuple[str, str]] = []
    ids = items_on(plan, pages)
    for sentence in feature_sentences(bundle, ids, words):
        rows.append(("Why it is here", sentence))
    for sentence in cut_sentences(plan, ids):
        rows.append(("Its ending", sentence))
    seen: set[str] = set()
    flags = 0
    for row in frame_findings:
        if row.get("page_n") not in pages:
            continue
        code = str(row.get("code", ""))
        if row.get("kind") == "critic":
            flags += 1
        if code in SPILL_CODES:
            continue  # once, under More
        if not has_words(code, words) or code in seen:
            continue
        sentence = render(code, row.get("params") or {}, words)
        if sentence:
            seen.add(code)
            rows.append(("How it was set", sentence))
    if is_more:
        for sentence in spill_sentences(frame_findings, words):
            rows.append(("Kept for More", sentence))
    if flags:
        rows.append(("Checks", f"{flags} check{'s' if flags != 1 else ''} to read on these pages."))
    missing = sum(
        int((row.get("pictures") or {}).get("broken", 0))
        for row in bundle.get("_manifest", [])
        if row.get("frame") == "a4" and row.get("day") == bundle.get("_day")
    )
    # A page whose art the shoot could not fetch is MARKED beside the spread's own title, by the
    # story's title and desk and with the warm's cause — never by a uuid, and never folded into
    # the "why this spread was made" disclosure where a reader does not look (NX2).
    found = [
        f"p{page_n} {_picture_name(item)}"
        + (f" · {_picture_cause(item)}" if _picture_cause(item) else "")
        for page_n in pages
        for item in (missing_pages or {}).get(f"a4:{page_n}", ())
    ]
    picture_marks: tuple[str, ...] = ()
    if found:
        one = len(found) == 1
        picture_marks = (
            ", ".join(found),
            f"the nightly had no bytes for {'this picture' if one else 'these pictures'}"
            f", so {'that frame is' if one else 'those frames are'} empty. Do not judge its art.",
        )
    elif missing:
        rows.append(
            ("Checks", f"{missing} missing picture{'s' if missing != 1 else ''} in the reel.")
        )
    return tuple(dict.fromkeys(rows)), bool(flags), missing, picture_marks


def render_page(
    morning: str,
    plan: dict[str, Any],
    bundle: dict[str, Any],
    spreads: tuple[Spread, ...],
    counter: int,
    *,
    static: bool,
    truth: gallery.Truth | None = None,
) -> str:
    """Backward-compatible adapter for callers of the old instrument renderer."""
    header = f"{date.fromisoformat(morning):%A %d %B %Y}".upper()
    if truth is None:
        provenance = bundle.get("provenance") or {}
        truth = gallery.Truth(
            header,
            "state unknown",
            str(provenance.get("engine_sha", "unknown"))
            if isinstance(provenance, dict)
            else "unknown",
            "change line unavailable",
        )
    exhibits: list[gallery.Exhibit] = []
    for spread in spreads:
        notes = tuple(gallery.Note(heading, sentence) for heading, sentence in spread.rows)
        exhibits.append(
            gallery.Exhibit(
                spread.index,
                spread.label,
                spread.pages,
                notes,
                (),
                spread.flagged,
                header,
                "",
                morning,
                "",
                spread.marks,
            )
        )
    return gallery.render(truth, tuple(exhibits), counter, static=static)


def before_pages(
    today: dict[str, Any], prior: dict[str, Any], pages: tuple[int, ...]
) -> tuple[int, ...]:
    """Yesterday's first unused page for each section in today's spread order."""
    pools: dict[str, list[int]] = {}
    for row in prior["pages"]:
        section = str(row.get("section") or "")
        if section:
            pools.setdefault(section, []).append(int(row["n"]))
    used: set[int] = set()
    out: list[int] = []
    for number in pages:
        section = str(today["pages"][number - 1].get("section") or "")
        found = next((page for page in pools.get(section, ()) if page not in used), None)
        if found is None:
            break
        out.append(found)
        used.add(found)
    return tuple(out)


def change_sentence(subjects: Iterable[str], note: str | None) -> str:
    """Up to three first-parent subjects, cleaned to reader words; an owner note wins."""
    if note and note.strip():
        return note.strip()
    cleaned: list[str] = []
    for raw in subjects:
        text = re.sub(r"\s*\((?:TASK-[A-Z0-9-]+)\)\s*$", "", raw.strip())
        text = re.sub(r"^(?:docs|harness|curated|test|sync|release)(?:\([^)]*\))?:\s*", "", text)
        text = text.replace("; ", ", ")
        if text and text not in cleaned:
            cleaned.append(text)
        if len(cleaned) == 3:
            break
    return " · ".join(cleaned) if cleaned else "no merge subjects between the two engine shas"


def git_lines(repo: Path, *arguments: str) -> tuple[str, ...]:
    """Git facts only; a missing repository is an honest empty answer."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *arguments],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return ()
    return tuple(line for line in result.stdout.splitlines() if line.strip())


def read_status(path: Path) -> tuple[str, str | None]:
    """The manager owns state; absence prints plainly, never guessed."""
    if not path.is_file():
        return "state unknown", None
    row = load_json(path)
    state = str(row.get("state") or "state unknown")
    note = row.get("note")
    return state, note if isinstance(note, str) else None


def prior_sha(root: Path, repo: Path, prior_day: str, engine_sha: str) -> str:
    """Yesterday's engine sha comes from yesterday's facts, else today's first parent."""
    facts_path = root / "data" / f"{prior_day}.json"
    if facts_path.is_file():
        sha = str(load_json(facts_path).get("engine_sha", ""))
        if sha:
            return sha
    parents = git_lines(repo, "rev-parse", f"{engine_sha}^")
    return parents[0] if parents else ""


def build(
    morning: str,
    reel_dir: Path,
    root: Path,
    words: dict[str, Any],
    status: dict[str, Any] | None = None,
) -> BuiltPage:
    """One morning's page. `status` is what the 05:30 job did, stated on the page."""
    date.fromisoformat(morning)
    stem = f"day-{morning}"
    if not (reel_dir / "provenance.json").is_file():
        raise FileNotFoundError(
            f"no provenance.json in {reel_dir}: `reel.run` writes it (one day: "
            f"`python scripts/edition_reel/reel.py run --days {stem} --out {reel_dir}`); "
            "`shoot.mjs` shoots the sheet and does not"
        )
    manifest = load_json(reel_dir / "shoot-manifest.json")
    entry = next(row for row in manifest if row["day"] == stem and row["frame"] == "a4")
    bundle = load_json(reel_dir / f"{stem}.json")
    plan = load_json(reel_dir / f"{stem}-a4.json")
    frame = next(row["frame"] for row in bundle["frames"] if row["frame"]["frame_id"] == "a4")
    findings = next(row["findings"] for row in bundle["frames"] if row["frame"]["frame_id"] == "a4")
    judged = judge_findings.of(bundle, words)
    source = reel_dir / f"{stem}-a4.png"
    geo = geometry(entry, frame, png_size(source))
    if png_size(source)[1] != geo["expected_height"]:
        raise ValueError("reel PNG height does not match manifest geometry")
    crops = crop_pages(source, root / "pages" / morning, geo, entry["pages"])
    bundle["_manifest"] = manifest
    bundle["_day"] = stem

    prior_day = (date.fromisoformat(morning) - timedelta(days=1)).isoformat()
    prior_stem = f"day-{prior_day}"
    prior_plan_path = reel_dir / f"{prior_stem}-a4.json"
    prior_crops: tuple[Path, ...] = ()
    prior_crop_paths: dict[int, Path] = {}
    prior_plan: dict[str, Any] | None = None
    prior_entry = next(
        (row for row in manifest if row["day"] == prior_stem and row["frame"] == "a4"), None
    )
    if prior_entry and prior_plan_path.is_file() and (reel_dir / f"{prior_stem}-a4.png").is_file():
        prior_bundle = load_json(reel_dir / f"{prior_stem}.json")
        prior_frame = next(
            row["frame"] for row in prior_bundle["frames"] if row["frame"]["frame_id"] == "a4"
        )
        prior_png = reel_dir / f"{prior_stem}-a4.png"
        prior_geo = geometry(prior_entry, prior_frame, png_size(prior_png))
        if png_size(prior_png)[1] == prior_geo["expected_height"]:
            prior_plan = load_json(prior_plan_path)
            prior_crops = crop_pages(
                prior_png, root / "pages" / morning / "before", prior_geo, prior_entry["pages"]
            )
            prior_crop_paths = {index + 1: path for index, path in enumerate(prior_crops)}

    count = len(plan["pages"])
    page_groups = [tuple(range(n, min(n + 2, count + 1))) for n in range(1, count + 1, 2)]
    header = f"{date.fromisoformat(morning):%A %d %B %Y}".upper()
    prior_label = f"{date.fromisoformat(prior_day):%d %b}"
    spreads: list[Spread] = []
    exhibits: list[gallery.Exhibit] = []
    before_maps: dict[int, tuple[int, ...]] = {}
    for index, pages in enumerate(page_groups, 1):
        is_more = any(plan["pages"][n - 1]["section"] == "more" for n in pages)
        rows, flagged, missing, picture_marks = spread_rows(
            plan,
            bundle,
            findings,
            pages,
            words,
            is_more=is_more,
            missing_pages=(status or {}).get("pictures", {}).get("pages") or {},
        )
        label = " + ".join(
            dict.fromkeys(
                SECTION_WORDS.get(plan["pages"][n - 1]["section"], "A page") for n in pages
            )
        )
        spreads.append(Spread(index, label, pages, rows, flagged, missing, picture_marks))
        before = before_pages(plan, prior_plan, pages) if prior_plan is not None else ()
        before_maps[index] = before
        plates: list[gallery.Plate] = []
        for number in pages:
            earlier = next(
                (
                    page
                    for page in before
                    if page in prior_crop_paths and not any(p.before_page == page for p in plates)
                ),
                None,
            )
            plates.append(
                gallery.Plate(
                    f"pages/{morning}/page-{number:02d}.png",
                    number,
                    str(plan["pages"][number - 1].get("section") or ""),
                    f"pages/{morning}/before/page-{earlier:02d}.png" if earlier else None,
                    earlier,
                    geo["width"],
                    geo["height"],
                    prior_label if earlier else "",
                    judge_findings.page_lines(judged, number),
                )
            )
        exhibits.append(
            gallery.Exhibit(
                index,
                label,
                pages,
                tuple(gallery.Note(heading, sentence) for heading, sentence in rows),
                tuple(plates),
                flagged,
                header,
                prior_label if before else "",
                morning,
                f"{date.fromisoformat(morning):%d %b}",
                marks,
            )
        )

    engine_sha = str(load_json(reel_dir / "provenance.json").get("engine_sha", "unknown"))
    state, note = read_status(DURABLE / "status.json")
    previous = prior_sha(root, REPO, prior_day, engine_sha)
    subjects = git_lines(REPO, "log", "--first-parent", "--format=%s", f"{previous}..{engine_sha}")
    change = change_sentence(subjects, note)
    nightly = nightly_line(status)
    judged_line = judge_findings.summary(judged)
    truth = gallery.Truth(header, state, engine_sha, change, judged_line, nightly)

    days = [
        date.fromisoformat(morning) - timedelta(days=2),
        date.fromisoformat(morning) - timedelta(days=1),
        date.fromisoformat(morning),
    ]
    counts = {day.isoformat(): len(spreads) for day in days}
    run, _ = marks.counter(root, days, counts)

    facts = {
        "schema": 1,
        "morning": morning,
        "engine_sha": engine_sha,
        "edition_state": state,
        "change_line": change,
        "spreads": [
            {"index": s.index, "pages": list(s.pages), "critic_flagged": s.flagged} for s in spreads
        ],
        "nightly": status or {},
        "judge": {
            "summary": judge_findings.summary(judged),
            "findings": [
                {"page": row.page, "code": row.code, "severity": row.severity} for row in judged
            ],
        },
    }
    facts_dir = root / "data"
    facts_dir.mkdir(parents=True, exist_ok=True)
    facts_path = facts_dir / f"{morning}.json"
    facts_path.write_text(json.dumps(facts, sort_keys=True, indent=2) + "\n")

    fonts_dir = root / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    for font_name in FONT_NAMES:
        source_font = REPO / "frontend" / "static" / "fonts" / "curated" / font_name
        target = fonts_dir / font_name
        if source_font.is_file() and not target.is_file():
            target.write_bytes(source_font.read_bytes())

    view_paths: list[Path] = []
    for exhibit in exhibits:
        for plate in exhibit.plates:
            for candidate in (plate.src, plate.before_src):
                if not candidate:
                    continue
                image = root / candidate
                if not image.is_file():
                    continue
                viewer_name = PurePosixPath(candidate).with_name(
                    f"page-{image.stem.split('-')[-1]}"
                    + ("-before-view.html" if "/before/" in candidate else "-view.html")
                )
                viewer = root / viewer_name
                viewer.write_text(gallery.render_plate_viewer(morning, plate))
                view_paths.append(viewer)

    page = gallery.render(truth, tuple(exhibits), run, static=False)
    static = gallery.render(truth, tuple(exhibits), run, static=True)
    interactive_path = root / f"{morning}.html"
    static_path = root / f"{morning}.static.html"
    interactive_path.write_text(page)
    static_path.write_text(static)
    return BuiltPage(
        interactive_path,
        static_path,
        facts_path,
        crops,
        tuple(spreads),
        prior_crops,
        tuple(view_paths),
    )


def nightly_line(status: dict[str, Any] | None) -> str:
    """The 05:30 job's sentence, from the module that owns its wording."""
    return nightly.line(status)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--morning", type=date.fromisoformat, required=True)
    parser.add_argument("--reel", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=DURABLE)
    parser.add_argument("--words", type=Path, default=DEFAULT_WORDS)
    parser.add_argument(
        "--status", type=Path, default=None, help="the 05:30 job's status JSON, for the page"
    )
    args = parser.parse_args(argv)
    built = build(
        args.morning.isoformat(),
        args.reel.resolve(),
        args.root.resolve(),
        load_json(args.words),
        load_json(args.status) if args.status is not None else None,
    )
    print(f"review: {built.interactive} ({len(built.spreads)} spreads, {len(built.crops)} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
