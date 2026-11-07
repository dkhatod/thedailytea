"""The migration graph must not assign a revision to multiple files."""

import ast
from pathlib import Path

from alembic.script import ScriptDirectory

VERSIONS = Path(__file__).resolve().parents[1] / "migrations" / "versions"


def test_each_migration_revision_is_unique() -> None:
    revisions: dict[str, Path] = {}
    for path in sorted(VERSIONS.glob("*.py")):
        tree = ast.parse(path.read_text(), filename=str(path))
        for statement in tree.body:
            if not isinstance(statement, ast.Assign):
                continue
            if not any(
                isinstance(target, ast.Name) and target.id == "revision"
                for target in statement.targets
            ):
                continue
            revision = ast.literal_eval(statement.value)
            assert revision not in revisions, (
                f"{revision} is duplicated in {revisions.get(revision)} and {path}"
            )
            revisions[revision] = path


def test_migration_graph_has_one_connected_head() -> None:
    scripts = ScriptDirectory(str(VERSIONS.parent))
    assert len(scripts.get_heads()) == 1
    assert len(list(scripts.walk_revisions())) == len(list(VERSIONS.glob("*.py")))
