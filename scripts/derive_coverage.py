"""Fail-closed coverage checks for the one derived-ownership manifest and its hub union."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

# why: shared docs/ledger hubs need one wave conflict owner · integration/wave
WAVE_HUB_PATHS = (
    "scripts/size_debt_reasons.json",
    "backend/vulture_whitelist.py",
    "docs/composition-packs.md",
    "docs/procedural-sections.md",
    "docs/plugins.md",
    "docs/data-model.md",
    "docs/auth-and-api.md",
    "docs/extension-seams.md",
    "docs/picture-facts.md",
    "docs/reader.md",
    "docs/tooling.md",
    "docs/third-party-assets.md",
)


def documented_generated_paths(root: Path = ROOT) -> set[str]:
    readme = root / "docs" / "README.md"
    if not readme.is_file():
        return set()
    line = next(
        (
            text
            for text in readme.read_text(encoding="utf-8").splitlines()
            if text.startswith("Generated (never edit):")
        ),
        "",
    )
    paths = {f"docs/{target}" for target in re.findall(r"\]\(([^)#]+\.md)\)", line)}
    stripped = re.sub(r"\([^)]*\)", "", line)
    paths |= {
        token
        for token in re.findall(r"`([^`]+)`", stripped)
        if token.startswith(("frontend/", "backend/", "docs/")) and (root / token).is_file()
    }
    return paths


def _split_section(path: str, text: str) -> tuple[str, str] | None:
    import derive_manifest as dm  # pyrefly: ignore[missing-import]

    markers = dm.SECTION_MARKERS.get(path)
    if not markers or len(markers) != 2:
        return None
    begin, end = markers[0], markers[1]
    if text.count(begin) != 1 or text.count(end) != 1:
        return None
    before, rest = text.split(begin, 1)
    body, after = rest.split(end, 1)
    return before + after, body


def section_hand_text(path: str, text: str) -> str | None:
    split = _split_section(path, text)
    return split[0] if split else None


def section_generated_changed(path: str, before: str, after: str) -> bool:
    one, two = _split_section(path, before), _split_section(path, after)
    return one is None or two is None or one[1] != two[1]


def manifest_problems(root: Path = ROOT) -> list[str]:
    import derive_manifest as dm  # pyrefly: ignore[missing-import]

    problems: list[str] = []
    seen: set[str] = set()
    for row in dm.OWNERSHIP:
        if row.path in seen:
            problems.append(f"duplicate ownership: {row.path}")
        seen.add(row.path)
        if row.ownership_class not in dm.CLASSES:
            problems.append(f"unknown class for {row.path}: {row.ownership_class}")
        if not (root / row.path).is_file():
            problems.append(f"owned path missing: {row.path}")
            continue
        if row.ownership_class == dm.HAND_CLASS:
            if row.writer != "source" or row.check or row.refresh:
                problems.append(f"hand path has an auto writer: {row.path}")
            continue
        if row.ownership_class == dm.UNION:
            if row.writer != "source" or row.check or row.refresh or row.pr_may_edit is not True:
                problems.append(
                    f"union path must be source-editable with wave conflict owner: {row.path}"
                )
            continue
        if not (row.writer and row.check and row.refresh):
            problems.append(f"owned path lacks writer/check/refresh: {row.path}")
        if row.ownership_class == dm.LINE and not row.line_patterns:
            problems.append(f"line path has no patterns: {row.path}")
        if row.ownership_class == dm.SECTION:
            text = (root / row.path).read_text(encoding="utf-8")
            if section_hand_text(row.path, text) is None:
                problems.append(f"section markers missing or repeated: {row.path}")
    for artifact in dm.manifest():
        for path in artifact.paths:
            row = dm.owner_for(path)
            if row is None or row.artifact != artifact.name:
                problems.append(f"artifact output unowned: {path}")
    for path in sorted(documented_generated_paths(root)):
        row = dm.owner_for(path)
        if row is None or row.ownership_class in (dm.HAND_CLASS, dm.UNION):
            problems.append(f"documented generated path not owned: {path}")
    return problems
