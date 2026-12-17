"""The comment gate's refusals: what it counts, what may stay, and the pin it may only lower.

Every term in the brief is a test here, on a scratch tree built in `tmp_path` (never this
checkout's 23 000 comments): an unmarked comment reds and names `file:line`; a tool pragma, a
`noqa` with a code and a `# why: <reason> · <owner>` marker pass; a `#` inside a Python string and
`//` or `/* */` inside a TS string are not comments; a frontend comment and a svelte `<!-- -->`
are; a count above the pin reds and a lower count passes; `--write` lowers a row, refuses a raise
with a named reason, and `--area` touches no other row.

The mutations that must keep these honest are run by hand and written in the worklog: dropping
the marker regex reds `test_why_marker_is_allowed`, dropping the pin comparison reds
`test_count_above_pin_reds`, an empty pragma allow-list reds `test_python_pragmas_are_allowed`,
and dropping the JS string skip reds `test_slashes_inside_strings_are_not_comments`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO))

import check_comments  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def make_tree(tmp_path: Path, pins: dict[str, int] | None = None) -> Path:
    """A scratch root with the four directories the areas name, and optional pins."""
    root = tmp_path / "tree"
    for rel in ("backend", "scripts", "harness", "frontend/src"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    if pins is not None:
        (root / "scripts" / "comment_pins.json").write_text(json.dumps(pins), encoding="utf-8")
    return root


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def pins_of(root: Path) -> dict[str, int]:
    return json.loads((root / "scripts" / "comment_pins.json").read_text(encoding="utf-8"))


def git(repo: Path, *args: str) -> None:
    ran = proc.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=repo, timeout=30
    )
    assert ran.code == 0, ran.stderr


def test_unmarked_comment_reds_and_names_the_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A changed file that adds one unmarked comment is red by `file:line`, not by a number."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "x = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "backend/app/mod.py", "x = 1\n# this restates the code\ny = 2\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1
    out = capsys.readouterr().out
    assert "backend/app/mod.py:2: unmarked comment added" in out
    assert "why: <reason> · <owner>" in out


def test_python_pragmas_are_allowed(tmp_path: Path) -> None:
    """Every pragma in the allow-list, including a coding cookie and a noqa with a code."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "backend/app/mod.py",
        "#!/usr/bin/env python3\n"
        "# -*- coding: utf-8 -*-\n"
        "# noqa: E501\n"
        "# type: ignore[attr-defined]\n"
        "# pyrefly: ignore[missing-import]\n"
        "# fmt: off\n"
        "# pragma: no cover\n"
        "x = 1\n",
    )
    assert check_comments.main([], root=root) == 0
    kinds = check_comments.scan_python(
        (root / "backend/app/mod.py").read_text(), "backend/app/mod.py"
    )
    assert len(kinds) == 7
    assert {comment.kind for comment in kinds} == {check_comments.PRAGMA}


def test_why_marker_is_allowed(tmp_path: Path) -> None:
    """`# why: <reason> · <owner or ADR>` passes; the reason without the separator does not."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "# why: psycopg truncates at 64k · ADR-0031\nx = 1\n")
    assert check_comments.main([], root=root) == 0
    write(root, "backend/app/mod.py", "# why: because it does\nx = 1\n")
    assert check_comments.main([], root=root) == 1


def test_count_above_pin_reds(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """One comment over the pin is red and names the area and the delta."""
    root = make_tree(tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 1})
    write(root, "backend/app/mod.py", "# one\n# two\nx = 1\n")
    assert check_comments.main([], root=root) == 1
    out = capsys.readouterr().out
    assert "comments: backend has 2 unmarked comment(s), pin is 1 (+1)" in out


def test_lower_count_passes(tmp_path: Path) -> None:
    """A sweep that deletes comments is below its pin and green."""
    root = make_tree(tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 5})
    write(root, "backend/app/mod.py", "# one\nx = 1\n")
    assert check_comments.main([], root=root) == 0


def test_frontend_unmarked_comment_reds(tmp_path: Path) -> None:
    """`//` in a `.ts` file is a comment and counts against the frontend row."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/src/a.ts", "// restates the line\nexport const x = 1;\n")
    assert check_comments.main([], root=root) == 1


def test_frontend_pragmas_are_allowed(tmp_path: Path) -> None:
    """The frontend allow-list: ts directives, eslint, prettier, svelte-ignore, sourceMappingURL."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "frontend/src/a.ts",
        "// @ts-expect-error - generated binding\n"
        "// eslint-disable-next-line no-console\n"
        "// prettier-ignore\n"
        "//# sourceMappingURL=a.js.map\n"
        "export const x = 1;\n",
    )
    write(root, "frontend/src/a.svelte", "<!-- svelte-ignore a11y_click_events -->\n<p>x</p>\n")
    assert check_comments.main([], root=root) == 0


def test_hash_inside_python_strings_is_not_a_comment(tmp_path: Path) -> None:
    """`tokenize` decides: a `#` in a string and a docstring are not comment tokens."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "backend/app/mod.py",
        '"""A docstring mentioning # a comment."""\nURL = "https://example.test/#frag"\n',
    )
    assert check_comments.main([], root=root) == 0


