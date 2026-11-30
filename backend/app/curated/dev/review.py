"""The review station's data: every edition it can compose, in every frame, one command.

`uv run python -m app.curated.dev.review` writes what the owner reads when he judges the
paper (`docs/curated-edition-implementation-plan.md` §6 item 4) and what the team opens
after every composer change. One directory, `harness-local/review/`, and never a commit:

- the seven fixture editions of `backend/tests/curated_fixture/`, their editorial plans
  taken as given, composed in each frame the style declares;
- each day of the private corpus (`harness-local/corpus/real/`), poured through the facts
  builder and the editor at the default preset, when that directory exists — as the legacy
  plan, and as a desk paper (`<day>-desks`), because the paper now prints desks;
- the re-fetched days (`harness-local/corpus/refetched/`) as desk papers
  (`<day>-refetched-desks`), since a re-fetched body is a different edition. These carry
  real sources' text, so the station marks them **private** and no file here is tracked.

The critic is `app.curated.critic`: its rules, its cost and its report. Each frame's page
plan is judged, the plan keeps the cost the critic charged it (`PagePlan.badness`), and
the findings are pinned to their pages. A frame that refuses to compose is recorded as a
refusal with its reason, not dropped: the station's job is to show what the engine did,
including a failure.

`--out DIR` writes the bundles somewhere else, which is how the station's Playwright rig
generates its own copy without touching the owner's directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Preset
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.critic import as_dict, build, check, weights_for, with_badness
from app.curated.critic.rhythm import score as rhythm_score
from app.curated.dev import bundle_snapshot
from app.curated.dev.fixture_inputs import fixture_editions as _fixture_editions
from app.curated.dev.fixture_inputs import fixture_facts as _fixture_facts
from app.curated.editor import DEFAULT_PRESET, PRESETS, Edition, edit
from app.curated.errors import Refusal
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.dividers import source_picture_posts
from app.curated.flow import FlowError, compose, cuts_for
from app.curated.flow.errors import ExhibitPlateTooTall
from app.curated.flow.furniture.end import goodbye_words
from app.curated.styles import load_style

#: The bundle shape the review route reads.
SCHEMA_VERSION = "review/1"

#: The station's index in the bundle directory, named so it cannot collide with the
#: other scratch plans that live beside it (`plan-a4.json`, `recipe-a4.json`, ...).
INDEX_NAME = "review-index.json"

ROOT = Path(__file__).resolve().parents[4]

#: Where the station reads its bundles: untracked, fixture and real days together.
BUNDLES = ROOT / "harness-local" / "review"

#: The owner's captured days. Untracked, and possibly absent.
CORPUS = ROOT / "harness-local" / "corpus" / "real"

#: The same days re-fetched with their full stories (DK0395's live capture). Untracked.
REFETCHED = ROOT / "harness-local" / "corpus" / "refetched"

#: Measured copies of the captured days: a capture predates ingest's picture desk, so this
#: directory holds the same days after a run measured their pictures (`contrast`, the file's
#: own size). `TDT_MEASURED_CORPUS` points somewhere else. Untracked, and possibly absent.
MEASURED = Path(
    os.environ.get("TDT_MEASURED_CORPUS") or ROOT / "harness-local" / "corpus" / "measured"
)

#: The owner's answer key, when he has saved one.
ANSWER_KEY = ROOT / "harness-local" / "answer-key" / "answers.json"

#: The owner's own comments, written by the station: `{edition_id, page_n, text}` per page.
NOTES = BUNDLES / "notes.json"

#: What a real day is cut for until the reader's choices reach the dev command (§8.0).
READER = "Dhruv"

#: Where the station's findings come from: the critic's own entry point.
CRITIC_ENTRY = "app.curated.critic.critique"

#: The cadence the station's papers keep: weekdays at half past six, London time. A captured
#: day carries no paper profile of its own, so the station states a schedule the way
#: `services.curated_compose` states a real paper's, and every bundle's close composes from
#: it - the ritual is judged where it is built, not only in tests (Luna, r9 pass).
STATION_SCHEDULE: Mapping[str, object] = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5],
    "time": "06:30",
    "timezone": "Europe/London",
}


def _station_goodbye(plan: EditorialPlan) -> str:
    """The close this bundle composes: the next slot after its own day's opening.

    The day's own 06:30 London opening has fired by 07:00 UTC in both GMT and BST, so the
    sentence names the *next* weekday the schedule keeps - the forward look a real paper's
    service states from its profile at compose time, built with the close's own words
    (`flow.furniture.end.goodbye_words`).
    """
    from datetime import time as dtime

    return goodbye_words(STATION_SCHEDULE, datetime.combine(plan.date, dtime(7, 0), tzinfo=UTC))


def build_fixture_bundles(
    *,
    style: Style | None = None,
    cuts: Mapping[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Every fixture edition's bundle, by edition id: the committed artifacts' content."""
    house = style if style is not None else load_style()
    tables = dict(cuts) if cuts is not None else cuts_for(house)
    facts = _fixture_facts()
    editions = _fixture_editions()
    answers = answer_key()
    return {
        plan.edition_id: bundle_of(
            kind="fixture",
            style=house,
            plan=plan,
            facts={item_id: facts[item_id] for item_id in _placed(plan) if item_id in facts},
            cuts=tables,
            answer=answers.get(plan.edition_id),
        )
        for plan in editions
    }


