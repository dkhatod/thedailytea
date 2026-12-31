"""The static stage's `git diff --check <base>` gate (blank EOF / whitespace / conflict red).

Same input, fail before and pass after: a branch adds a blank line at EOF, the recipe
fragment taken verbatim from `verify-static-changed` exits non-zero naming the file, then
the fixed commit is clean. CI's static job runs the same target through
`verify_changed.py --static-only`, so the PR lane catches the red before review and wave.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

MAKEFILE = REPO / "Makefile"


def _recipe() -> str:
    text = MAKEFILE.read_text(encoding="utf-8")
    return text.split("\nverify-static-changed:\n", 1)[1].split("\n\n", 1)[0]


def _diff_check_line() -> str:
    lines = [line for line in _recipe().splitlines() if "git diff --check" in line]
    assert len(lines) == 1, lines
    return lines[0].lstrip("\t").rstrip(" \\")


def test_verify_static_changed_runs_diff_check_in_the_shared_prefix() -> None:
    recipe = _recipe()
    line = _diff_check_line()
    assert 'git diff --check "$$base"' in line, line
    assert "exit 1" in line and "|| true" not in line, line
    assert recipe.index(line) < recipe.index("set -- $$files"), recipe
    assert recipe.count('git diff --check "$$base"') == 1, recipe


def test_recipe_fragment_fails_on_blank_eof_then_passes_after_fix(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str):
        return proc.run(("git", *args), cwd=repo, timeout=60)

    assert git("init", "-q").code == 0
    assert git("config", "user.email", "t@example.com").code == 0
    assert git("config", "user.name", "t").code == 0
    target = repo / "frontend/tests/reader-zoom-resize.e2e.ts"
    target.parent.mkdir(parents=True)
    target.write_text("test('zoom', () => {});\n", encoding="utf-8")
    assert git("add", "-A").code == 0
    assert git("commit", "-qm", "base").code == 0
    base = git("rev-parse", "HEAD").stdout.strip()
    fragment = _diff_check_line().replace("$$", "$")

    def gate():
        return proc.run(("bash", "-c", f'base="{base}"; {fragment}'), cwd=repo, timeout=60)

    before = gate()
    assert before.code == 0, (before.stdout, before.stderr)
    target.write_text("test('zoom', () => {});\n\n", encoding="utf-8")
    assert git("add", "-A").code == 0
    assert git("commit", "-qm", "blank eof").code == 0
    red = gate()
    assert red.code == 1, (red.stdout, red.stderr)
    output = red.stdout + red.stderr
    assert "reader-zoom-resize.e2e.ts" in output
    assert "new blank line at EOF" in output
    assert "git diff --check red against" in output
    target.write_text("test('zoom', () => {});\n", encoding="utf-8")
    assert git("add", "-A").code == 0
    assert git("commit", "-qm", "fix eof").code == 0
    green = gate()
    assert green.code == 0, (green.stdout, green.stderr)