def test_slashes_inside_strings_are_not_comments(tmp_path: Path) -> None:
    """`http://`, `/* */`, a template literal and a regex literal are not comments."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "frontend/src/a.ts",
        'const url = "http://example.test/path";\n'
        "const block = '/* not a comment */';\n"
        'const tmpl = `x ${url + "// not one"}`;\n'
        "const re = /https?:\\/\\/[^ ]+/g;\nexport { url, block, tmpl, re };\n",
    )
    assert check_comments.main([], root=root) == 0


def test_block_jsx_and_html_comments_are_comments(tmp_path: Path) -> None:
    """A JSX-style `{/* */}` block comment and a svelte `<!-- -->` both count."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/src/a.ts", "export const x = 1;\n/* block prose */\n")
    write(root, "frontend/src/a.svelte", "<!-- markup prose -->\n<p>x</p>\n")
    comments = check_comments.scan_files(root, check_comments.files_of(root, "frontend"))
    assert len(comments) == 2
    assert {comment.kind for comment in comments} == {check_comments.UNMARKED}
    assert check_comments.main([], root=root) == 1


def test_svelte_script_line_comment_counts(tmp_path: Path) -> None:
    """The `<script>` block of a `.svelte` file is scanned as JS, not as markup."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "frontend/src/a.svelte",
        '<script lang="ts">\n// why: one-shot loader · ADR-0040\n'
        "const x = 1;\n</script>\n<p>{x}</p>\n",
    )
    comments = check_comments.scan_files(root, check_comments.files_of(root, "frontend"))
    assert [(comment.line, comment.kind) for comment in comments] == [(2, check_comments.WHY)]


def test_write_lowers_a_row(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`--write` after a sweep records the lower count."""
    root = make_tree(tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 5})
    write(root, "backend/app/mod.py", "# one\nx = 1\n")
    assert check_comments.main(["--write", "--area", "backend"], root=root) == 0
    assert pins_of(root)["backend"] == 1
    assert "backend 5 -> 1" in capsys.readouterr().out


def test_write_refuses_a_raise_with_a_named_reason(tmp_path: Path) -> None:
    """A new unmarked comment is never recorded: `--write` refuses and says why."""
    root = make_tree(tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 1})
    write(root, "backend/app/mod.py", "# one\n# two\nx = 1\n")
    with pytest.raises(SystemExit) as refusal:
        check_comments.main(["--write", "--area", "backend"], root=root)
    assert "refuses a raise" in str(refusal.value)
    assert "backend 1 -> 2" in str(refusal.value)
    assert pins_of(root)["backend"] == 1


def test_area_write_touches_only_its_row(tmp_path: Path) -> None:
    """A backend sweep leaves the scripts row alone, even when scripts is over its own pin."""
    root = make_tree(
        tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 4, "scripts": 9}
    )
    write(root, "backend/app/mod.py", "# one\nx = 1\n")
    write(root, "scripts/tool.py", "# a\n# b\nx = 1\n")
    assert check_comments.main(["--write", "--area", "backend"], root=root) == 0
    assert pins_of(root)["backend"] == 1
    assert pins_of(root)["scripts"] == 9


def test_changed_ignores_comments_that_were_already_there(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two old comments in a touched file are not this change's; the one added line is."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "# old one\n# old two\nx = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "backend/app/mod.py", "# old one\n# old two\nx = 1\ny = 2  # new prose\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1
    out = capsys.readouterr().out
    assert "backend/app/mod.py:4" in out
    assert "backend/app/mod.py:1" not in out


def test_changed_green_on_a_deletion_or_pragma(tmp_path: Path) -> None:
    """Deleting a comment, or adding a pragma, is green in the changed form."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "# old\nx = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "backend/app/mod.py", "x = 1\n# noqa: F401\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 0


def test_changed_names_a_frontend_addition(tmp_path: Path) -> None:
    """The changed form covers the frontend too, so a lane cannot add a `//` comment."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/src/a.ts", "export const x = 1;\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "frontend/src/a.ts", "// a note\nexport const x = 1;\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1


def test_json_answers_counts_and_pins(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`--json` is the machine-readable twin of the gate, and its exit code is the gate's."""
    root = make_tree(tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 1})
    write(root, "backend/app/mod.py", "# one\n# two\nx = 1\n")
    assert check_comments.main(["--json"], root=root) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["counts"]["backend"] == 2
    assert payload["pins"]["backend"] == 1


def test_pins_with_an_unknown_area_are_refused(tmp_path: Path) -> None:
    """A typo in the pin file is a refusal, never a row nobody reads."""
    root = make_tree(tmp_path, pins={"backend": 0, "mobile": 1})
    write(root, "backend/app/mod.py", "x = 1\n")
    with pytest.raises(SystemExit) as refusal:
        check_comments.main([], root=root)
    assert "no pin row for area(s): mobile" in str(refusal.value)
