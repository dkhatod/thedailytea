"""Conflict disposition for the manifest: whole-derived, line-pinned, hub union, or owner stop."""

from __future__ import annotations

import difflib
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

MECHANICAL_CLASSES = frozenset({derive_manifest.TREE, derive_manifest.COMMIT_CLASS})
TRAIN_OWNED = frozenset({"STATE.md"})
MISSING = object()
TOKEN_RE = re.compile(r"\s+|\S+")


def predicted_label(path: str) -> str:
    if path in TRAIN_OWNED:
        return " (train-owned)"
    owner = derive_manifest.owner_for(path)
    if owner is None:
        return " (NOT derived)"
    if owner.ownership_class in MECHANICAL_CLASSES:
        return " (derived)"
    if owner.ownership_class == derive_manifest.LINE:
        return " (line-owned: pinned lines only)"
    if owner.ownership_class == derive_manifest.CODEGEN:
        return " (codegen: wave materializer)"
    if owner.ownership_class == derive_manifest.SECTION:
        return f" (generated section: owner {owner.owner})"
    if owner.ownership_class == derive_manifest.HAND_CLASS:
        return f" (hand-owned: {owner.owner})"
    if owner.ownership_class == derive_manifest.UNION:
        return f" (wave-owned union: {owner.owner})"
    return " (NOT derived)"


def line_conflict_pinned(tree: Path, path: str) -> bool:
    target = tree / path
    if not target.is_file():
        return False
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return conflict_text_is_pinned(path, text)


def conflict_text_is_pinned(path: str, text: str) -> bool:
    """True only when every non-empty line inside every conflict block is a pinned line."""
    patterns = derive_manifest.line_patterns(path)
    if not patterns:
        return False
    inside, saw = False, False
    for line in text.splitlines():
        if line.startswith("<<<<<<<"):
            if inside:
                return False
            inside, saw = True, True
        elif line.startswith(">>>>>>>"):
            if not inside:
                return False
            inside = False
        elif line.startswith(("|||||||", "=======")):
            if not inside:
                return False
        elif inside and line.strip() and not any(pattern.match(line) for pattern in patterns):
            return False
    return saw and not inside


def line_conflict_pinned_git(root: Path, ours: str, theirs: str, path: str) -> bool:
    """True only when the git 3-way conflict text for a line path contains pinned lines alone."""
    base_done = proc.run(("git", "merge-base", ours, theirs), cwd=root, timeout=60)
    if base_done.code != 0 or not str(base_done.stdout).strip():
        return False
    shas = {
        "ours": ours,
        "base": str(base_done.stdout).splitlines()[0].strip(),
        "theirs": theirs,
    }
    texts: dict[str, str] = {}
    for label, sha in shas.items():
        shown = proc.run(("git", "show", f"{sha}:{path}"), cwd=root, timeout=60)
        if shown.code != 0:
            return False
        texts[label] = str(shown.stdout)
    with tempfile.TemporaryDirectory() as tmp:
        files = {}
        for label, text in texts.items():
            target = Path(tmp) / label
            target.write_text(text, encoding="utf-8")
            files[label] = str(target)
        merged = proc.run(
            ("git", "merge-file", "-p", "--diff3", files["ours"], files["base"], files["theirs"]),
            cwd=root,
            timeout=60,
        )
    return 0 < merged.code < 255 and conflict_text_is_pinned(path, str(merged.stdout))


