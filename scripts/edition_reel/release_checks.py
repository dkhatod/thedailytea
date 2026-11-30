"""Release-page checks on the plan the reader draws.

The loop's generic checks cover contrast and dev words. These four cover the Watching
promise: every routed show prints a title, its numeral agrees with its own band, text
does not collide, and no printed air date is later than the morning. A 100% crop is
the pixel half of the proof; these rows are the plan half.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

_MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}
_DATE = re.compile(r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b")
_EPISODE = re.compile(r"\bEp\s+(\d+)")


def _franchise(primitive: dict[str, Any]) -> str:
    parts = str(primitive.get("group_id") or "").split(":")
    return ":".join(parts[1:3]) if len(parts) >= 3 else ""


def _words(primitive: dict[str, Any]) -> str:
    return " ".join(str(line.get("text") or "") for line in primitive.get("lines") or ())


def _box(primitive: dict[str, Any]) -> tuple[int, int, int, int] | None:
    keys = ("x_px", "y_px", "w_px", "h_px")
    if not all(isinstance(primitive.get(key), (int, float)) for key in keys):
        return None
    return tuple(int(primitive[key]) for key in keys)  # type: ignore[return-value]


def _edition_day(plan: dict[str, Any], day: str) -> date | None:
    """A scenario stem has no date; its plan's edition id still states one."""
    for source in (day, str(plan.get("edition_id") or "")):
        match = re.search(r"\d{4}-\d{2}-\d{2}", source)
        if match:
            return date.fromisoformat(match.group(0))
    return None


def _watching(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        page for page in plan.get("pages", []) if str(page.get("section", "")).startswith("watch")
    ]


def _row(check: str, failures: list[str], detail: str) -> dict[str, Any]:
    return {
        "check": check,
        "status": "FAIL" if failures else "PASS",
        "detail": "; ".join(failures) if failures else detail,
    }


def release_rows(
    plan: dict[str, Any], day: str, frame_px: int | None = None
) -> list[dict[str, Any]]:
    """Five checks, skipped honestly when the day printed no Watching page."""
    pages = _watching(plan)
    if not pages:
        return [
            _row(check, [], f"no Watching page on {day}")
            for check in (
                "routed_titles_print",
                "numeral_matches_band",
                "release_text_no_overlap",
                "no_future_episode",
                "release_foot_field",
            )
        ]
    title_failures: list[str] = []
    numeral_failures: list[str] = []
    art_owners: dict[str, set[str]] = {}
    overlap_failures: list[str] = []
    future_failures: list[str] = []
    field_failures: list[str] = []
    edition = _edition_day(plan, day)
    shown = 0
    for page in pages:
        primitives = [one for one in page.get("primitives", []) if isinstance(one, dict)]
        franchises = {_franchise(one) for one in primitives if _franchise(one)}
        shown += len(franchises)
        for franchise in franchises:
            titles = [
                one
                for one in primitives
                if _franchise(one) == franchise and one.get("role") == "title" and _words(one)
            ]
            if not titles:
                title_failures.append(f"p{page.get('n')} {franchise} has no printed title")
        for one in primitives:
            src = one.get("src")
            if src and _franchise(one):
                art_owners.setdefault(str(src), set()).add(_franchise(one))
        for numeral in (one for one in primitives if one.get("role") == "numeral"):
            franchise = _franchise(numeral)
            if not franchise:
                # Section-head numerals are typography, not a band's episode.
                continue
            band = next(
                (
                    one
                    for one in primitives
                    if _franchise(one) == franchise and _EPISODE.search(_words(one))
                ),
                None,
            )
            number = "".join(line.get("text") or "" for line in numeral.get("lines") or ())
            if band is None or not number.isdigit():
                numeral_failures.append(f"p{page.get('n')} {franchise} has no bound band")
                continue
            # A range prints its first and last episode; the numeral cuts the last.
            episode_words = _words(band).split("\u00b7")[0]
            band_number = max(int(value) for value in re.findall(r"\d+", episode_words))
            src = str(numeral.get("src") or "")
            owners = art_owners.get(src, set()) - {franchise}
            if int(number) != int(band_number) or not src or owners:
                numeral_failures.append(
                    f"p{page.get('n')} {franchise}: Ep {number} vs band {band_number}"
                )
        texts = [
            one for one in primitives if one.get("type") == "text" and one.get("role") != "numeral"
        ]
        foot = next((one for one in texts if one.get("role") in ("credit", "folio")), None)
        foot_box = _box(foot) if foot is not None else None
        for index, first in enumerate(texts):
            first_box = _box(first)
            if first_box is None:
                continue
            furniture = first.get("role") in ("credit", "folio")
            if foot_box and not furniture and first_box[1] + first_box[3] > foot_box[1] + 2:
                overlap_failures.append(f"p{page.get('n')} {first.get('role')} crosses the foot")
            for second in texts[index + 1 :]:
                second_box = _box(second)
                if second_box is None:
                    continue
                overlap = min(first_box[0] + first_box[2], second_box[0] + second_box[2]) - max(
                    first_box[0], second_box[0]
                )
                drop = min(first_box[1] + first_box[3], second_box[1] + second_box[3]) - max(
                    first_box[1], second_box[1]
                )
                if overlap > 2 and drop > 2:
                    overlap_failures.append(
                        f"p{page.get('n')} {first.get('role')} over {second.get('role')}"
                    )
        foot_y = min(
            (
                one["y_px"]
                for one in primitives
                if one.get("role") in ("credit", "folio") and "y_px" in one
            ),
            default=frame_px or 0,
        )
        content_bottom = max(
            (
                one.get("y_px", 0) + one.get("h_px", 0)
                for one in primitives
                if one.get("role") not in ("credit", "folio", "ground")
            ),
            default=0,
        )
        if frame_px and foot_y - content_bottom > 0.25 * frame_px:
            field_failures.append(
                f"p{page.get('n')} {foot_y - content_bottom} px field > 25% of {frame_px}"
            )
        if edition is not None:
            for primitive in texts:
                for day_number, month in _DATE.findall(_words(primitive)):
                    year = edition.year
                    if _MONTHS[month] < edition.month - 6:
                        year += 1
                    printed = date(year, _MONTHS[month], int(day_number))
                    if printed > edition:
                        future_failures.append(
                            f"p{page.get('n')} prints {printed.isoformat()} after {edition}"
                        )
    return [
        _row("routed_titles_print", title_failures, f"{shown} franchise(s), every title printed"),
        _row(
            "numeral_matches_band",
            numeral_failures,
            "every numeral equals its own band episode and art",
        ),
        _row("release_text_no_overlap", overlap_failures, "no text collision or foot crossing"),
        _row("no_future_episode", future_failures, f"no printed date after {edition}"),
        _row(
            "release_foot_field",
            field_failures,
            f"no empty field over 25% of {frame_px} px",
        ),
    ]
