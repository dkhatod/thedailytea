"""The repo tree is a context layer: every `CONTEXT.md` stays true to the template and the tree.

`docs/agent-context/README.md` owns the convention (`path = <layer>/<role>`, a `CONTEXT.md`
beside the directory in the `docs/agent-context/TEMPLATE.md` shape). A context file that loses a
section, names a path that moved, or sits beside a directory the index forgot is a reader sent to
a dead end, so this gate listens to the three facts a doc cannot assert for itself:

- a context file keeps every heading and metadata line the template carries, in the template order;
- every repository path it names (and the index names) exists, and a `::symbol` is defined there;
- the directories the index lists are exactly the directories that carry a `CONTEXT.md`.

What it cannot see: whether the prose is still the right summary of the code. It proves the pointer
resolves, never that the contract in the section still describes today's behaviour.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import check_doc_citations as citations  # noqa: E402

INDEX = ROOT / "docs" / "agent-context" / "README.md"
TEMPLATE = ROOT / "docs" / "agent-context" / "TEMPLATE.md"
SKIP = {".git", ".venv", "node_modules", "harness-local", "__pycache__", ".cache", "dist", "build"}
BACKTICK = re.compile(r"`([^`\n]+)`")
HEADING = re.compile(r"^## (.+?)\s*$", re.M)
LINE_NUMBER = re.compile(r":\d+(?:-\d+)?$")
SUFFIXES = (
    ".py",
    ".md",
    ".toml",
    ".json",
    ".jsonl",
    ".svelte",
    ".ts",
    ".yml",
    ".yaml",
    ".sh",
    ".onnx",
)


def _context_files() -> list[Path]:
    return sorted(
        path
        for path in ROOT.rglob("CONTEXT.md")
        if path.is_file() and not SKIP & set(path.relative_to(ROOT).parts)
    )


def _index_rows() -> list[tuple[str, str]]:
    text = INDEX.read_text(encoding="utf-8")
    section = text.split("## Layers", 1)[1].split("\n## ", 1)[0]
    rows: list[tuple[str, str]] = []
    for line in section.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 2 or set(cells[0]) <= {"-", ":"} or cells[0].lower().startswith("layer"):
            continue
        row = [BACKTICK.search(cell) for cell in cells[:2]]
        assert all(row), f"index row must name its layer and context file in backticks: {line}"
        rows.append((row[0].group(1), row[1].group(1)))
    return rows


def _template() -> tuple[str, list[str], list[str]]:
    text = TEMPLATE.read_text(encoding="utf-8")
    first = text.splitlines()[0]
    assert first.startswith("# Subsystem:"), first
    metadata = [
        line.split(":", 1)[0] + ":"
        for line in text.splitlines()
        if line.split(":", 1)[0] in {"Last verified against", "Relevant code"}
    ]
    return first, metadata, HEADING.findall(text)


def _path_tokens(text: str) -> list[str]:
    found: list[str] = []
    for raw in BACKTICK.findall(text):
        token = raw.strip()
        if not token or any(ch in token for ch in " <>*?=$|\"'(),…"):
            continue
        base = LINE_NUMBER.sub("", token.split("::", 1)[0]).rstrip("/")
        if base == "Makefile" or "/" in base or base.endswith(SUFFIXES):
            found.append(token)
    return found


def _check_token(token: str, where: str) -> None:
    path_part, _, symbol = token.partition("::")
    path_part = LINE_NUMBER.sub("", path_part).rstrip("/")
    path = ROOT / path_part
    assert path.exists(), f"{where}: names `{token}` but {path_part} does not exist"
    if path_part == "Makefile" and symbol:
        targets = citations._targets(ROOT) or set()
        assert symbol in targets, (
            f"{where}: names `{token}` but the Makefile has no target {symbol}"
        )
    elif symbol:
        assert path.is_file(), f"{where}: `{token}` puts a symbol on a directory"
        assert citations._defines(path.read_text(encoding="utf-8", errors="replace"), symbol), (
            f"{where}: names `{token}` but {path_part} does not define {symbol}"
        )


def test_index_lists_exactly_the_directories_that_carry_a_context_file() -> None:
    assert INDEX.is_file(), f"missing index {INDEX.relative_to(ROOT)}"
    rows = _index_rows()
    listed = {context for _layer, context in rows}
    found = {path.relative_to(ROOT).as_posix() for path in _context_files()}
    assert found, "no CONTEXT.md files exist on the tree"
    assert listed == found, f"index lists {sorted(listed)}, tree has {sorted(found)}"
    for layer, context in rows:
        assert layer.endswith("/"), f"index layer must be a directory: {layer}"
        assert context == f"{layer}CONTEXT.md", f"{context} is not beside {layer}"
        assert (ROOT / layer).is_dir(), f"index lists a layer that is not a directory: {layer}"


def test_every_context_file_keeps_the_template_headings() -> None:
    _first, metadata, headings = _template()
    paths = _context_files()
    assert paths, "no CONTEXT.md files exist on the tree"
    for path in paths:
        where = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines and lines[0].startswith("# Subsystem: "), (
            f"{where}: first line is not the template H1"
        )
        assert lines[0].removeprefix("# Subsystem: ").strip() not in {"", "<name>"}, (
            f"{where}: empty subsystem"
        )
        for key in metadata:
            match = next((line for line in lines if line.startswith(key)), None)
            assert match and match.split(":", 1)[1].strip() not in {"", "<" + key.lower() + ">"}, (
                f"{where}: missing a filled `{key}` line"
            )
        found = HEADING.findall(text)
        assert found == headings, f"{where}: headings {found} differ from template {headings}"
        for heading in headings:
            section = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
            assert any(
                line.strip() and not line.startswith("#") for line in section.splitlines()
            ), f"{where}: section `## {heading}` is empty"


def test_every_path_named_by_a_context_file_or_the_index_exists() -> None:
    for path in [*_context_files(), INDEX]:
        where = path.relative_to(ROOT).as_posix()
        for token in _path_tokens(path.read_text(encoding="utf-8")):
            _check_token(token, where)
