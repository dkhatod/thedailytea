"""The comment gate's refusals: what it counts, what may stay, and the pin it may only lower.

Every term in the brief is a test here, on a scratch tree built in `tmp_path` (never this
checkout's 23 000 comments): an unmarked comment reds and names `file:line`; a tool pragma, a
`noqa` with a code and a `# why: <reason> · <owner>` marker pass; a `#` inside a Python string and
`//` or `/* */` inside a TS string are not comments; a frontend comment and a svelte `<!-- -->`
are; a count above the pin reds and a lower count passes; `--write` lowers a row, refuses a raise
with a named reason, and `--area` touches no other row. Every refusal exits **2** and the gate's
red is the only **1**: a refused raise (one area or a bare whole-tree `--write`), an unreadable
file, an unresolved base, a pin file with an unknown row - a caller that saw 1 would read a
refusal as a red comment.

The mutations that must keep these honest are run by hand and written in the worklog: dropping
the marker regex reds `test_why_marker_is_allowed`, dropping the pin comparison reds
`test_count_above_pin_reds`, an empty pragma allow-list reds `test_python_pragmas_are_allowed`,
dropping the JS string skip reds `test_slashes_inside_strings_are_not_comments`, and no longer
counting the newlines a string/template/regex skip covers reds
`test_multiline_template_keeps_js_line_numbers`. The changed form's rename awareness is held by
`test_changed_green_on_a_pure_move` and `test_changed_green_on_a_comment_repointed_by_a_move`
(dropping `-M` reds the first; dropping the re-pointed comparison reds the second), while
`test_changed_flags_a_comment_added_in_a_moved_file`,
`test_changed_flags_an_edited_comment_in_a_moved_file`,
`test_changed_flags_a_reworded_comment_after_a_path_update` and
`test_changed_flags_every_comment_in_a_new_file` hold the line against over-broad masking.
"""

from __future__ import annotations

import json
import os
import re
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
        "# ruff: noqa\n"
        "# ruff: noqa: E501\n"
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
    assert len(kinds) == 9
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
        '<script lang="ts">\n// why: one-shot loader · ADR-0088\n'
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


def test_write_refuses_a_raise_with_a_named_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A new unmarked comment is never recorded: `--write` refuses, exits 2, and says why."""
    root = make_tree(tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "backend": 1})
    write(root, "backend/app/mod.py", "# one\n# two\nx = 1\n")
    with pytest.raises(SystemExit) as refusal:
        check_comments.main(["--write", "--area", "backend"], root=root)
    assert refusal.value.code == 2
    err = capsys.readouterr().err
    assert "refuses a raise" in err
    assert "backend 1 -> 2" in err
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


def test_changed_green_on_a_pure_move(tmp_path: Path) -> None:
    """A file moved with its comments intact adds no comment: the move is not prose."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/old.py", "# old one\n# old two\nx = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "mv", "backend/app/old.py", "backend/app/new.py")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 0


