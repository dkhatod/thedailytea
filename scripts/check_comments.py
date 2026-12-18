"""A comment is dead weight unless it carries a pragma or proves a constraint we cannot change.

The repository carries 23 294 unmarked comments at the pins this file ships with - 17 060 across
the five non-frontend rows (backend 10 200 · scripts 3 988 · harness 2 388 · evidence 14 ·
other 470) and 6 234 in the frontend row - and nothing mechanical said a word about a new one.
This is the gate: a ratchet per area, and a changed-files form that reds the moment a lane adds
an unmarked comment.

**Scope is code comments only.** Python: `tokenize` COMMENT tokens - a `#` inside a string is not
a comment, and a docstring is not a COMMENT token (docstrings are the API surface and stay).
Frontend: `//`, `/* */` and `<!-- -->` in `.ts`, `.js`, `.mjs`, `.svelte`.

**What may stay**, two classes, both checked on the comment token's own text:

1. **tool pragmas** - the exact allow-list below, one tuple per language;
2. **a one-line justification marker** whose body is `why: <reason> · <owner or ADR>` - the
   middle dot U+00B7 is the separator, because a colon already separates `why` from the reason.
   The claim is that a *constraint we cannot change* forces the code; a comment that explains
   what the code does is an unmarked comment and the gate counts it.

Python pragmas (`PY_PRAGMAS`, matched against the token text):

    ^#!                                shebang
    ^#\\s*-\\*-.*coding[:=]             emacs coding cookie
    ^#\\s*coding[:=]                    PEP 263 coding cookie
    ^#\\s*noqa\\b                        ruff/flake8, any suffix
    ^#\\s*ruff:\\s*noqa\\b                ruff, whole-file (a real pragma on this tree)
    ^#\\s*type:\\s*ignore\\b             mypy/pyright/pyrefly
    ^#\\s*pyrefly:\\s*ignore\\b          pyrefly
    ^#\\s*fmt:\\s*(?:off|on|skip)\\b      ruff format
    ^#\\s*pragma\\b                      generic tool pragma

Frontend pragmas (`JS_PRAGMAS`, matched against the comment token text):

    ^//\\s*@ts-ignore\\b                 ^//\\s*@ts-expect-error\\b
    ^//\\s*@ts-nocheck\\b                ^//\\s*eslint-disable(?:-next-line|-line)?\\b
    ^//\\s*prettier-ignore\\b            ^//#\\s*sourceMappingURL=
    ^/\\*\\s*eslint-disable(?:-next-line|-line)?\\b
    ^/\\*\\s*prettier-ignore\\b
    ^<!--\\s*svelte-ignore\\b

The marker body (`WHY_BODY`, after the comment delimiters are stripped):

    ^why:\\s+(?P<reason>\\S.*?)\\s+·\\s+(?P<owner>.+?)\\s*$

Example: `# why: psycopg truncates at 64k · ADR-0031`.

**The pin.** `scripts/comment_pins.json` holds one row per area - `backend`, `scripts`,
`harness`, `evidence`, `frontend`, `other` - each the number of *unmarked* comments this gate may
still see. A sweep deletes comments and lowers its own row; `--write` accepts a lower count and
**refuses a raise** with a named reason, so a new unmarked comment reds `make verify-static`
immediately (count > pin) and `make verify-static-changed` on the very line it was added to. One
file with six rows rather than six files: a row per area is the unit of change, and two sweeps in
different areas never touch the same bytes of JSON.

**The exit code.** Whole tree: 1 when any area's count is above its pin (at pin 0 that is any
unmarked comment at all), 2 on a refusal (bad area, a raise, an unreadable file, no base, a pin
file with an unknown row) - and a refusal is never 1, so a caller can tell "counted prose" from
"measured nothing". `--changed`: 1 for each unmarked comment on a line this change added, 0
otherwise.

**`--changed` is rename-aware, and a re-pointed comment is not new prose.** The diff runs with
`git diff -M`, so a pure move adds no line at all; a moved file with a new or edited comment line
is still named by its new path, and a file that did not exist at BASE is added whole (tracked or
untracked). A comment block whose own prose is unchanged from the same file's version at BASE
(following a rename to its old path) once path and module references are masked - `dev/review.py`,
`backend/app/curated/flow/arrange.py`, `app.curated.dev`, `probes/` - and however it is rewrapped,
is a *re-pointed* comment: a rename lane must update the paths its existing comments name, and the
gate counts new prose, not new paths. `--json` lists those under `repointed`, and a word changed
beside the path is still a red. Only a comment line with no same-prose block at BASE is added.

    python scripts/check_comments.py                  # the gate: counts against the pins
    python scripts/check_comments.py --report         # per area and the ten worst files
    python scripts/check_comments.py --json           # the same, machine-readable
    python scripts/check_comments.py --write --area backend   # lower one row only
    python scripts/check_comments.py --changed BASE   # only lines added since BASE
    python scripts/check_comments.py --area frontend --report

**What the scanner cannot see.** Python is exact (`tokenize`). The frontend scanner is a state
machine over strings (single, double, backtick with `${}` nesting), regex literals (a `/` starts a
regex after an operator, a keyword, or at the start of a line, so `a / b / c` is arithmetic, not a
regex), line comments, block comments and HTML comments; it does not parse JSX. Every newline it
skips inside a string, a template or a regex is counted, so the line it reports is the file's own
- `--changed` matches the diff's line numbers, not a count that drifted. `.svelte` is read in three
passes: `<script>` as JS, `<style>` for CSS `/* */` comments only (CSS has no `//` comment, so
`url(http://x/y.png)` is a URL, not prose), and the markup only for `<!-- -->` and `{/* */}` - a
`<!--` written inside an attribute value would count, and so would a `/* */` inside a CSS string
literal. Regex-versus-division is decided for an operator, a keyword and a line start; after a
`)` or an identifier on the same line a `/` is division, so a regex carrying a comment-like `//`
or `/*` there would be misread - stated here rather than guessed at.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

PINS = ROOT / "scripts" / "comment_pins.json"

AREAS = ("backend", "scripts", "harness", "evidence", "frontend", "other")
PY_SUFFIXES = (".py",)
JS_SUFFIXES = (".ts", ".js", ".mjs", ".svelte")

SKIP_DIRS = frozenset(
    {".git", "node_modules", ".venv", "__pycache__", "harness-local", ".svelte-kit", "dist"}
)

SEPARATOR = "·"
WHY_BODY = re.compile(rf"^why:\s+(?P<reason>\S.*?)\s+{SEPARATOR}\s+(?P<owner>.+?)\s*$")

PY_PRAGMAS = (
    re.compile(r"^#!"),
    re.compile(r"^#\s*-\*-.*coding[:=]"),
    re.compile(r"^#\s*coding[:=]"),
    re.compile(r"^#\s*noqa\b"),
    re.compile(r"^#\s*ruff:\s*noqa\b"),
    re.compile(r"^#\s*type:\s*ignore\b"),
    re.compile(r"^#\s*pyrefly:\s*ignore\b"),
    re.compile(r"^#\s*fmt:\s*(?:off|on|skip)\b"),
    re.compile(r"^#\s*pragma\b"),
)
JS_PRAGMAS = (
    re.compile(r"^//\s*@ts-ignore\b"),
    re.compile(r"^//\s*@ts-expect-error\b"),
    re.compile(r"^//\s*@ts-nocheck\b"),
    re.compile(r"^//\s*eslint-disable(?:-next-line|-line)?\b"),
    re.compile(r"^//\s*prettier-ignore\b"),
    re.compile(r"^//#\s*sourceMappingURL="),
    re.compile(r"^/\*\s*eslint-disable(?:-next-line|-line)?\b"),
    re.compile(r"^/\*\s*prettier-ignore\b"),
    re.compile(r"^<!--\s*svelte-ignore\b"),
)

PRAGMA, WHY, UNMARKED = "pragma", "why", "unmarked"

REFUSAL_EXIT = 2


def refuse(message: str) -> SystemExit:
    """The exit a refusal raises: 2, never 1 - 1 is the gate's own red.

    A caller must tell a refusal (nothing was measured) from a red (prose was counted). The
    message goes to stderr.
    """
    print(message, file=sys.stderr)
    return SystemExit(REFUSAL_EXIT)


@dataclass(frozen=True)
class Comment:
    """One comment token: where it is, what it says, and which class it falls in."""

    rel: str
    area: str
    line: int
    text: str
    kind: str

    @property
    def unmarked(self) -> bool:
        return self.kind == UNMARKED


def area_of(rel: str) -> str:
    """The pin row a path belongs to: its top directory when it is one of the five, else `other`."""
    top = rel.split("/", 1)[0]
    return top if top in AREAS else "other"


def _body(raw: str) -> str:
    """A comment token with its delimiters stripped, so one marker regex reads all three forms."""
    for opener, closer in (("/*", "*/"), ("<!--", "-->")):
        if raw.startswith(opener):
            return raw[len(opener) :].removesuffix(closer).strip()
    if raw.startswith("#"):
        return raw[1:].strip()
    if raw.startswith("//"):
        return raw[2:].strip()
    return raw.strip()


def classify(raw: str, pragmas: tuple[re.Pattern[str], ...]) -> str:
    """`pragma`, `why` or `unmarked` - the one decision every comment token gets."""
    if any(pattern.search(raw) for pattern in pragmas):
        return PRAGMA
    if WHY_BODY.match(_body(raw)):
        return WHY
    return UNMARKED


def scan_python(text: str, rel: str) -> list[Comment]:
    """Python comments through `tokenize` - never a `#` inside a string, never a docstring."""
    found: list[Comment] = []
    lines = text.encode("utf-8", errors="replace").splitlines(keepends=True)
    try:
        tokens = list(tokenize.tokenize(iter(lines).__next__))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        for number, line in enumerate(text.splitlines(), start=1):
            stripped = line.lstrip()
            if stripped.startswith("#"):
                found.append(
                    Comment(rel, area_of(rel), number, stripped, classify(stripped, PY_PRAGMAS))
                )
        return found
    for token in tokens:
        if token.type == tokenize.COMMENT:
            found.append(
                Comment(
                    rel,
                    area_of(rel),
                    token.start[0],
                    token.string,
                    classify(token.string, PY_PRAGMAS),
                )
            )
    return found


def _skip_string(text: str, index: int, quote: str) -> int:
    """Index past a quoted string/template literal that starts at `index` (on the quote).

    The caller owns the newlines between `index` and the returned index (see `scan_js`): a
    three-line template literal that did not move `line` shifted every comment after it.
    """
    index += 1
    length = len(text)
    while index < length:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if quote == "`" and char == "$" and index + 1 < length and text[index + 1] == "{":
            index = _skip_template_expr(text, index + 2)
            continue
        if char == quote:
            return index + 1
        if char == "\n" and quote != "`":
            return index + 1
        index += 1
    return length


def _skip_template_expr(text: str, index: int) -> int:
    """Index past `${ ... }` inside a template literal, honouring nested braces and strings."""
    depth = 1
    length = len(text)
    while index < length and depth:
        char = text[index]
        if char in "'\"`":
            index = _skip_string(text, index, char)
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        index += 1
    return index


def _skip_regex(text: str, index: int) -> int:
    """Index past a `/.../` regex literal starting at `index`, its character classes included."""
    index += 1
    length = len(text)
    in_class = False
    while index < length:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "\n":
            return index + 1
        if char == "[":
            in_class = True
        elif char == "]":
            in_class = False
        elif char == "/" and not in_class:
            return index + 1
        index += 1
    return length


REGEX_LEADERS = "(,=:[!&|?{};+-*%<>~^"


def _regex_context(text: str, index: int) -> bool:
    """Whether a `/` at `index` starts a regex literal: after an operator, a keyword, or a line."""
    probe = index - 1
    saw_newline = False
    while probe >= 0 and text[probe] in " \t\r\n":
        saw_newline = saw_newline or text[probe] == "\n"
        probe -= 1
    if saw_newline or probe < 0 or text[probe] in REGEX_LEADERS:
        return True
    word = re.search(r"([A-Za-z_$][\w$]*)$", text[max(0, probe - 9) : probe + 1])
    return bool(
        word
        and word.group(1)
        in {"return", "typeof", "case", "in", "of", "do", "else", "yield", "await"}
    )


def scan_js(text: str, rel: str) -> list[Comment]:
    """`//` and `/* */` comments in TS/JS/MJS, skipping strings, templates and regex literals."""
    found: list[Comment] = []
    index, length, line = 0, len(text), 1
    while index < length:
        char = text[index]
        if char == "\n":
            line += 1
            index += 1
        elif char in "'\"`":
            end = _skip_string(text, index, char)
            line += text.count("\n", index, end)
            index = end
        elif char == "/" and index + 1 < length and text[index + 1] == "/":
            end = text.find("\n", index)
            end = length if end == -1 else end
            raw = text[index:end].rstrip()
            found.append(Comment(rel, area_of(rel), line, raw, classify(raw, JS_PRAGMAS)))
            index = end
        elif char == "/" and index + 1 < length and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            end = length if end == -1 else end + 2
            raw = text[index:end]
            found.append(Comment(rel, area_of(rel), line, raw, classify(raw, JS_PRAGMAS)))
            line += raw.count("\n")
            index = end
        elif char == "/" and _regex_context(text, index):
            end = _skip_regex(text, index)
            line += text.count("\n", index, end)
            index = end
        else:
            index += 1
    return found


def scan_css(text: str, rel: str) -> list[Comment]:
    """CSS comments: `/* */` only - CSS has no `//`, so `url(http://x/y.png)` is a URL."""
    return [
        Comment(
            rel,
            area_of(rel),
            text.count("\n", 0, match.start()) + 1,
            match.group(0),
            classify(match.group(0), JS_PRAGMAS),
        )
        for match in re.finditer(r"/\*.*?\*/", text, re.DOTALL)
    ]


def scan_svelte(text: str, rel: str) -> list[Comment]:
    """A `.svelte` file: `<script>` as JS, `<style>` as CSS, the markup for `<!-- -->`/`{/* */}`."""
    found: list[Comment] = []
    masked = list(text)
    for match in re.finditer(r"<(script|style)\b[^>]*>(.*?)</\1>", text, re.DOTALL):
        block = match.group(2)
        start_line = text.count("\n", 0, match.start(2)) + 1
        scanner = scan_css if match.group(1) == "style" else scan_js
        for comment in scanner(block, rel):
            found.append(
                Comment(
                    comment.rel,
                    comment.area,
                    comment.line + start_line - 1,
                    comment.text,
                    comment.kind,
                )
            )
        for offset, char in enumerate(text[match.start() : match.end()]):
            if char != "\n":
                masked[match.start() + offset] = " "
    markup = "".join(masked)
    for match in re.finditer(r"<!--.*?-->|\{/\*.*?\*/\}", markup, re.DOTALL):
        raw = match.group(0)
        line = markup.count("\n", 0, match.start()) + 1
        found.append(Comment(rel, area_of(rel), line, raw, classify(raw, JS_PRAGMAS)))
    found.sort(key=lambda comment: comment.line)
    return found


def scan_text(rel: str, text: str) -> list[Comment]:
    """The right scanner for a path, or nothing for a file this gate does not own."""
    if rel.endswith(PY_SUFFIXES):
        return scan_python(text, rel)
    if rel.endswith(".svelte"):
        return scan_svelte(text, rel)
    if rel.endswith(JS_SUFFIXES):
        return scan_js(text, rel)
    return []


def files_of(root: Path, area: str | None = None) -> list[Path]:
    """Every scannable file under `root`, in a stable order, minus the skipped directories."""
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if not name.endswith(PY_SUFFIXES + JS_SUFFIXES):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            if area is not None and area_of(rel) != area:
                continue
            found.append(path)
    return found


def scan_files(root: Path, paths: list[Path]) -> list[Comment]:
    """Comments in `paths`, with an unreadable file a refusal rather than a silent zero."""
    comments: list[Comment] = []
    for path in paths:
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise refuse(f"comments: cannot read {rel}: {exc}") from exc
        comments.extend(scan_text(rel, text))
    return comments


def counts_of(comments: list[Comment]) -> dict[str, int]:
    """The pin row per area: unmarked comments only, every area present."""
    counts = dict.fromkeys(AREAS, 0)
    for comment in comments:
        if comment.unmarked:
            counts[comment.area] += 1
    return counts


def load_pins(path: Path | None = None) -> dict[str, int]:
    """The committed ratchet; an absent file is all zeros, so a first `--write` creates it."""
    target = path if path is not None else PINS
    if not target.is_file():
        return dict.fromkeys(AREAS, 0)
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise refuse(f"comments: {target.name} is not an object of area -> count")
    unknown = sorted(set(data) - set(AREAS))
    if unknown:
        raise refuse(f"comments: {target.name} has no pin row for area(s): {', '.join(unknown)}")
    return {area: int(data.get(area, 0)) for area in AREAS}


def check_lines(counts: dict[str, int], pins: dict[str, int], area: str | None = None) -> list[str]:
    """One line per area above its pin - the whole-tree refusal, and nothing else."""
    lines: list[str] = []
    for name in AREAS:
        if area is not None and name != area:
            continue
        if counts[name] > pins[name]:
            lines.append(
                f"comments: {name} has {counts[name]} unmarked comment(s), pin is {pins[name]} "
                f"(+{counts[name] - pins[name]}): delete the comment, mark a constraint "
                "'# why: <reason> · <owner>', or --write after a sweep lowers the row"
            )
    return lines


def summary_line(counts: dict[str, int], pins: dict[str, int]) -> str:
    rows = " · ".join(f"{area} {counts[area]}/{pins[area]}" for area in AREAS)
    return f"comments: unmarked/pin per area: {rows}"


def write_pins(
    new: dict[str, int], pins: dict[str, int], path: Path | None, area: str | None
) -> str:
    """Record the rows `--write` was scoped to: lower only, never raise, never invent an area."""
    target = path if path is not None else PINS
    chosen = [area] if area is not None else list(AREAS)
    raised = [name for name in chosen if new[name] > pins[name]]
    if raised:
        detail = "; ".join(f"{name} {pins[name]} -> {new[name]}" for name in raised)
        raise refuse(
            f"comments: --write refuses a raise ({detail}): a pin may only fall; delete the "
            "unmarked comment, mark the constraint '# why: <reason> · <owner>', or fix the cause"
        )
    merged = dict(pins)
    merged.update({name: new[name] for name in chosen})
    changed = [name for name in chosen if merged[name] != pins[name]]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({name: merged[name] for name in AREAS}, indent=2) + "\n")
    if not changed:
        return "comments: --write made no change, every chosen row already equals its count"
    detail = " · ".join(f"{name} {pins[name]} -> {merged[name]}" for name in changed)
    return f"comments: --write lowered pin row(s): {detail}"


PATH_REF = re.compile(r"\b\w[\w.-]*(?:/[\w.-]*)+|\b\w+(?:\.\w+)+\b")


def _pathless(text: str) -> str:
    """A comment's prose with path and module references masked, so re-pointed lines match."""
    return " ".join(PATH_REF.sub(" ", text).split())


