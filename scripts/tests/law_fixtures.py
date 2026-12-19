"""Real git repositories for the law gate's tests: `make_repo`, `commit`, `rule` and `findings`.

The gate is judged against a **tree**, so every fixture is a real `git init` with a real commit — a
stub `Repo` would test the stub. Split out when `test_law_check.py` and `test_law_absence.py` both
needed the same five shapes, the `lanes_harness.py` pattern: a fixture module, not a test (the name
does not start with `test_`, so nothing collects it), owning nothing but the wiring the two share.

`make_repo` commits the law page in a **second** commit even though the page has no history of its
own here: `{HEAD}` is then the sha *before* the page, a true ancestor, and a branch that commits
other files carries the page with it instead of deleting it on checkout.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import law_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402 - after REPO  # pyrefly: ignore[missing-import]

GIT = (
    "git",
    "-c",
    "user.email=lane@example.invalid",
    "-c",
    "user.name=lane",
    "-c",
    "commit.gpgsign=false",
)

LAW = law_check.LAW_PAGE
MAKEFILE = "Makefile"


def git(root: Path, *args: str) -> str:
    """One git command in a fixture repo, through the same runner the gate uses."""
    done = proc.run([*GIT, *args], cwd=root, timeout=60)
    assert done.code == 0, done.stderr
    return str(done.stdout)


def commit(root: Path, files: dict[str, str], message: str = "commit") -> str:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", message, "--allow-empty")
    return git(root, "rev-parse", "HEAD").strip()


def make_repo(tmp_path: Path, law: str, files: dict[str, str] | None = None) -> Path:
    """A repository whose HEAD has `files`, and whose law page is `law` — **committed**."""
    git(tmp_path, "init", "-q")
    base = {
        ".gitignore": "harness-local/\n",
        MAKEFILE: "all:\n\t@true\nreds:\n\t@true\n",
        "scripts/reds.py": "# reds\n",
    }
    base.update(files or {})
    base_sha = commit(tmp_path, base, "base")
    commit(
        tmp_path,
        {LAW: law.replace("{HEAD}", base_sha.strip())},
        "the law page, tracked",
    )
    return tmp_path


def law_of(*rules: str, front: str = "# Rules\n\n") -> str:
    return front + "\n".join(rules) + "\n"


def rule(number: int, title: str, body: str) -> str:
    return f"## {number} · {title}\n{body}\n"


def findings(tmp_path: Path, head: str = "HEAD") -> list[law_check.Finding]:
    return law_check.audit(tmp_path, head=head, allow_dirty=True).findings