def test_changed_flags_a_comment_added_in_a_moved_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Rename-aware does not excuse a new comment in the moved file; it names the new path."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/old.py", "# old one\n# old two\nx = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "mv", "backend/app/old.py", "backend/app/new.py")
    write(root, "backend/app/new.py", "# old one\n# old two\nx = 1\n# a fresh claim\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1
    out = capsys.readouterr().out
    assert "backend/app/new.py:4: unmarked comment added" in out
    assert "backend/app/new.py:1" not in out
    assert "backend/app/new.py:2" not in out
    assert "backend/app/old.py" not in out


def test_changed_flags_an_edited_comment_in_a_moved_file(tmp_path: Path) -> None:
    """Editing comment prose in a moved file is new prose, so the changed form reds it."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/old.py", "# the reader lives in dev/day_source.py\nx = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "mv", "backend/app/old.py", "backend/app/new.py")
    write(root, "backend/app/new.py", "# the writer lives in probes/day_source.py\nx = 1\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1


def test_changed_flags_every_comment_in_a_new_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A new file has no base to have carried its comments, so every line of it is added."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "x = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "backend/app/fresh.py", "# one\ny = 2\n# two\n")
    git(root, "add", "backend/app/fresh.py")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1
    out = capsys.readouterr().out
    assert "backend/app/fresh.py:1" in out
    assert "backend/app/fresh.py:3" in out


TOOL_BODY = (
    "# see oldplace/review.py for the reader\n"
    "def first() -> int:\n"
    "    return 1\n"
    "\n"
    "def second() -> int:\n"
    "    return 2\n"
)


def test_changed_green_on_a_comment_repointed_by_a_move(tmp_path: Path) -> None:
    """A moved file's existing comment whose only edit is the renamed path is not new prose."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/curated/oldplace/tool.py", TOOL_BODY)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    (root / "backend/app/curated/probes").mkdir(parents=True)
    git(root, "mv", "backend/app/curated/oldplace/tool.py", "backend/app/curated/probes/tool.py")
    write(
        root,
        "backend/app/curated/probes/tool.py",
        TOOL_BODY.replace("oldplace/review.py", "probes/review.py"),
    )
    git(root, "add", "-A")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 0


def test_changed_flags_a_reworded_comment_after_a_path_update(tmp_path: Path) -> None:
    """Masking path references must not hide a word change beside them."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "# the reader in dev/day_source.py reads days\nx = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "backend/app/mod.py", "# the writer in probes/day_source.py reads days\nx = 1\n")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1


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


def test_pins_with_an_unknown_area_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A typo in the pin file is a refusal, never a row nobody reads."""
    root = make_tree(tmp_path, pins={"backend": 0, "mobile": 1})
    write(root, "backend/app/mod.py", "x = 1\n")
    with pytest.raises(SystemExit) as refusal:
        check_comments.main([], root=root)
    assert refusal.value.code == 2
    assert "no pin row for area(s): mobile" in capsys.readouterr().err


def test_unresolved_base_is_refused_with_exit_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A base git cannot resolve exits 2: the changed form measured nothing, it did not pass."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "x = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    with pytest.raises(SystemExit) as refusal:
        check_comments.main(["--changed", "deadbeef"], root=root)
    assert refusal.value.code == 2
    assert "cannot diff against 'deadbeef'" in capsys.readouterr().err


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads anything")
def test_unreadable_file_is_refused_with_exit_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A file the gate cannot read exits 2, never a silent zero and never the red 1."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    path = write(root, "backend/app/mod.py", "x = 1\n")
    path.chmod(0o000)
    try:
        with pytest.raises(SystemExit) as refusal:
            check_comments.main([], root=root)
        assert refusal.value.code == 2
        assert "cannot read backend/app/mod.py" in capsys.readouterr().err
    finally:
        path.chmod(0o644)


def test_multiline_template_keeps_js_line_numbers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Lines skipped inside a template literal still count: line 5 is line 5 to `--changed`."""
    base = "const t = `line1\nline2\nline3`;\nexport { t };\n"
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/src/a.ts", base)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(root, "frontend/src/a.ts", base + "// new prose\n")
    comments = check_comments.scan_js(base + "// new prose\n", "frontend/src/a.ts")
    assert [comment.line for comment in comments] == [5]
    assert check_comments.main(["--changed", "HEAD"], root=root) == 1
    assert "frontend/src/a.ts:5: unmarked comment added" in capsys.readouterr().out


def test_line_leading_regex_is_not_a_block_comment() -> None:
    """A statement-leading regex is a regex: it must not swallow the next line's comment."""
    text = "const x = 1\n/foo\\/*bar/.test(s)\n// real comment\n"
    comments = check_comments.scan_js(text, "frontend/src/a.ts")
    assert [(comment.line, comment.kind) for comment in comments] == [(3, check_comments.UNMARKED)]


def test_svelte_style_block_is_css_not_js() -> None:
    """`url(http://x/y.png)` in `<style>` is a URL, never a `//` comment."""
    text = "<style>\n.a { background: url(http://x/y.png); }\n</style>\n<p>x</p>\n"
    assert check_comments.scan_svelte(text, "frontend/src/a.svelte") == []


def test_svelte_style_block_still_counts_css_comments() -> None:
    """`/* */` in `<style>` is still a comment, a `why` marker and a plain one alike."""
    text = (
        "<style>\n/* why: legacy cascade order · ADR-0001 */\n"
        ".a { color: red; }\n/* plain prose */\n</style>\n"
    )
    comments = check_comments.scan_svelte(text, "frontend/src/a.svelte")
    assert [(comment.line, comment.kind) for comment in comments] == [
        (2, check_comments.WHY),
        (4, check_comments.UNMARKED),
    ]


def test_whole_tree_write_refuses_a_raise_on_any_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The 18 Dec rebaseline changed the data, not the rule: a bare `--write` raises nothing."""
    root = make_tree(
        tmp_path, pins={**dict.fromkeys(check_comments.AREAS, 0), "scripts": 1, "harness": 1}
    )
    write(root, "scripts/tool.py", "# a\n# b\nx = 1\n")
    write(root, "harness/t.py", "# c\n# d\nx = 1\n")
    before = pins_of(root)
    with pytest.raises(SystemExit) as refusal:
        check_comments.main(["--write"], root=root)
    assert refusal.value.code == 2
    err = capsys.readouterr().err
    assert "refuses a raise" in err
    assert "scripts 1 -> 2" in err and "harness 1 -> 2" in err
    assert pins_of(root) == before


def test_generated_files_are_excluded_from_counts_and_changes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Generated directories and generated headers are not hand-written prose."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "frontend/src/lib/api/generated/client.ts",
        "/** This file was auto-generated by openapi-typescript. */\n"
        "// generated prose\nexport type X = 1;\n",
    )
    write(
        root,
        "frontend/src/lib/curated/page-roles.ts",
        "/** GENERATED by scripts/gen_page_roles.py */\n// generated prose\nexport type R = 1;\n",
    )
    write(root, "backend/app/mod.py", "x = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(
        root,
        "frontend/src/lib/api/generated/client.ts",
        "/** This file was auto-generated by openapi-typescript. */\n"
        "// generated prose\n// another generated line\nexport type X = 2;\n",
    )
    write(root, "backend/app/gen.py", '"""GENERATED by tools."""\n# generated prose\nx = 2\n')
    assert check_comments.main([], root=root) == 0
    assert check_comments.main(["--changed", "HEAD"], root=root) == 0
    assert "0 unmarked comments added since HEAD" in capsys.readouterr().out


def test_vendor_and_config_and_docs_are_excluded(tmp_path: Path) -> None:
    """Vendored code, config files and docs are outside the code-comment gate."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/src/vendor/lib.js", "// vendored prose\n")
    write(root, "frontend/src/desks.json", '{"note": "not code"}\n')
    write(root, "docs/note.md", "<!-- doc prose -->\n")
    write(root, "pyproject.toml", "# config prose\n")
    assert check_comments.main([], root=root) == 0