def _day_source_desks(document: Mapping[str, Any]) -> tuple[dict[str, str], bool]:
    """The source desks a day states, and whether it stated them at all.

    An older capture has no `source_desks` key: the station uses an empty map and
    records the absence instead of pretending the reader named no desk.
    """
    stated = document.get("source_desks")
    if not isinstance(stated, dict):
        return {}, False
    mapping = {
        str(source_id): str(desk)
        for source_id, desk in stated.items()
        if str(desk or "").strip()
    }
    return mapping, True


def _named_source_desks(name: str) -> tuple[dict[str, str], bool]:
    """The stated desks of one captured day, found by the plan's edition id."""
    stem = name.removesuffix("-desks").removesuffix("-refetched-desks")
    for directory in (REFETCHED, CORPUS):
        path = directory / f"{stem}.json"
        if path.is_file():
            return _day_source_desks(json.loads(path.read_text()))
    return {}, False


@cache
def _house_bundles() -> dict[str, dict[str, Any]]:
    """Every captured day's bundle at the house style, as the cache keeps them."""
    house = load_style()
    tables = cuts_for(house)
    answers = answer_key()
    bundles: dict[str, dict[str, Any]] = {}
    for name, plan, pool in real_day_plans():
        desks, stated = _named_source_desks(name)
        bundles[name] = bundle_of(
            kind="real",
            style=house,
            plan=plan,
            facts={item.item_id: item for item in pool},
            cuts=tables,
            answer=answers.get(name),
            source_desks=desks,
            desks_stated=stated,
        )
    return bundles


#: Compatibility alias: other readers import it by name from this module.
read_house_bundles = bundle_snapshot.reader(lambda: _house_bundles())


def build_real_bundles(*, style: Style | None = None) -> dict[str, dict[str, Any]]:
    """Every captured day's bundle, by version name. Empty when the corpus is not here.

    The house-style bundles are composed once and handed out as copies (`_house_bundles`);
    a caller that states its own style composes fresh, since its answer differs.

    Each day composes twice: as the legacy plan, and as desks (`<day>-desks`). A desk paper
    reads the source desks the 05:30 export stated in the day file. An older day without
    that map uses an empty one and says `source_desks.unstated` on its pages, so the loop
    never presents the editor's guess as the reader's choice. Re-fetched days also compose
    as desks (`<day>-refetched-desks`).
    """
    if not CORPUS.is_dir() and not REFETCHED.is_dir():
        return {}
    if style is not None:
        tables = cuts_for(style)
        answers = answer_key()
        bundles: dict[str, dict[str, Any]] = {}
        for name, plan, pool in real_day_plans():
            desks, stated = _named_source_desks(name)
            bundles[name] = bundle_of(
                kind="real",
                style=style,
                plan=plan,
                facts={item.item_id: item for item in pool},
                cuts=tables,
                answer=answers.get(name),
                source_desks=desks,
                desks_stated=stated,
            )
        return bundles
    return deepcopy(_house_bundles())


