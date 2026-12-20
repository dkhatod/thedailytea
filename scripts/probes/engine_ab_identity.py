from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PageChange:
    n: int
    kind: str
    text: str
    space: tuple[Any, Any] = (None, None)
    a_n: int | None = None
    b_n: int | None = None
    identity: str = ""


@dataclass(frozen=True)
class PageIdentity:
    role: str
    desk: str
    section: str
    feature: tuple[str, ...]
    ordinal: int

    def label(self) -> str:
        feature = ",".join(one[:8] for one in self.feature) or "-"
        return (
            f"{self.role or 'page'}|{self.desk or '-'}|{self.section or '-'}|"
            f"{feature}#{self.ordinal}"
        )


def _identity_parts(page: dict[str, Any]) -> tuple[str, str, str, tuple[str, ...]]:
    feats = tuple(sorted(str(one) for one in (page.get("feats") or ())))
    if not feats:
        feats = tuple(
            sorted(
                {
                    str(one.get("item_id"))
                    for one in (page.get("blocks") or ())
                    if one.get("item_id")
                }
            )
        )
    return (
        str(page.get("role") or ""),
        str(page.get("desk") or ""),
        str(page.get("section") or ""),
        feats,
    )


def _page_number(page: dict[str, Any]) -> int:
    return int(page.get("n") or 0)


def _normalized_page(page: dict[str, Any]) -> dict[str, Any]:
    copy = {
        key: value
        for key, value in page.items()
        if key not in ("n", "refs", "reasons", "finding", "slack_px")
    }
    number = str(page.get("n") or "")
    contents = str(page.get("role") or "") == "contents"
    primitives = []
    for primitive in page.get("primitives") or ():
        one = dict(primitive)
        lines = one.get("lines")
        if lines:
            role = str(one.get("role") or "")
            changed = []
            for line in lines:
                item = dict(line)
                content = str(item.get("text") or "")
                if (role == "folio" and content == number) or (contents and content.isdigit()):
                    item["text"] = "{n}"
                changed.append(item)
            one["lines"] = changed
        primitives.append(one)
    copy["primitives"] = primitives
    return copy


def _content_key(page: dict[str, Any]) -> str:
    return json.dumps(_normalized_page(page), sort_keys=True, separators=(",", ":"), default=str)


def _grouped_pages(
    pages: Sequence[dict[str, Any]],
) -> dict[tuple[str, str, str, tuple[str, ...]], list[tuple[PageIdentity, dict[str, Any]]]]:
    grouped: dict[
        tuple[str, str, str, tuple[str, ...]], list[tuple[PageIdentity, dict[str, Any]]]
    ] = {}
    for page in pages:
        parts = _identity_parts(page)
        ordinal = len(grouped.get(parts, ())) + 1
        grouped.setdefault(parts, []).append((PageIdentity(*parts, ordinal), page))
    return grouped


def _story_count(page: dict[str, Any]) -> int:
    seen: set[str] = set()
    for primitive in page.get("primitives") or ():
        for key in ("item_id", "picture_item_id"):
            one = primitive.get(key)
            if one:
                seen.add(str(one))
    return len(seen)


def _identity_pair(
    left: tuple[PageIdentity, dict[str, Any]],
    right: tuple[PageIdentity, dict[str, Any]],
    classifier: Callable[..., PageChange],
) -> PageChange:
    left_identity, left_page = left
    right_identity, right_page = right
    left_n, right_n = _page_number(left_page), _page_number(right_page)
    label = left_identity.label()
    if right_identity.label() != label:
        label = f"{label} → {right_identity.label()}"
    row = classifier(_normalized_page(left_page), _normalized_page(right_page), n=right_n)
    if row.kind == "identical":
        if left_n == right_n:
            return PageChange(
                right_n,
                "identical",
                f"same identity and page number: {label}; {row.text}",
                a_n=left_n,
                b_n=right_n,
                identity=label,
            )
        return PageChange(
            right_n,
            "page_moved",
            f"same content moved from page {left_n} to {right_n}: {label}",
            a_n=left_n,
            b_n=right_n,
            identity=label,
        )
    content = f"{row.text}; {label}"
    if left_n != right_n:
        content = f"page {left_n} → {right_n}; {content}"
    return PageChange(
        right_n if right_n else left_n,
        row.kind,
        content,
        a_n=left_n,
        b_n=right_n,
        identity=label,
    )