def test_generated_build_output_is_excluded_but_source_still_counts(tmp_path: Path) -> None:
    """A gitignored frontend production build is generated output, not hand-written prose."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/build/server/entry.js", "// generated prose\n")
    write(root, "frontend/build/client/chunk.js", "/* bundled prose */\n")
    write(root, "frontend/src/a.ts", "export const x = 1;\n")
    assert check_comments.files_of(root, "frontend") == [root / "frontend/src/a.ts"]
    assert check_comments.main([], root=root) == 0
    write(root, "frontend/src/a.ts", "// source prose\nexport const x = 1;\n")
    assert check_comments.main([], root=root) == 1


def test_why_template_placeholders_are_not_proof(tmp_path: Path) -> None:
    """A why marker must name a real reason and owner, never the copied template."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "# why: <reason> · <owner>\nx = 1\n")
    assert check_comments.main([], root=root) == 1


def test_generated_header_detection_matches_each_form_and_boundary() -> None:
    """Every declared header form matches, including standalone `@generated` after `//` or `#`."""
    for text in (
        "// @generated\n// prose\n",
        "# @generated\n# prose\n",
        "/* @generated */\n// prose\n",
        "/** This file was auto-generated by openapi-typescript. */\n",
        "/** GENERATED by scripts/gen_page_roles.py */\n",
        "# DO NOT EDIT\n",
    ):
        assert check_comments.generated_file(text), text
    for text in (
        "// user@generated.example\n// prose\n",
        "// notauto-generated\n// prose\n",
        "// generated prose\n",
        "// one\n// two\n// three\n// four\n// five\n// @generated\n",
    ):
        assert not check_comments.generated_file(text), text