def bundle_of(
    *,
    kind: str,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Any],
    answer: Mapping[str, Any] | None = None,
    source_desks: Mapping[str, str] | None = None,
    desks_stated: bool = True,
) -> dict[str, Any]:
    """One edition, composed in every frame the style declares, as the route reads it.

    `facts` holds the items the plan places. An item the plan names but the pool lacks is
    left out of the item table, and the route prints its id instead of inventing a title.
    """
    frames = [
        _frame_bundle(
            style,
            plan,
            facts,
            cuts,
            frame.frame_id,
            unstated_desks=kind == "real" and not desks_stated,
        )
        for frame in style.frames
    ]
    criticized = _critic(frames)
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": kind,
        "edition_id": plan.edition_id,
        "source_desks": dict(source_desks or {}),
        "source_desks_stated": desks_stated,
        "label": plan.label,
        "date": plan.date.isoformat(),
        "inputs": plan.inputs.model_dump(mode="json"),
        "reason_text": {
            code: {"says": text.says, "control": text.control}
            for code, text in style.reason_text.items()
        },
        "frames": frames,
        "editorial": plan.model_dump(mode="json"),
        "items": {item_id: _item(item) for item_id, item in facts.items()},
        "badness": next(
            (frame["plan"]["badness"] for frame in frames if frame["plan"] is not None), None
        ),
        "findings": [
            {"frame_id": frame["frame"]["frame_id"], **finding}
            for frame in frames
            for finding in frame["findings"]
        ],
        "critic": criticized,
        "answer_key": dict(answer) if answer is not None else None,
    }


@cache
def build_stamp() -> dict[str, str]:
    """When these bundles were built, and from which commit (the station prints both).

    A station that shows a stale bundle without saying so is the defect the manager's review
    found: the pictures were square because the file predated the facts' measured sizes. The
    stamp makes the age of the data visible on the page.
    """
    commit = os.environ.get("CURATED_BUILD_SHA") or _git_sha()
    return {
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_sha": commit,
    }


