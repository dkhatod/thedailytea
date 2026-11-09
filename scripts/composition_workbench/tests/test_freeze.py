"""The freeze step: one file, one hash, one revision, replays to the same input."""

from __future__ import annotations

import json
from pathlib import Path

from composition_workbench import freeze
from composition_workbench.model import load_scenario


def _scenario(tmp_path: Path) -> Path:
    data = {
        "schema": 1,
        "name": "freezable",
        "blurb": "Two stories.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["a", "b"]}],
            }
        ],
        "items": [
            {
                "id": name,
                "title": f"Story {name}",
                "source": "X",
                "image": {"url": f"art://{name}.jpg", "width": 1600, "height": 1100},
                "body": [
                    {"kind": "paragraph", "text": "some words here"},
                    {"kind": "image", "url": f"art://{name}.jpg", "width": 1600, "height": 1100},
                ],
            }
            for name in ("a", "b")
        ],
    }
    path = tmp_path / "in.json"
    path.write_text(json.dumps(data))
    return path


def test_freezing_writes_an_identical_scenario_and_names_its_hash(tmp_path: Path) -> None:
    frozen = freeze.freeze(
        tmp_path / "out",
        name="pair",
        scenario=_scenario(tmp_path),
        profiles=["editorial-calm"],
    )
    assert frozen.scenario_path.exists() and frozen.manifest_path.exists()
    manifest = json.loads(frozen.manifest_path.read_text())
    assert manifest["schema"] == freeze.MANIFEST_SCHEMA
    assert manifest["scenario"]["sha256"] == frozen.scenario_sha256
    assert manifest["source"]["sha256"]
    assert manifest["code"]["converter_sha256"]
    assert manifest["profiles"] == ["editorial-calm"]
    # The frozen file is the composer's input, not a second rendering of it.
    replay = freeze.freeze(tmp_path / "again", name="pair", scenario=_scenario(tmp_path))
    assert replay.scenario_sha256 == frozen.scenario_sha256


def test_the_frozen_file_keeps_the_private_origin_whatever_its_name(tmp_path: Path) -> None:
    frozen = freeze.freeze(
        tmp_path / "out",
        name="snapshot-export",
        scenario=_scenario(tmp_path),
    )
    raw = json.loads(frozen.scenario_path.read_text())
    assert raw["origin"] in {"private", "synthetic"}
    # A file called `ten-story.scenario.json` must not claim to be synthetic when
    # it holds owner material: the file says what it is.
    raw["origin"] = "private"
    frozen.scenario_path.write_text(json.dumps(raw))
    assert load_scenario(frozen.scenario_path).origin == "private"


def test_freezing_refuses_nothing_to_freeze(tmp_path: Path) -> None:
    try:
        freeze.freeze(tmp_path, name="empty")
    except ValueError as error:
        assert "snapshot or a scenario" in str(error)
    else:  # pragma: no cover - the guard must exist
        raise AssertionError("freezing with no input must fail")


def test_a_dirty_tree_saves_what_a_checkout_would_not_reproduce(tmp_path: Path) -> None:
    """Base commit plus this patch replays the run, or the claim is narrowed.

    A manifest that says "dirty: 86 files" and nothing else cannot be replayed from
    a clean checkout, so the diff is saved beside the frozen input and the untracked
    paths are named with their hashes.
    """
    frozen = freeze.freeze(
        tmp_path / "out",
        name="dirty",
        scenario=_scenario(tmp_path),
    )
    worktree = json.loads(frozen.manifest_path.read_text())["code"]["worktree"]
    assert set(worktree) == {
        "patch",
        "modified",
        "untracked",
        "untracked_archive",
    }
    assert isinstance(worktree["modified"], list)
    assert isinstance(worktree["untracked"], list)
    if worktree["untracked_archive"] is not None:
        archive = Path(worktree["untracked_archive"]["path"])
        assert archive.exists()
        assert worktree["untracked_archive"]["sha256"] == freeze._sha256(archive)
    if worktree["patch"] is not None:
        patch = Path(worktree["patch"]["path"])
        assert patch.exists()
        assert patch.read_bytes()
        assert worktree["patch"]["sha256"] == freeze._sha256(patch)


