"""Read `vitest list`: the rows it names, and the rows a template renders.

One artifact, two readings, both of them properties of vitest 5.1.2's `list`
command (split out of ``vitest_adapter``/``vitest_templates`` at their size
budgets, and kept together because both parse the same stdout):

- **Rows.** `list` prints text lines `<file> > <full name>`. A config with
  `test.projects` prefixes each line `[<project>] `, and titles arrive *as
  written, JSON-escaped*: `"Log In"` for a quoted title and `${name}` for a
  template literal. The prefix is identity (it becomes `projectName`, part of
  the unit key) and decoding restores the name the execution reports.
- **Templates.** A parameterized or template-literal title is printed once as
  its template while the run renders one row per case. Left alone that is a
  discovery unit no outcome names (silent omission) plus one orphan per
  rendered row, so a suite where everything passed reconciles to `unknown`
  and the observer returns rc=2.

The expansion is a *claim about the artifact* checked against the outcome
reports, not a rewrite of it: a rendered row is claimed only when its file
matches AND its full title fits the template's placeholders, and the caller
reserves exact matches first so a trailing `%s` can never swallow a sibling
test. The one signal this cannot provide: how many rows a template should
expand to is not in the list output, so a case vitest itself drops stays
invisible (a property of `vitest list`, not of this module).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover - annotations only, avoids an import cycle
    from .vitest import JsonCase, JunitCase

__all__ = ["claim_rendered_rows", "rows_from_list_text", "template_pattern"]

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
# vitest 5 prefixes every `list` line with `[<project name>] ` whenever the
# config declares `test.projects` (the frontend's does: one project, "server").
_PROJECT_PREFIX = re.compile(r"\[(?P<project>[^\]]+)\] (?P<rest>.*)", re.DOTALL)
# `vitest list` prints the title as *written* and JSON-escaped, not as run:
# `heads the card "Log In"` arrives as `heads the card \"Log In\"`. Escaped
# pairs come from that string escaping, so decoding them restores the name the
# execution reports and the scan can find it in the source too.
_JSON_ESCAPE = re.compile(r'\\(["\\/bfnrt])')
_JSON_ESCAPES = {
    '"': '"',
    "\\": "\\",
    "/": "/",
    "b": "\b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
}


def _unescape(text: str) -> str:
    """Decode the JSON string escaping `vitest list` applies to a title."""
    return _JSON_ESCAPE.sub(lambda match: _JSON_ESCAPES[match.group(1)], text)


def _split_row(line: str, cwd: Path) -> tuple[str, str, str] | None:
    """Split one `list` line into (project, file, full name), or None.

    A line names a real file or it is not a test line. The bare form is
    tried first, then the `[<project>] ` form vitest prints for configs with
    `test.projects`; the project is identity (two projects may hold the same
    file and test name), so it rides into the row as `projectName`.
    """
    candidates = [("", line)]
    prefixed = _PROJECT_PREFIX.fullmatch(line)
    if prefixed is not None:
        candidates.append((prefixed["project"], prefixed["rest"]))
    for project, text in candidates:
        file_name, separator, full_name = text.partition(" > ")
        if not separator or not full_name.strip():
            continue
        candidate = Path(file_name)
        resolved = candidate if candidate.is_absolute() else cwd / candidate
        if resolved.is_file():
            return project, file_name, full_name.strip()
    return None


def rows_from_list_text(text: str, cwd: Path) -> list[dict[str, Any]]:
    """Parse `vitest list` stdout lines into discovery rows."""
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, int, int]] = set()
    cache: dict[Path, list[str] | None] = {}
    for raw_line in _ANSI.sub("", text).splitlines():
        line = _unescape(raw_line.strip())
        split = _split_row(line, cwd)
        if split is None:
            continue
        project, file_name, name = split
        candidate = Path(file_name)
        resolved = candidate if candidate.is_absolute() else cwd / candidate
        line_no, column = _scan_location(resolved, name.rpartition(">")[2].strip(), cache)
        key = (project, file_name, name, line_no, column)
        if key in seen:
            continue
        seen.add(key)
        row: dict[str, Any] = {
            "name": name,
            "file": file_name,
            "location": {"line": line_no, "column": column},
        }
        if project:
            row["projectName"] = project
        rows.append(row)
    return rows


def _scan_location(path: Path, leaf: str, cache: dict[Path, list[str] | None]) -> tuple[int, int]:
    """First quoted leaf-title occurrence as (line, column), else (0, 0)."""
    if not leaf:
        return 0, 0
    if path not in cache:
        try:
            cache[path] = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            cache[path] = None
    lines = cache[path]
    if lines is None:
        return 0, 0
    needles = (f'"{leaf}"', f"'{leaf}'", f"`{leaf}`")
    for line_no, text in enumerate(lines, start=1):
        for needle in needles:
            column = text.find(needle)
            if column >= 0:
                return line_no, column + 1
    return 0, 0


#: The placeholders vitest interpolates in a `.each` title: `util.format`'s
#: `%s %d %i %f %j %o %O %c %#` (but never `%%`, which stays a literal), the
#: object form `$name` / `$name.path`, and `${…}` -- the last one because
#: `vitest list` prints a template-literal title as written (`${mode}`) while
#: the run renders its value, one row per loop iteration.
_PLACEHOLDER = re.compile(r"%[sdifjoOc#]|\$[A-Za-z_][A-Za-z0-9_.]*|\$\{[^{}]*\}")
_ANY_ROW = ".+?"


def template_pattern(title: str) -> re.Pattern[str] | None:
    """Regex matching every title this template can render, or None.

    None means the title has no placeholder: it is literal, and only itself.
    """
    if not _PLACEHOLDER.search(title):
        return None
    parts: list[str] = []
    index = 0
    for placeholder in _PLACEHOLDER.finditer(title):
        parts.append(re.escape(title[index : placeholder.start()]))
        parts.append(_ANY_ROW)
        index = placeholder.end()
    parts.append(re.escape(title[index:]))
    return re.compile("".join(parts), re.DOTALL)


def claim_rendered_rows(
    title: str,
    file: str,
    json_cases: list[JsonCase],
    junit_cases: list[JunitCase],
) -> list[tuple[str, JsonCase | None, JunitCase | None]]:
    """Pop one (name, json case, junit case) per row `title` rendered.

    Cases are removed from the two lists as they are claimed, so the caller's
    orphan accounting sees only what no template explained. A template can
    render the *same* title more than once (two params with one name, "%j"
    of NaN/Infinity/null), so occurrences are kept, not deduplicated; pairing
    is by name in report order, the same order the run produced them.
    """
    pattern = template_pattern(title)
    if pattern is None:
        return []
    matched_json = [
        case for case in json_cases if case.file == file and pattern.fullmatch(case.canonical_name)
    ]
    matched_junit = [
        case for case in junit_cases if case.file == file and pattern.fullmatch(case.name)
    ]
    claimed: list[tuple[str, JsonCase | None, JunitCase | None]] = []
    for json_case in matched_json:
        junit_case = next(
            (c for c in matched_junit if c.name == json_case.canonical_name), None
        )
        if junit_case is not None:
            matched_junit.remove(junit_case)
            junit_cases.remove(junit_case)
        json_cases.remove(json_case)
        claimed.append((json_case.canonical_name, json_case, junit_case))
    # A row the JSON reporter lost still lands, paired with nothing.
    for junit_case in matched_junit:
        junit_cases.remove(junit_case)
        claimed.append((junit_case.name, None, junit_case))
    return claimed
