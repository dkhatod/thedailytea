"""The repo tree is a context layer: every `CONTEXT.md` stays true to the template and the tree.

`docs/agent-context/README.md` owns the convention (`path = <layer>/<role>`, a `CONTEXT.md`
beside the directory in the `docs/agent-context/TEMPLATE.md` shape). A context file that loses a
section, names a path that moved, or sits beside a directory the index forgot is a reader sent to
a dead end, so this gate listens to the facts a doc cannot assert for itself:

- a context file keeps every heading and metadata line the template carries, in the template order;
- every path it names (and the index names) exists, and a `::symbol` is defined there —
  subject to the filter `_path_tokens` documents (tokens with punctuation/glob characters and
  bare names without a listed suffix are skipped by design). A token with a `/` is a repository
  path from the root; a bare filename (`walk.py`) is one too when the root has it
  (`pyproject.toml`) or beside the context file (`backend/app/composition/walk.py`); a
  shorthanded directory (`flow/`) is read from the root and so fails until it is spelled out;
- the directories the index lists are exactly the directories that carry a `CONTEXT.md`;
- no context file or the index contains a phrase from the deny list of root-owned rules
  (`AGENTS.md` "Non-negotiable contracts"); it points at the owner instead. The list is five
  short phrases, not a proof that a paraphrase is absent.

What it cannot see: whether the prose is still the right summary of the code, or whether a
paraphrase of a root rule is still a copy. It proves the pointer resolves, never that the contract
in the section still describes today's behaviour.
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
TOP_LEVEL = {"Makefile", "AGENTS.md", "pyproject.toml"}
#: A dotted token is a filename only when its suffix is one of these; a bare dotted word
#: (`app.features`, `self.user_id`) is prose about a module attribute, not a path.
FILE_SUFFIXES = {".py", ".md", ".json", ".toml", ".ts", ".svelte", ".yml", ".yaml", ".sql", ".tsv"}
#: The family name the convention itself defines, so it names a kind of file, not one of them.
FAMILY = {"CONTEXT.md"}
#: Sentences `AGENTS.md` owns; found verbatim in a `CONTEXT.md` they are a second home for a rule.
ROOT_OWNED = (
    "append-only",
    "Never log secrets",
    "404, not 403",
    "{kind, code, params}",
    "Plugins import only the SDK",
)
#: A count of the tree in prose has no owner and drifts the moment a file moves (ADR-0196 rule 2:
#: a claim a gate does not pin is dropped or becomes a pointer). The stale example was "176 tracked
#: files, 141 top-level entries" for a directory that had 175 and 138. A count the gate can read
#: from its owner is written as the command, not the number.
TREE_COUNT = re.compile(
    r"\b\d[\d,]*\s+(?:tracked\s+|top-level\s+)?(?:files?|lines?|entries|components?|modules?|rows?)\b",
    re.I,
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
        layer, context = (BACKTICK.search(cell) for cell in cells[:2])
        assert layer and context, (
            f"index row must name its layer and context file in backticks: {line}"
        )
        rows.append((layer.group(1), context.group(1)))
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
    """Backticked tokens this gate treats as paths, and what it deliberately skips.

    Skipped classes: any token containing a character in ` <>*?=$|"'(),…` (a glob, a call
    like `available()`, a quoted alternative, an assignment, an ellipsis); the family name
    `CONTEXT.md`; and a bare dotted token whose suffix is not in `FILE_SUFFIXES` (so
    `app.features` is module prose, not a file, and `*.onnx` is caught by the character
    rule). A token survives when it contains `/`, is a `TOP_LEVEL` name, or ends in a
    listed suffix; `_check_token` then resolves `/`-tokens from the repository root and
    bare names from the root or beside the context file.
    """
    found: list[str] = []
    for raw in BACKTICK.findall(text):
        token = raw.strip()
        if not token or any(ch in token for ch in " <>*?=$|\"'(),…"):
            continue
        base = LINE_NUMBER.sub("", token.split("::", 1)[0])
        if not base or base in FAMILY:
            continue
        if base in TOP_LEVEL or "/" in base or Path(base).suffix in FILE_SUFFIXES:
            found.append(token)
    return found


def _check_token(token: str, where: str, here: Path) -> None:
    path_part, _, symbol = token.partition("::")
    path_part = LINE_NUMBER.sub("", path_part)
    bare = "/" not in path_part
    path = ROOT / path_part.rstrip("/")
    if not path.exists() and bare:
        path = here / path_part
    assert path.exists(), f"{where}: names `{token}` but {path_part} does not exist"
    path_part = path.relative_to(ROOT).as_posix()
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
            _check_token(token, where, path.parent)


def test_no_context_file_copies_a_rule_the_repository_root_owns() -> None:
    for path in [*_context_files(), INDEX]:
        where = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        for phrase in ROOT_OWNED:
            assert phrase not in text, (
                f"{where}: copies AGENTS.md's `{phrase}`; point at AGENTS.md instead"
            )


def test_no_context_file_or_index_states_an_unowned_tree_count() -> None:
    """A number about the tree rots with the tree; name its owner (a command or constant) or drop it."""
    for path in [*_context_files(), INDEX]:
        where = path.relative_to(ROOT).as_posix()
        found = TREE_COUNT.findall(path.read_text(encoding="utf-8"))
        assert not found, (
            f"{where}: states unowned tree count(s) {found}; the tree is the owner — cite the "
            "command or constant (ADR-0196 rule 2) instead of a number that drifts"
        )


def test_path_token_filter_documents_the_classes_it_skips() -> None:
    doc = _path_tokens.__doc__ or ""
    for marker in ("<>*?=$|", "FILE_SUFFIXES", "TOP_LEVEL", "CONTEXT.md"):
        assert marker in doc, f"`_path_tokens` docstring must name what it skips: {marker!r}"
    assert _path_tokens("`docs/adr/*.md`") == []
    assert _path_tokens("`available()`") == []
    assert _path_tokens("`u2netp.onnx`") == []
    assert _path_tokens("`scripts/CONTEXT.md`") == ["scripts/CONTEXT.md"]