def conflict_disposition(tree: Path, path: str) -> tuple[str, str]:
    if path in TRAIN_OWNED:
        return "mechanical", "train-owned"
    owner = derive_manifest.owner_for(path)
    if owner is None:
        return "stop", "NOT derived"
    if owner.ownership_class in MECHANICAL_CLASSES:
        return "mechanical", owner.ownership_class
    if owner.ownership_class == derive_manifest.LINE:
        if line_conflict_pinned(tree, path):
            return "mechanical", "line pinned"
        return "stop", f"line hand content (owner {owner.owner})"
    if owner.ownership_class == derive_manifest.CODEGEN:
        return "stop", f"codegen (owner {owner.owner}; materialize through wave_materialize)"
    if owner.ownership_class == derive_manifest.SECTION:
        return "stop", f"section (owner {owner.owner}; regenerate with {owner.refresh})"
    if owner.ownership_class == derive_manifest.HAND_CLASS:
        return "stop", f"hand-owned (owner {owner.owner})"
    if owner.ownership_class == derive_manifest.UNION:
        return "mechanical", f"wave-owned union (owner {owner.owner})"
    return "stop", "NOT derived"


def resolve_line_pinned(tree: Path, path: str) -> int:
    target = tree / path
    try:
        lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return 1
    out: list[str] = []
    mode = "normal"
    for line in lines:
        if line.startswith("<<<<<<<"):
            mode = "ours"
        elif line.startswith("|||||||"):
            mode = "base"
        elif line.startswith("======="):
            mode = "theirs"
        elif line.startswith(">>>>>>>"):
            mode = "normal"
        elif mode in ("normal", "ours"):
            out.append(line)
    if any(line.startswith(("<<<<<<<", "|||||||", "=======", ">>>>>>>")) for line in out):
        return 1
    target.write_text("".join(out), encoding="utf-8")
    return 0


def _json_union(
    path: str, base_text: str, ours_text: str, theirs_text: str
) -> tuple[bool, str | None, str]:
    """Union a JSON object hub key by key: disjoint edits combine; same-key strings both stay."""
    try:
        base: Any = json.loads(base_text)
        ours: Any = json.loads(ours_text)
        theirs: Any = json.loads(theirs_text)
    except ValueError as exc:
        return False, None, f"{path}: unreadable JSON hub ({exc})"
    if not all(isinstance(one, dict) for one in (base, ours, theirs)):
        return False, None, f"{path}: JSON hub is not an object"
    order = list(base) + sorted(key for key in (set(ours) | set(theirs)) if key not in base)
    merged: dict[str, Any] = {}
    for key in order:
        base_value = base.get(key, MISSING)
        ours_value = ours.get(key, MISSING)
        theirs_value = theirs.get(key, MISSING)
        if ours_value == theirs_value:
            value = ours_value
        elif ours_value == base_value:
            value = theirs_value
        elif theirs_value == base_value:
            value = ours_value
        elif (
            ours_value is not MISSING
            and theirs_value is not MISSING
            and isinstance(ours_value, str)
            and isinstance(theirs_value, str)
        ):
            value = f"{ours_value} | {theirs_value}"
        else:
            return False, None, f"{path}: conflicting values for {key!r}"
        if value is not MISSING:
            merged[key] = value
    return True, json.dumps(merged, indent=2) + "\n", ""