def added_lines(root: Path, base: str) -> tuple[dict[str, set[int]], dict[str, str]]:
    """Line numbers this change added per path, untracked files whole, and renames by new path.

    `git diff -M` finds renames, so a pure move adds no line: a new comment line in a moved
    file is still an added line, and a brand-new file arrives as one whole hunk.
    """
    diff = proc.run(
        ["git", "-C", str(root), "diff", "--unified=0", "--no-color", "-M", base],
        cwd=root,
    )
    if diff.code != 0:
        raise refuse(
            f"comments: cannot diff against {base!r}: {diff.stderr.strip() or 'git refused'}"
        )
    added: dict[str, set[int]] = {}
    renames: dict[str, str] = {}
    current: str | None = None
    renamed_from: str | None = None
    for line in diff.stdout.splitlines():
        if line.startswith("rename from "):
            renamed_from = line[len("rename from ") :]
        elif line.startswith("rename to ") and renamed_from is not None:
            renames[line[len("rename to ") :]] = renamed_from
            renamed_from = None
        elif line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("@@") and current is not None:
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if match:
                start = int(match.group(1))
                span = int(match.group(2) or 1)
                added.setdefault(current, set()).update(range(start, start + span))
    untracked = proc.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"], cwd=root
    )
    if untracked.code != 0:
        raise refuse(f"comments: cannot list untracked files: {untracked.stderr.strip()}")
    for rel in untracked.stdout.splitlines():
        if rel.endswith(PY_SUFFIXES + JS_SUFFIXES):
            path = root / rel
            try:
                added[rel] = set(range(1, len(path.read_text(encoding="utf-8").splitlines()) + 1))
            except OSError as exc:
                raise refuse(f"comments: cannot read {rel}: {exc}") from exc
    return added, renames


