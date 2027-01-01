"""The wall input digest: tree identity that ignores a page's verified-date metadata."""

from __future__ import annotations

import functools
import hashlib
import re
import sys
from collections.abc import Mapping
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

FRONT_MATTER = re.compile(r"\A---\r?\n(?P<body>.*?)\r?\n---[ \t]*\r?\n", re.DOTALL)
VERIFIED = re.compile(
    r"^(?P<head>verified:[ \t]*)(?P<day>\d{4}-\d{2}-\d{2})(?P<tail>[ \t]*\r?)$",
    re.MULTILINE,
)
CANONICAL_DAY = "2000-01-01"
DOC_SUFFIXES = (".md", ".markdown", ".mdx", ".rst")


def _git(root: Path, args: tuple[str, ...], data: bytes | None = None) -> tuple[int, bytes]:
    done = proc.run(("git", *args), cwd=root, timeout=60, input=data, text=False)
    return done.code, done.stdout if isinstance(done.stdout, bytes) else b""


def _normalized_day(match: re.Match[str]) -> str:
    try:
        date.fromisoformat(match.group("day"))
    except ValueError:
        return match.group(0)
    return f"{match.group('head')}{CANONICAL_DAY}{match.group('tail')}"


def is_document(path: str) -> bool:
    return path.startswith("docs/") or path.endswith(DOC_SUFFIXES)


@functools.lru_cache(maxsize=2)
def anchors_by_target() -> dict[str, tuple[str, ...]]:
    import sabotage  # pyrefly: ignore[missing-import]

    entries, _unprovable, _globs = sabotage._catalogue()
    found: dict[str, list[str]] = {}
    for entry in entries:
        if is_document(entry.target) and entry.find:
            found.setdefault(entry.target, []).append(entry.find)
    return {target: tuple(anchors) for target, anchors in found.items()}


def keeps_document(path: str) -> bool:
    return not is_document(path) or path in anchors_by_target()


def anchor_token(text: str, anchors: tuple[str, ...]) -> str:
    counts = sorted((anchor, text.count(anchor)) for anchor in set(anchors))
    return hashlib.sha256(repr(counts).encode("utf-8")).hexdigest()


def normalize_document(text: str) -> str:
    block = FRONT_MATTER.match(text)
    if block is None:
        return text
    body = VERIFIED.sub(_normalized_day, block.group("body"))
    if body == block.group("body"):
        return text
    return text[: block.start("body")] + body + text[block.end("body") :]


def _entries(paths: tuple[str, ...], root: Path, ref: str) -> list[tuple[str, str, str, str]]:
    code, raw = _git(root, ("ls-tree", "-r", "--full-tree", "-z", ref, "--", *paths))
    if code != 0 or not raw:
        return []
    rows: list[tuple[str, str, str, str]] = []
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, sep, name = item.partition(b"\t")
        if not sep:
            continue
        parts = meta.decode("ascii", "replace").split(" ", 2)
        if len(parts) != 3:
            continue
        rows.append((parts[0], parts[1], parts[2], name.decode("utf-8", "surrogateescape")))
    return rows


def _documents(entries: list[tuple[str, str, str, str]], root: Path) -> dict[str, bytes]:
    wanted = sorted(
        {
            sha
            for _mode, kind, sha, name in entries
            if kind == "blob" and name.endswith(DOC_SUFFIXES)
        }
    )
    if not wanted:
        return {}
    code, out = _git(root, ("cat-file", "--batch"), ("\n".join(wanted) + "\n").encode("ascii"))
    if code != 0:
        return {}
    found: dict[str, bytes] = {}
    pos = 0
    for sha in wanted:
        end = out.find(b"\n", pos)
        if end < 0:
            break
        header = out[pos:end].decode("ascii", "replace")
        pos = end + 1
        if header.endswith(" missing"):
            continue
        parts = header.split()
        if len(parts) < 3:
            break
        size = int(parts[2])
        found[sha] = out[pos : pos + size]
        pos += size + 1
    return found


def digest(paths: tuple[str, ...], root: Path, ref: str = "HEAD") -> str:
    entries = _entries(paths, root, ref)
    if not entries:
        return ""
    docs = _documents(entries, root)
    anchors = anchors_by_target()
    explicit_docs = {path for path in paths if is_document(path) and not path.endswith("/")}
    lines: list[str] = []
    for mode, kind, sha, name in entries:
        if is_document(name) and name not in anchors and name not in explicit_docs:
            continue
        token = sha
        content = docs.get(sha)
        if content is not None:
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = None
            if text is not None:
                targeted = anchors.get(name)
                if targeted is not None:
                    token = anchor_token(text, targeted)
                else:
                    normalized = normalize_document(text)
                    if normalized != text:
                        token = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        lines.append(f"{mode} {kind} {token}\t{name}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:16]


def current(stamp: Mapping[str, str], paths: tuple[str, ...], root: Path | None = None) -> bool:
    import tip_audit  # pyrefly: ignore[missing-import]
    from tip_signal import reachable  # pyrefly: ignore[missing-import]

    if root is None:
        root = tip_audit.ROOT
    recorded = str(stamp.get("inputs") or "")
    sha = str(stamp.get("sha") or "")
    if not recorded or not reachable(sha, root):
        return False
    if tip_audit.inputs_digest(paths, root, sha) != recorded:
        return False
    if tip_audit.inputs_digest(paths, root) == recorded:
        return True
    return digest(paths, root) == digest(paths, root, sha)