def test_standalone_at_generated_files_are_excluded_whole_tree_and_changed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Scratch frontend and backend files headed `@generated` are skipped by both gate forms."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "frontend/src/lib/gen.ts", "export const x = 1;\n")
    write(root, "backend/app/gen_at.py", "x = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    write(
        root,
        "frontend/src/lib/gen.ts",
        "// @generated\n// generated prose\nexport const x = 2;\n",
    )
    write(root, "backend/app/gen_at.py", "# @generated\n# generated prose\nx = 2\n")
    assert check_comments.main([], root=root) == 0
    assert check_comments.main(["--changed", "HEAD"], root=root) == 0
    assert "0 unmarked comments added since HEAD" in capsys.readouterr().out


def test_why_placeholder_variants_are_not_proof(tmp_path: Path) -> None:
    """Copied why templates stay rejected when quoted, backticked or bare."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    for marker in (
        "# why: <reason> · <owner>",
        "# why: `<reason>` · `<owner>`",
        '# why: "<reason>" · "<owner>"',
        "# why: '<reason>' · '<owner>'",
        "# why: TODO · TODO",
        "# why: reason · owner",
        "# why: `reason` · `owner`",
        "# why: <reason> · ADR-0031",
        "# why: real reason · <owner>",
    ):
        write(root, "backend/app/mod.py", f"{marker}\nx = 1\n")
        assert check_comments.main([], root=root) == 1, marker


def test_why_real_proof_with_backticks_or_quotes_still_passes(tmp_path: Path) -> None:
    """Backticks around an identifier and a quoted word are real prose, not a template."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(
        root,
        "backend/app/mod.py",
        "# why: `unverified` is a serialised field read by clients · vulture\n"
        '# why: "legacy" ordering is load-bearing · ADR-0001\n'
        "x = 1\n",
    )
    assert check_comments.main([], root=root) == 0


def test_changed_green_when_nothing_changed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No diff is a measured zero, not a refusal."""
    root = make_tree(tmp_path, pins=dict.fromkeys(check_comments.AREAS, 0))
    write(root, "backend/app/mod.py", "x = 1\n")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    assert check_comments.main(["--changed", "HEAD"], root=root) == 0
    assert "0 unmarked comments added since HEAD" in capsys.readouterr().out


def test_docstring_counts_match_the_shipped_pins() -> None:
    """The docstring states the shipped rows; a rebaseline that leaves it behind reds here."""
    pins = check_comments.load_pins(SCRIPTS / "comment_pins.json")
    intro = check_comments.__doc__.split("**The pin.**")[0]
    stated = {int(digits.replace(" ", "")) for digits in re.findall(r"\d[\d ]*\d", intro)}
    total = sum(pins.values())
    assert {
        total,
        total - pins["frontend"],
        *(pins[area] for area in check_comments.AREAS),
    } <= stated