def _prose(raw: str) -> str:
    """A comment line without delimiters, so `#:`, `#`, `//` and `/* */` blocks compare alike."""
    return _body(raw.strip()).lstrip(": ").strip()


def _blocks(comments: list[Comment]) -> list[str]:
    """Consecutive comment lines as one block, so a rewrapped block compares as its prose."""
    blocks: list[list[str]] = []
    last: int | None = None
    for comment in sorted(comments, key=lambda one: one.line):
        if blocks and last is not None and comment.line == last + 1:
            blocks[-1].append(_prose(comment.text))
        else:
            blocks.append([_prose(comment.text)])
        last = comment.line
    return [" ".join(block) for block in blocks]


def _base_blocks(
    root: Path, base: str, rel: str, renames: dict[str, str], cache: dict[str, list[str]]
) -> list[str]:
    """The comment blocks of this file at `base`, read at its rename source when it moved."""
    source = renames.get(rel, rel)
    if source in cache:
        return cache[source]
    shown = proc.run(["git", "-C", str(root), "show", f"{base}:{source}"], cwd=root)
    cache[source] = (
        _blocks(scan_text(source, shown.stdout)) if shown.code == 0 and shown.stdout else []
    )
    return cache[source]


def repointed_blocks(
    root: Path, base: str, rel: str, comments: list[Comment], renames: dict[str, str]
) -> tuple[dict[int, str], set[str]]:
    """Each comment line's masked block text, and the masked blocks the base file carried."""
    cache: dict[str, list[str]] = {}
    existing = {_pathless(block) for block in _base_blocks(root, base, rel, renames, cache)}
    by_line: dict[int, str] = {}
    ordered = sorted(comments, key=lambda one: one.line)
    group: list[Comment] = []
    for comment in [*ordered, None]:
        if comment is not None and group and comment.line == group[-1].line + 1:
            group.append(comment)
            continue
        if group:
            masked = _pathless(" ".join(_prose(one.text) for one in group))
            for one in group:
                by_line[one.line] = masked
        group = [comment] if comment is not None else []
    return by_line, existing