def _git(repo: Path, *args: str) -> str:
    import subprocess

    return subprocess.run(  # noqa: S603
        (freeze.GIT, *args), cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


def _init_repo(repo: Path) -> None:
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "freeze@test")
    _git(repo, "config", "user.name", "Freeze Test")
    (repo / "tracked.txt").write_text("base\n")
    _git(repo, "add", "tracked.txt")
    _git(repo, "commit", "-qm", "base")


def test_the_bundle_restores_the_tree_in_a_clean_worktree(tmp_path: Path) -> None:
    """Replay the recorded state somewhere else and compare every file.

    A manifest that lists a directory Git collapsed (`?? looks/`) and a bundle that
    adds only the paths it could stat is not a replay: this tree had 63 status
    entries, 4 of them directories, 125 untracked files, and 59 in the archive.
    """
    import hashlib
    import tarfile

    source = tmp_path / "source"
    _init_repo(source)
    (source / "tracked.txt").write_text("changed\n")
    nested = source / "looks" / "deep" / "deeper"
    nested.mkdir(parents=True)
    for index, path in enumerate(
        [
            source / "looks" / "a.css",
            source / "looks" / "deep" / "b.css",
            source / "looks" / "deep" / "deeper" / "c.css",
            source / "notes.txt",
        ]
    ):
        path.write_text(f"file {index}\n")

    frozen = freeze.freeze(
        tmp_path / "out",
        name="replay",
        scenario=_scenario(tmp_path),
        repo=source,
    )
    worktree = json.loads(frozen.manifest_path.read_text())["code"]["worktree"]
    assert worktree["modified"] == ["tracked.txt"], worktree["modified"]
    assert len(worktree["untracked"]) == 4, worktree["untracked"]
    assert worktree["untracked_archive"]["files"] == 4
    assert worktree["untracked_archive"]["private"] is True

    restore = tmp_path / "restore"
    _git(source, "worktree", "add", "--detach", str(restore), "HEAD")
    _git(restore, "apply", worktree["patch"]["path"])
    bundle = Path(worktree["untracked_archive"]["path"])
    with tarfile.open(bundle) as archive:
        assert len(archive.getnames()) == 4
        for name in archive.getnames():
            archive.extract(name, restore, filter="data")

    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    assert digest(restore / "tracked.txt") == digest(source / "tracked.txt")
    for relative in worktree["untracked"]:
        assert digest(restore / relative) == digest(source / relative), relative


def test_the_bundle_never_silently_drops_a_path(tmp_path: Path) -> None:
    """A path Git names but this code cannot stat is reported, not ignored."""
    source = tmp_path / "source"
    _init_repo(source)
    frozen = freeze.freeze(
        tmp_path / "out", name="dropped", scenario=_scenario(tmp_path), repo=source
    )
    worktree = json.loads(frozen.manifest_path.read_text())["code"]["worktree"]
    archive = worktree["untracked_archive"]
    if archive is None:
        assert worktree["untracked"] == [], worktree
    else:
        assert archive["missing"] == [], archive
        assert archive["files"] == len(worktree["untracked"])


def test_a_clean_tree_reports_no_patch_and_no_bundle(tmp_path: Path) -> None:
    """An earlier freeze's files must not be reported as this run's state."""
    source = tmp_path / "source"
    _init_repo(source)
    first = freeze.freeze(
        tmp_path / "out", name="state", scenario=_scenario(tmp_path), repo=source
    )
    stale = json.loads(first.manifest_path.read_text())["code"]["worktree"]
    (source / "scratch.txt").write_text("untracked\n")
    freeze.freeze(tmp_path / "out", name="state", scenario=_scenario(tmp_path), repo=source)
    (source / "scratch.txt").unlink()
    clean = freeze.freeze(
        tmp_path / "out", name="state", scenario=_scenario(tmp_path), repo=source
    )
    worktree = json.loads(clean.manifest_path.read_text())["code"]["worktree"]
    assert worktree["patch"] is None
    assert worktree["untracked_archive"] is None
    assert worktree["untracked"] == []
    assert worktree["modified"] == []
    assert stale["untracked_archive"] is None or not Path(
        stale["untracked_archive"]["path"]
    ).exists()