def _tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def _side_edits(base: str, side: str) -> list[tuple[int, int, list[str]]]:
    base_tokens, side_tokens = _tokens(base), _tokens(side)
    edits: list[tuple[int, int, list[str]]] = []
    matcher = difflib.SequenceMatcher(None, base_tokens, side_tokens, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            edits.append((i1, i2, side_tokens[j1:j2]))
    return edits


def _overlaps(first: tuple[int, int, list[str]], second: tuple[int, int, list[str]]) -> bool:
    s1, e1, _ = first
    s2, e2, _ = second
    if s1 == e1 and s2 == e2:
        return s1 == s2
    if s1 == e1:
        return s2 < s1 < e2
    if s2 == e2:
        return s1 < s2 < e1
    return max(s1, s2) < min(e1, e2)


def _text_union(base: str, ours: str, theirs: str) -> tuple[bool, str | None, str]:
    """Union disjoint token edits and same-position insertions; refuse overlapping edits."""
    base_tokens = _tokens(base)
    events: list[tuple[str, tuple[int, int, list[str]]]] = [
        ("o", edit) for edit in _side_edits(base, ours)
    ] + [("t", edit) for edit in _side_edits(base, theirs)]
    events.sort(key=lambda item: (item[1][0], 0 if item[1][0] == item[1][1] else 1, item[0]))
    clusters: list[dict[str, Any]] = []
    for side, edit in events:
        placed = False
        for cluster in clusters:
            if any(_overlaps(edit, other) for _, other in cluster["events"]):
                cluster["events"].append((side, edit))
                cluster["start"] = min(cluster["start"], edit[0])
                cluster["end"] = max(cluster["end"], edit[1])
                placed = True
                break
        if not placed:
            clusters.append({"events": [(side, edit)], "start": edit[0], "end": edit[1]})
    changed = True
    while changed:
        changed = False
        for index, first in enumerate(clusters):
            for later in clusters[index + 1 :]:
                if any(
                    _overlaps(one, two) for _, one in first["events"] for _, two in later["events"]
                ):
                    first["events"].extend(later["events"])
                    first["start"] = min(first["start"], later["start"])
                    first["end"] = max(first["end"], later["end"])
                    clusters.remove(later)
                    changed = True
                    break
            if changed:
                break
    clusters.sort(key=lambda cluster: (cluster["start"], cluster["end"]))
    out: list[str] = []
    cursor = 0
    for cluster in clusters:
        events = cluster["events"]
        if {side for side, _ in events} == {"o", "t"} and any(
            start != end for _, (start, end, _replacement) in events
        ):
            return (
                False,
                None,
                "overlapping text edits on a non-empty base span "
                f"(tokens {cluster['start']}..{cluster['end']})",
            )
        out.extend(base_tokens[cursor : cluster["start"]])
        ours_tokens: list[str] = []
        theirs_tokens: list[str] = []
        ordered = sorted(
            cluster["events"],
            key=lambda item: (item[1][0], item[1][1], item[0]),
        )
        for side, (_start, _end, replacement) in ordered:
            (ours_tokens if side == "o" else theirs_tokens).extend(replacement)
        if ours_tokens == theirs_tokens:
            out.extend(ours_tokens)
        else:
            out.extend(ours_tokens)
            out.extend(theirs_tokens)
        cursor = cluster["end"]
    out.extend(base_tokens[cursor:])
    return True, "".join(out), ""


def union_merge(
    path: str,
    base: str | None,
    ours: str | None,
    theirs: str | None,
) -> tuple[bool, str | None, str]:
    """Deterministically union a wave-owned hub; same-key/value ledger conflicts refuse.

    A hub is owned by integration/wave only at the conflict merge: source PRs stay editable, each
    side's addition is preserved, and the wave tip is the fold over the frozen base and PR heads.
    """
    if ours == base:
        return True, theirs, ""
    if theirs == base:
        return True, ours, ""
    if ours == theirs:
        return True, ours, ""
    if base is None or ours is None or theirs is None:
        return False, None, f"{path}: one side deleted the hub while another changed it"
    if path.endswith(".json"):
        return _json_union(path, base, ours, theirs)
    ok, text, why = _text_union(base, ours, theirs)
    if not ok:
        return False, None, f"{path}: {why}"
    return True, text, ""


def resolve_wave_union(tree: Path, path: str) -> int:
    """Resolve a union-class conflict in a land-train merge from the index stages :1:, :2:, :3:."""

    def stage(number: int) -> str | None:
        done = proc.run(("git", "show", f":{number}:{path}"), cwd=tree, timeout=60)
        return str(done.stdout) if done.code == 0 else None

    ok, text, _why = union_merge(path, stage(1), stage(2), stage(3))
    if not ok:
        return 1
    target = tree / path
    if text is None:
        target.unlink(missing_ok=True)
    else:
        target.write_text(text, encoding="utf-8")
    return 0
