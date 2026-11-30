"""The single source-chrome classifier, driven by one JSON rule file.

The rules name URL, alt and pixel facts. A destructive refusal needs two independent
facts where the address alone is ambiguous (a named portrait in an author path, or an
avatar filename on a square picture); the file states those as `requires`. The first
matching row wins, so a headshot is never reported as a broken file.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

from app.curated.contracts.blocks import Picture
from app.curated.contracts.picture_chrome_rules import PictureChromeRule, PictureChromeRules
from app.curated.contracts.picture_facts import (
    MIN_PICTURE_PX,
    PictureAffordance,
    data_uri_px,
    of,
)

AUTHOR_PORTRAIT = re.compile(
    r"^\s*(?:photo|portrait|headshot|picture|avatar|byline\s+photo)\s+(?:of|by)\b",
    re.IGNORECASE,
)
FURNITURE_ALT = re.compile(
    r"^\s*(?:listing\s+image|image\s+for|logo|icon|avatar|badge)\b",
    re.IGNORECASE,
)
AVATAR_FILE = re.compile(r"[-_]avatar\.(?:png|jpe?g|webp|gif)$", re.IGNORECASE)
STAFF_PORTRAIT_FILE = re.compile(r"/[A-Z][A-Z0-9_]*BLURPLE\.(?:jpe?g|png|webp)$")


def is_author_portrait(label: str | None) -> bool:
    """Whether a picture's own alt says it is the writer's face."""
    return bool(label and AUTHOR_PORTRAIT.match(label))


def is_furniture_alt(label: str | None) -> bool:
    """Whether a picture's own alt says it is the page's furniture."""
    return bool(label and FURNITURE_ALT.match(label))


def is_source_chrome_picture(
    picture: Picture, *, alt: str | None = None, maker: str | None = None
) -> bool:
    """Whether the one classifier refuses this picture as author or source chrome."""
    return classify(picture, alt=alt, maker=maker).refusal in (
        "author_image",
        "source_chrome",
    )


@lru_cache(maxsize=1)
def load_rules() -> PictureChromeRules:
    """The one file-backed rule set, read once per process."""
    path = Path(__file__).with_name("picture_chrome.json")
    return PictureChromeRules.model_validate_json(path.read_text(encoding="utf-8"))


def _name_key(value: str) -> str:
    apostrophes = str.maketrans("\u2018\u2019\u02bc", "'''")
    folded = unicodedata.normalize("NFKC", value).translate(apostrophes)
    return " ".join(folded.casefold().split())


def classify(
    picture: Picture,
    *,
    alt: str | None = None,
    maker: str | None = None,
    rules: PictureChromeRules | None = None,
    min_px: int = MIN_PICTURE_PX,
) -> PictureAffordance:
    """The one refusal this picture earns, or `None` when it is a work of art.

    Measured rules come last: a headshot pays for its address, never for a decode the run
    refused. The picture's own recorded measurement vouches for the facts; nothing here
    guesses a size or a hue it was not given.
    """
    chosen = rules or load_rules()
    for rule in chosen.rules:
        if _matches(rule, picture, alt=alt, maker=maker, rules=chosen, min_px=min_px, depth=0):
            return PictureAffordance(
                usable_work_art=False,
                refusal=rule.refusal,
                measured=picture.facts.affordance.measured,
            )
    return picture.facts.affordance


def _matches(
    rule: PictureChromeRule,
    picture: Picture,
    *,
    alt: str | None,
    maker: str | None,
    rules: PictureChromeRules,
    min_px: int,
    depth: int,
) -> bool:
    if depth > 1:
        return False
    for require in rule.requires:
        if require == "maker_in_alt":
            if not alt or not maker or _name_key(alt) != _name_key(maker):
                return False
        elif require == "square":
            capacity = of(picture).capacity
            if capacity.px_w is None or capacity.px_h is None or capacity.px_w != capacity.px_h:
                return False
        else:
            nested = next((one for one in rules.rules if one.id == require), None)
            if nested is None or not _matches(
                nested, picture, alt=alt, maker=maker, rules=rules, min_px=min_px, depth=depth + 1
            ):
                return False

    capacity = of(picture).capacity
    url = (picture.url or "").strip()
    parts = urlsplit(url)
    path = unquote(parts.path)
    file_name = path.rsplit("/", 1)[-1]
    host = (parts.hostname or "").casefold()
    ratio = (
        max(capacity.px_w, capacity.px_h) / min(capacity.px_w, capacity.px_h)
        if capacity.px_w and capacity.px_h
        else 0.0
    )
    values = {
        "url": url,
        "url_host": host,
        "url_path": path.casefold(),
        "file_name": file_name,
        "alt": (alt or "").casefold(),
        "near_min_px": min(capacity.px_w, capacity.px_h)
        if capacity.px_w and capacity.px_h
        else None,
        "strip_ratio": ratio,
        "square": capacity.px_w is not None and capacity.px_w == capacity.px_h,
        "data_uri": url,
        "missing": picture.facts.affordance.refusal == "missing_file",
        "contrast": capacity.contrast,
        "max_px": max(capacity.px_w or 0, capacity.px_h or 0)
        if capacity.sharpness is None and capacity.contrast is None
        else 0,
    }
    return _match(rule, values[rule.field], min_px)


def _match(rule: PictureChromeRule, value: object, min_px: int) -> bool:
    match = rule.match
    if match == "author_portrait":
        return bool(isinstance(value, str) and AUTHOR_PORTRAIT.match(value))
    if match == "true":
        return value is True
    if match == "unreadable":
        if not isinstance(value, str) or not value.casefold().startswith("data:"):
            return False
        pixels = data_uri_px(value.casefold())
        return pixels is None or min(pixels) <= min_px
    if match == "contains":
        text = str(value).casefold()
        return any(str(candidate).casefold() in text for candidate in rule.values)
    if match == "segment":
        parts = {part for part in re.split(r"[/?]", str(value).casefold()) if part}
        return any(str(candidate).strip("/").casefold() in parts for candidate in rule.values)
    if match in ("regex", "regex_alt"):
        flags = re.IGNORECASE if match == "regex_alt" else 0
        return any(re.search(str(pattern), str(value), flags) for pattern in rule.values)
    if value is None or not rule.values:
        return False
    if not isinstance(value, (int, float)):
        return False
    number = float(value)
    threshold = float(rule.values[0])
    if match == "near_min_px":
        threshold = min(threshold, min_px)
    if match == "below":
        return number < threshold
    if match == "above":
        return number > threshold
    if match == "at_least":
        return number >= threshold
    return False
