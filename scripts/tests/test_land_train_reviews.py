"""The train reads reviews from the shared checkout and refuses a review at another sha."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]


def test_a_worktree_reads_the_shared_checkouts_review(tmp_path: Path) -> None:
    main = lt._repo(tmp_path)
    lt._lane(main, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(main, "lane/a")
    linked = tmp_path / "linked"
    lt._git(main, "worktree", "add", "-q", "--detach", str(linked), lt.TRUNK)
    assert not (linked / lt.REVIEWS).exists()
    rec = lt.Recorder()
    assert lt._train(linked, ["lane/a"], rec, tmp_path, dry_run=True) == 0
    assert rec.tree is None


def test_a_review_at_another_sha_refuses_stale(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    floor = lt._floor(root)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    path = root / lt.REVIEWS / "a.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["sha"] = floor
    path.write_text(json.dumps(data), encoding="utf-8")
    rec = lt.Recorder()
    assert lt._train(root, ["lane/a"], rec, tmp_path, dry_run=True) == 1
    out = capsys.readouterr().out
    assert "STALE" in out and "lane/a" in out and "delta review" in out
    assert rec.tree is None
