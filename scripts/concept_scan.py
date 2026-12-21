"""Reading the tree's text and its import graph: the raw material of the concept index.

Split from `concepts.py` for one reason: this half knows how to read Python imports, Svelte
comments and dotted names, and it knows nothing about what a concept is or what a ledger looks
like. Every function here is pure — text in, names out — so the collectors in `concepts.py` stay
readable and a test can exercise the readers without a tree.

`SOURCE_ROOTS` is the whole trick: an import's module name may start at any of them, and the first
root that resolves wins, so a name resolves one way only.
"""

from __future__ import annotations

import re

#: Where an import's module name may start. Earlier roots win, so a name resolves one way only.
SOURCE_ROOTS = ("backend", "harness/bin", "harness", "scripts", "plugins", "")

#: What makes a string a SQL fragment rather than a label.
SQL_VERB = re.compile(r"\b(?:SELECT|WITH|FROM|JOIN|GROUP BY)\b", re.I)


def first_sentence(text: str) -> str:
    """The first sentence of a docstring or comment, flattened onto one line."""
    flat = " ".join(text.split())
    found = re.match(r"(.+?[.!?])(?:\s|$)", flat)
    return found.group(1) if found else flat


# --- imports ------------------------------------------------------------------


def logical_imports(text: str) -> list[str]:
    """Each import statement as one line: backslash and parenthesised blocks joined."""
    lines = text.splitlines()
    found: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not re.match(r"[ \t]*(?:from|import)\b", line):
            index += 1
            continue
        block = [line]
        depth = line.count("(") - line.count(")")
        continuing = line.rstrip().endswith("\\")
        while (depth > 0 or continuing) and index + 1 < len(lines):
            index += 1
            line = lines[index]
            depth += line.count("(") - line.count(")")
            continuing = line.rstrip().endswith("\\")
            block.append(line.rstrip("\\"))
        found.append(" ".join(piece.strip() for piece in block))
        index += 1
    return found


def split_names(clause: str) -> list[tuple[str, str | None]]:
    """`A, B as C` -> [(A, None), (B, C)], with the surrounding parentheses gone."""
    body = clause.strip().strip("()")
    out: list[tuple[str, str | None]] = []
    for part in body.split(","):
        piece = part.strip().strip("()").strip()
        if not piece or piece == "*":
            continue
        parts = piece.split(" as ")
        name = parts[0].strip()
        alias = parts[1].strip() if len(parts) > 1 else None
        if name.count(".") == 0 and name.isidentifier():
            out.append((name, alias))
        elif name.count(".") > 0:
            out.append((name.rsplit(".", 1)[-1], alias))
    return out


def module_index(files: list[str]) -> dict[str, str]:
    """dotted module name -> the file that provides it, for every source root."""
    index: dict[str, str] = {}
    for root in SOURCE_ROOTS:
        prefix = f"{root}/" if root else ""
        for path in files:
            if not path.startswith(prefix) or path.rsplit("/", 1)[-1] == "__init__.py":
                continue
            stem = path[: -len(".py")] if path.endswith(".py") else path
            dotted = stem[len(prefix) :].replace("/", ".")
            index.setdefault(dotted, path)
        for path in files:
            if path.startswith(prefix) and path.rsplit("/", 1)[-1] == "__init__.py":
                stem = path[: -len("/__init__.py")]
                dotted = stem[len(prefix) :].replace("/", ".")
                index.setdefault(dotted, path)
    return index


def resolve(module: str, importer: str, modules: dict[str, str]) -> str | None:
    """The file a module name means, or None when this index cannot resolve it."""
    if module.startswith("."):
        depth = len(module) - len(module.lstrip("."))
        base = importer.rsplit("/", 1)[0] if "/" in importer else ""
        for _ in range(depth - 1):
            base = base.rsplit("/", 1)[0] if "/" in base else ""
        rest = module.lstrip(".").replace(".", "/")
        for candidate in (f"{base}/{rest}/__init__.py", f"{base}/{rest}.py"):
            if candidate in modules.values():
                return candidate
        return None
    return modules.get(module)


def area_of(path: str) -> str:
    """The owner area a path belongs to, as a reader would say it."""
    for prefix, name in (
        ("backend/app/", "backend"),
        ("frontend/src/lib/", "frontend"),
        ("frontend/src/", "frontend"),
        ("harness/bin/", "harness"),
        ("scripts/", "scripts"),
        ("plugins/", "plugins"),
    ):
        if not path.startswith(prefix):
            continue
        rest = path[len(prefix) :]
        return f"{name}/{rest.split('/', 1)[0]}" if "/" in rest else name
    return path.split("/", 1)[0]


SVELTE_SCRIPT_DOC = re.compile(r"<script[^>]*>\s*/\*\*(.*?)\*/", re.S)
HTML_COMMENT = re.compile(r"<!--(.*?)-->", re.S)
SVELTE_IMPORT = re.compile(r"\bfrom\s*['\"]([^'\"]+)['\"]|\bimport\s*\(?\s*['\"]([^'\"]+)['\"]")


def specifiers(text: str) -> list[str]:
    """Every import path a module or component writes, as written."""
    found: list[str] = []
    for match in SVELTE_IMPORT.finditer(text):
        path = match.group(1) or match.group(2)
        if path:
            found.append(path)
    return found


def resolves_to(specifier: str, importer: str, texts: dict[str, str]) -> str | None:
    """The file an import path means, for the two forms a reader can follow: `$lib` and relative."""
    if specifier.startswith("$lib/"):
        candidate = f"frontend/src/lib/{specifier[len('$lib/') :]}"
    elif specifier.startswith("."):
        base = importer.rsplit("/", 1)[0] if "/" in importer else ""
        parts = base.split("/") if base else []
        for piece in specifier.split("/"):
            if piece == "..":
                parts = parts[:-1]
            elif piece != ".":
                parts.append(piece)
        candidate = "/".join(parts)
    else:
        return None
    return candidate if candidate in texts else None


def purpose_from_comment(text: str) -> str:
    """The `#:` comment block nearest above a constant: the last one in the text before it."""
    collected: list[str] = []
    for line in reversed(text.splitlines()):
        if line.startswith("#:"):
            collected.append(line[2:].strip())
        elif collected or line.strip():
            break  # a blank line or code detaches the comment from the constant
    if not collected:
        return ""
    return first_sentence(" ".join(reversed(collected)))


def flatten_comment(raw: str) -> str:
    """A block comment's text with its `*` rails removed, flattened onto one line."""
    return " ".join(line.strip().lstrip("*").strip() for line in raw.splitlines())