def _git_sha() -> str:
    """The repository's HEAD, or `unknown` when the station is not in a checkout."""
    try:
        return subprocess.run(  # noqa: S603 - a fixed command, no input from the page
            [shutil.which("git") or "/usr/bin/git", "rev-parse", "--short", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            cwd=Path(__file__).resolve().parents[4],
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def index_of(bundles: Mapping[str, dict[str, Any]]) -> dict[str, Any]:
    """What the station's index needs from every bundle, without the pages."""
    return {
        "schema_version": SCHEMA_VERSION,
        **build_stamp(),
        "editions": [
            {
                "edition_id": bundle["edition_id"],
                "label": bundle["label"],
                "date": bundle["date"],
                "kind": bundle["kind"],
                "private": bundle["kind"] == "real",
                "pages": {
                    frame["frame"]["frame_id"]: (
                        len(frame["plan"]["pages"]) if frame["plan"] is not None else None
                    )
                    for frame in bundle["frames"]
                },
                "refusal": _first_refusal(bundle),
                "badness": bundle["badness"],
                "findings": len(bundle["findings"]),
                "critic": bundle["critic"]["status"],
            }
            for bundle in sorted(bundles.values(), key=lambda entry: entry["edition_id"])
        ],
    }


def write_bundles(bundles: Mapping[str, dict[str, Any]], root: Path) -> list[Path]:
    """Write one file per edition plus the index, and say which files it wrote.

    An edition's bundle is written compact: it is generated, it is a megabyte across the
    seven, and a page plan's diff is read as a count of pages, not line by line. The index
    is indented, because a person reads it. Nothing here is ever committed.
    """
    root.mkdir(parents=True, exist_ok=True)
    written = []
    for edition_id, bundle in sorted(bundles.items()):
        path = root / f"{edition_id}.json"
        _write(path, bundle, indent=None)
        written.append(path)
    index = root / INDEX_NAME
    _write(index, index_of(bundles), indent=2)
    written.append(index)
    return written


def answer_key(path: Path = ANSWER_KEY) -> dict[str, dict[str, Any]]:
    """The owner's lead and picks per captured day, by day name. Empty when unsaved."""
    if not path.is_file():
        return {}
    document = json.loads(path.read_text())
    return {entry["day"]: entry for entry in document.get("days", []) if "day" in entry}


def build_bundles(*, style: Style | None = None) -> dict[str, dict[str, Any]]:
    """Every edition the command can compose: the fixtures, then the private days."""
    house = style if style is not None else load_style()
    bundles = build_fixture_bundles(style=house)
    bundles |= _unclashing(build_real_bundles(style=style), bundles)
    return bundles


def _unclashing(
    real: Mapping[str, dict[str, Any]], fixtures: Mapping[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """The private days, minus any whose id a fixture already took (the id is the file)."""
    return {name: bundle for name, bundle in real.items() if name not in fixtures}


def main(argv: Sequence[str] | None = None) -> None:
    """Write every bundle the command can compose, into one untracked directory."""
    parser = argparse.ArgumentParser(description="Write the review station's bundles.")
    parser.add_argument(
        "--out",
        type=Path,
        default=BUNDLES,
        help=f"where to write them (default: {BUNDLES.relative_to(ROOT)})",
    )
    target = parser.parse_args(argv).out
    bundles = build_bundles()
    written = write_bundles(bundles, target)
    private = sum(1 for bundle in bundles.values() if bundle["kind"] == "real")
    sys.stdout.write(
        f"wrote {len(bundles)} editions ({private} private) and their index to {target}\n"
    )
    for path in written:
        sys.stdout.write(f"  {path.name}\n")
    if not CORPUS.is_dir():
        sys.stdout.write(f"no private days: {CORPUS.relative_to(ROOT)} is not here\n")


def _frame_bundle(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Any],
    frame_id: str,
    *,
    unstated_desks: bool = False,
) -> dict[str, Any]:
    """One frame's page plan, or the reason it refused to compose one."""
    frame = next(entry for entry in style.frames if entry.frame_id == frame_id)
    box = _box(frame)
    try:
        composed = compose(
            style=style,
            plan=plan,
            facts=facts,
            cuts=cuts,
            frame_id=frame_id,
            judge=rhythm_score,
            goodbye=_station_goodbye(plan),
            sequence_reason=(
                lambda _paper: Reason(
                    kind="limit",
                    code="source_desks.unstated",
                    params={"edition": plan.edition_id},
                )
            )
            if unstated_desks
            else None,
        )
    except (Refusal, FlowError) as refusal:
        # One type for every way the engine declines an input (`app.curated.errors.Refusal`):
        # an unbreakable word, an unmeasurable character, a block the pour cannot print.
        # The station records it; it never crashes on a page the engine would not draw.
        result = {"frame": box, "plan": None, "refusal": str(refusal), "findings": []}
        if isinstance(refusal, ExhibitPlateTooTall):
            result["refusal_cause"] = {
                "kind": "composer",
                "code": "curated-failed",
                "params": {"stage": "compose", "error": refusal.code},
            }
        return result
    rows = check(composed, plan, facts, style)
    judged = with_badness(composed, rows, weights_for(style))
    return {
        "frame": box,
        "plan": json.loads(judged.model_dump_json()),
        "refusal": None,
        "findings": [
            *_plan_findings(judged.pages, judged.findings),
            *(
                {"source": "critic", "page_n": row.page, "rule": row.rule, **_reason(row.finding)}
                for row in rows
                if row.page is not None
            ),
        ],
        "edition_findings": [
            {"rule": row.rule, **_reason(row.finding)} for row in rows if row.page is None
        ],
        "report": as_dict(build(judged, rows, style=style)),
    }


def _box(frame: Frame) -> dict[str, Any]:
    """The frame, its content area and its columns, in px: the grid the station overlays.

    One home for the arithmetic (`content_px`, each column's left edge), so the route draws
    the grid the style declares without repeating it.
    """
    columns = []
    left = frame.margin_left_px
    for width in frame.columns_px:
        columns.append({"x_px": left, "w_px": width})
        left += width + frame.gutter_px
    return {
        **frame.model_dump(mode="json"),
        "content": {
            "x_px": frame.margin_left_px,
            "y_px": frame.margin_top_px,
            "w_px": frame.content_px,
            "h_px": frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
        },
        "columns": columns,
    }


def _sentence(style: Style, reason: Any) -> dict[str, str]:
    """A reason as the edition prints it: the style's sentence, filled, and its control."""
    text = style.reason_text.get(reason.code)
    says = text.says if text is not None else ""
    for name, value in reason.params.items():
        says = says.replace("{" + name + "}", str(value))
    control = text.control if text is not None else ""
    return {"says": says, "control": style.labels.get(f"setby.{control.lower()}", control)}


def _reason(reason: Reason) -> dict[str, Any]:
    """A structured reason, as the contract states it: never prose."""
    return {
        "kind": reason.kind,
        "code": reason.code,
        "params": dict(reason.params),
    }


def _item(item: ItemFacts) -> dict[str, Any]:
    """What the station prints above a primitive's item: a name, not the text of it."""
    return {
        "title": item.title,
        "creator": item.creator.name,
        "kind": item.kind,
        "outlet": item.outlet,
        "minutes": item.length.value if item.length is not None else None,
        "unit": item.length.unit if item.length is not None else None,
        "has_body": bool(item.body),
    }


def _critic(frames: Sequence[dict]) -> dict[str, Any]:
    """The critic's report, and the findings about the edition rather than one page.

    A finding is paid for once: a row that names a page is pinned on that page, in the
    frame's own list. What is left is a finding about the edition, and it lives here.
    """
    judged = [frame for frame in frames if frame.get("report")]
    if not judged:
        return {
            "status": "absent",
            "entry": CRITIC_ENTRY,
            "note": "no frame composed, so the critic judged nothing",
            "badness": None,
            "by_rule": {},
            "by_page": {},
            "worst_page": None,
            "findings": [],
        }
    reports = {frame["frame"]["frame_id"]: frame["report"] for frame in judged}
    first = next(iter(reports.values()))
    return {
        "status": "present",
        "entry": CRITIC_ENTRY,
        "note": "",
        "frames": reports,
        "badness": first["badness"],
        "by_rule": first["by_rule"],
        "by_page": first["by_page"],
        "worst_page": first["worst_page"],
        "findings": [
            {"frame_id": frame["frame"]["frame_id"], **finding}
            for frame in judged
            for finding in frame["edition_findings"]
        ],
    }


def _finding(page: Page) -> dict[str, Any]:
    """One page's own finding, with the page it is pinned to."""
    finding = page.finding
    if finding is None:
        return {}
    return {"source": "plan", "page_n": page.n, **_reason(finding)}


def _plan_findings(pages: Sequence[Page], findings: Sequence[Reason] = ()) -> list[dict[str, Any]]:
    """Every finding the frame states: page by page, and the edition's own (page 0).

    The edition's findings are what the composer accepted rather than refused — a character
    the typeface had no glyph for, substituted and counted (`typeset.glyph_missing`). They
    belong to no page, so they carry `page_n: 0` and the station shows them on the paper it
    says they came from.
    """
    stated = [finding for finding in (_finding(page) for page in pages) if finding]
    stated.extend({"source": "plan", "page_n": 0, **_reason(reason)} for reason in findings)
    return stated


def _first_refusal(bundle: Mapping[str, Any]) -> str | None:
    """The first frame that refused, so the index can say why an edition has no pages."""
    return next(
        (frame["refusal"] for frame in bundle["frames"] if frame["refusal"] is not None), None
    )


def _write(path: Path, document: Mapping[str, Any], indent: int | None = 2) -> None:
    """One document, unescaped, with a trailing newline."""
    path.write_text(json.dumps(document, indent=indent, ensure_ascii=False) + "\n")


def _placed(plan: EditorialPlan) -> list[str]:
    """Every item id the plan accounts for."""
    ids = [feature.item_id for feature in plan.features]
    ids += [item for pairing in plan.pairings for item in pairing.item_ids]
    ids += [item for group in plan.rundown for item in group.item_ids]
    return ids + list(plan.coming_up)


def _real_days() -> Sequence[tuple[str, EditorialPlan, list[ItemFacts]]]:
    """Each captured day as the legacy plan, poured through the facts builder and the editor."""
    return _corpus_plans(CORPUS, tag="", desks=False)


@cache
def real_day_plans() -> Sequence[tuple[str, EditorialPlan, tuple[ItemFacts, ...]]]:
    """Every captured day and version, read once; each pool is an immutable tuple."""
    return tuple(
        (name, plan, tuple(pool))
        for name, plan, pool in (
            *_real_days(),
            *_corpus_plans(CORPUS, tag="-desks", desks=True),
            *_corpus_plans(REFETCHED, tag="-refetched-desks", desks=True),
        )
    )


def measured_day(path: Path, measured: Path | None = None) -> Path:
    """The measured copy of a captured day when one exists, else the capture itself.

    The pinned captures under `harness-local/corpus/real/` are not rewritten (the standing
    trap): a run that measures a day writes the same name to `measured`, and the build
    prefers it, so the page composes from facts that state what its pictures are.
    """
    copy = (measured if measured is not None else MEASURED) / path.name
    return copy if copy.is_file() else path


def _edition_from_path(path: Path, *, desks: bool, preset: Preset, label: str) -> Edition:
    """One captured file as the editor's input, before the cut."""
    document = json.loads(measured_day(path).read_text())
    return Edition(
        edition_id=str(document["name"]),
        date=_day_of(document),
        pool=_real_pool(document["items"]),
        reader_name=READER,
        facts_version="corpus-1",
        preset=preset,
        label=label,
        source_desks=_day_source_desks(document)[0] if desks else None,
    )


def _edited_day(edition: Edition, tag: str) -> tuple[str, EditorialPlan, list[ItemFacts]]:
    """The same edition the station uses, with the product's cut and art route."""
    house = load_style()
    plan = edit(edition, cut_rule=house.body_cut, style=house)
    return (f"{edition.edition_id}{tag}", plan, list(edition.pool))


def _corpus_plans(
    directory: Path,
    *,
    tag: str,
    desks: bool,
    preset: Preset | None = None,
    label: str | None = None,
) -> Sequence[tuple[str, EditorialPlan, list[ItemFacts]]]:
    """One directory of captured days, each poured and edited, named for its version.

    `tag` names the version in the edition id (and so the bundle's file), `preset` is the
    reader's four choices it is cut for, and `label` is what the station prints for it. The
    default is the paper's own preset and its name, so a new family states only what differs.
    """
    chosen = PRESETS[DEFAULT_PRESET] if preset is None else preset
    named = DEFAULT_PRESET if label is None else label
    if not directory.is_dir():
        return []
    return [
        _edited_day(_edition_from_path(p, desks=desks, preset=chosen, label=named), tag)
        for p in sorted(directory.glob("*.json"))
    ]


@dataclass(frozen=True)
class OneDay:
    """One named capture: the editor's input, its cut and its facts, never a mix of days."""

    edition: Edition
    plan: EditorialPlan
    pool: list[ItemFacts]


def _one_edition(name: str, *, directory: Path, desks: bool) -> Edition:
    path = directory / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(f"the corpus has no day named {name!r} in {directory}")
    return _edition_from_path(
        path, desks=desks, preset=PRESETS[DEFAULT_PRESET], label=DEFAULT_PRESET
    )


def one_day_edition(name: str, *, directory: Path = CORPUS, desks: bool = False) -> OneDay:
    """Load exactly the named day; a probe of one day never composes the other days."""
    edition = _one_edition(name, directory=directory, desks=desks)
    _, plan, pool = _edited_day(edition, "")
    return OneDay(edition, plan, pool)


def one_day_plans(
    name: str, *, directory: Path = CORPUS, desks: bool = False
) -> Sequence[tuple[str, EditorialPlan, list[ItemFacts]]]:
    """The station's one-day shape, for callers that only need plan and facts."""
    return (_edited_day(_one_edition(name, directory=directory, desks=desks), ""),)


def _day_of(document: Mapping[str, Any]) -> date:
    """The day a corpus file is about: its window's start, or the date in its name.

    A live pool is captured outside a day window (`window.start` is null), and its file is
    named for the day it was taken: `live-2026-11-16`.
    """
    start = (document.get("window") or {}).get("start")
    if start:
        return datetime.fromisoformat(str(start)).date()
    name = str(document.get("name") or "")
    match = re.search(r"(\d{4}-\d{2}-\d{2})", name)
    if match:
        return date.fromisoformat(match.group(1))
    raise ValueError(f"the corpus file {name!r} names no day")


def _real_pool(items: Sequence[Mapping[str, Any]]) -> list[ItemFacts]:
    """One captured day's items as facts, the same way the corpus's test builds them."""
    versions = [_version(item) for item in items]
    source_pictures = source_picture_posts(versions)
    return [build_facts(version, source_pictures=source_pictures) for version in versions]


def _version(item: Mapping[str, Any]) -> StoredVersion:
    """One stored version, as the corpus file states it."""
    published = item.get("published_at")
    outlet = str(item.get("source") or "")
    return StoredVersion(
        item_id=str(item["item_id"]),
        version_id=str(item["version_id"]),
        source_id=f"src-{outlet}",
        plugin_id=str(item["plugin"]),
        type=str(item.get("kind") or "article"),
        payload=item.get("payload") or {},
        title=item.get("title"),
        url=item.get("url"),
        published_at=datetime.fromisoformat(published) if published else None,
        outlet=outlet or None,
    )


if __name__ == "__main__":
    main()