def report_lines(
    counts: dict[str, int], pins: dict[str, int], comments: list[Comment]
) -> list[str]:
    """The human `--report`: the counts row, then the ten files carrying the most unmarked prose."""
    per_file: dict[str, int] = {}
    for comment in comments:
        if comment.unmarked:
            per_file[comment.rel] = per_file.get(comment.rel, 0) + 1
    lines = [summary_line(counts, pins)]
    worst = sorted(per_file.items(), key=lambda row: (-row[1], row[0]))[:10]
    lines += [f"  {count:6d}  {rel}" for rel, count in worst]
    return lines


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Unmarked comments: the ratchet gate.")
    parser.add_argument("--report", action="store_true", help="per area and the ten worst files")
    parser.add_argument("--json", action="store_true", help="the same as JSON on stdout")
    parser.add_argument("--write", action="store_true", help="lower the pin; a raise is refused")
    parser.add_argument(
        "--area", choices=AREAS, help="restrict report, write or the gate to one area"
    )
    parser.add_argument(
        "--changed",
        nargs="?",
        const="HEAD",
        metavar="BASE",
        help="only comments on lines this change added (BASE defaults to HEAD)",
    )
    return parser.parse_args(argv)


def main(argv: list[str], root: Path | None = None) -> int:
    """The gate's one entry point; `root` lets a test point it at a scratch repository."""
    base_root = root if root is not None else ROOT
    pins_path = (base_root / "scripts" / "comment_pins.json") if root is not None else PINS
    args = parse_args(argv)

    if args.changed is not None:
        added, renames = added_lines(base_root, args.changed)
        paths = [
            base_root / rel
            for rel in sorted(added)
            if rel.endswith(PY_SUFFIXES + JS_SUFFIXES)
            and (args.area is None or area_of(rel) == args.area)
        ]
        by_rel: dict[str, list[Comment]] = {}
        for comment in scan_files(base_root, paths):
            by_rel.setdefault(comment.rel, []).append(comment)
        comments: list[Comment] = []
        repointed: list[Comment] = []
        for rel, group in by_rel.items():
            lines, existing = repointed_blocks(base_root, args.changed, rel, group, renames)
            for comment in group:
                if not (comment.unmarked and comment.line in added.get(rel, set())):
                    continue
                if lines.get(comment.line) in existing:
                    repointed.append(comment)
                else:
                    comments.append(comment)
        comments.sort(key=lambda one: (one.rel, one.line))
        repointed.sort(key=lambda one: (one.rel, one.line))
        if args.json:
            print(
                json.dumps(
                    {
                        "changed": args.changed,
                        "unmarked": [comment.__dict__ for comment in comments],
                        "repointed": [comment.__dict__ for comment in repointed],
                    }
                )
            )
            return 1 if comments else 0
        for comment in comments:
            print(
                f"comments: {comment.rel}:{comment.line}: unmarked comment added: "
                f"{comment.text.strip()[:90]}"
            )
            print(
                "  fix: delete it, or mark the constraint '# why: <reason> · <owner>' "
                "(frontend: '// why: <reason> · <owner>')"
            )
        if comments:
            print(f"comments: {len(comments)} unmarked comment(s) added since {args.changed}")
            return 1
        print(f"comments: 0 unmarked comments added since {args.changed}")
        return 0

    pins = load_pins(pins_path)
    comments = scan_files(base_root, files_of(base_root, args.area))
    counts = counts_of(comments)
    if args.write:
        print(write_pins(counts, pins, pins_path, args.area))
        return 0
    if args.json:
        print(json.dumps({"counts": counts, "pins": pins}, indent=2, sort_keys=True))
        return 1 if check_lines(counts, pins, args.area) else 0
    if args.report:
        print("\n".join(report_lines(counts, pins, comments)))
        return 1 if check_lines(counts, pins, args.area) else 0
    problems = check_lines(counts, pins, args.area)
    for line in problems:
        print(line)
    if problems:
        return 1
    print(summary_line(counts, pins))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