def _added(identity: PageIdentity, page: dict[str, Any]) -> PageChange:
    n = _page_number(page)
    label = identity.label()
    return PageChange(
        n,
        "page_added",
        f"this page exists only here: {label}; {_story_count(page)} stories, "
        f"{len(page.get('primitives') or ())} primitives",
        a_n=None,
        b_n=n,
        identity=label,
    )


def _removed(identity: PageIdentity, page: dict[str, Any]) -> PageChange:
    n = _page_number(page)
    label = identity.label()
    return PageChange(
        n,
        "page_removed",
        f"this page exists only in the first paper: {label}; {_story_count(page)} stories, "
        f"{len(page.get('primitives') or ())} primitives",
        a_n=n,
        b_n=None,
        identity=label,
    )


def _ambiguous(
    left: Sequence[tuple[PageIdentity, dict[str, Any]]],
    right: Sequence[tuple[PageIdentity, dict[str, Any]]],
) -> list[PageChange]:
    rows = []
    for identity, page in left:
        n = _page_number(page)
        rows.append(
            PageChange(
                n,
                "page_ambiguous",
                f"identity {identity.label()} cannot pair: {len(left)} before and {len(right)} "
                "after pages share it without matching content; this before page stays unpaired",
                a_n=n,
                b_n=None,
                identity=identity.label(),
            )
        )
    for identity, page in right:
        n = _page_number(page)
        rows.append(
            PageChange(
                n,
                "page_ambiguous",
                f"identity {identity.label()} cannot pair: {len(left)} before and {len(right)} "
                "after pages share it without matching content; this after page stays unpaired",
                a_n=None,
                b_n=n,
                identity=identity.label(),
            )
        )
    return rows


def _match_identity_group(
    left: Sequence[tuple[PageIdentity, dict[str, Any]]],
    right: Sequence[tuple[PageIdentity, dict[str, Any]]],
    classifier: Callable[..., PageChange],
) -> list[PageChange]:
    if len(left) == 1 and len(right) == 1:
        return [_identity_pair(left[0], right[0], classifier)]
    left_keys = [_content_key(page) for _, page in left]
    right_keys = [_content_key(page) for _, page in right]
    used_left: set[int] = set()
    used_right: set[int] = set()
    rows: list[PageChange] = []
    for key in sorted(set(left_keys) & set(right_keys)):
        li = [i for i, one in enumerate(left_keys) if one == key and i not in used_left]
        ri = [j for j, one in enumerate(right_keys) if one == key and j not in used_right]
        for i, j in zip(li, ri, strict=False):
            used_left.add(i)
            used_right.add(j)
            rows.append(_identity_pair(left[i], right[j], classifier))
    rem_left = [left[i] for i in range(len(left)) if i not in used_left]
    rem_right = [right[j] for j in range(len(right)) if j not in used_right]
    if rem_left and rem_right:
        if len(rem_left) == 1 and len(rem_right) == 1:
            rows.append(_identity_pair(rem_left[0], rem_right[0], classifier))
        else:
            rows.extend(_ambiguous(rem_left, rem_right))
    else:
        rows.extend(_removed(identity, page) for identity, page in rem_left)
        rows.extend(_added(identity, page) for identity, page in rem_right)
    return rows


def classify_identity(
    before: Sequence[dict[str, Any]],
    after: Sequence[dict[str, Any]],
    classifier: Callable[..., PageChange],
) -> list[PageChange]:
    left = _grouped_pages(before)
    right = _grouped_pages(after)
    rows: list[PageChange] = []
    seen: set[tuple[str, str, str, tuple[str, ...]]] = set()
    for pages in (after, before):
        for page in pages:
            key = _identity_parts(page)
            if key in seen:
                continue
            seen.add(key)
            rows.extend(_match_identity_group(left.get(key, []), right.get(key, []), classifier))
    rows.sort(
        key=lambda row: (
            row.b_n if row.b_n is not None else (row.a_n if row.a_n is not None else row.n),
            0 if row.b_n is not None else 1,
            row.a_n if row.a_n is not None else 0,
            row.kind,
        )
    )
    return rows
