"""Freeze the composer's input: one file, one hash, one revision.

A comparison is only evidence if the next person can run it again. The workbench
reads either a scenario file or a private snapshot, and either one can change
under a report: `harness-local/corpus/real-latest.json` was replaced by a
one-story export while an image trace was being written up. This module writes
the *generated* scenario to a named local file and a manifest beside it, so a
report can name a hash instead of a path that moves.

The private material stays on this machine: `harness-local/` is ignored by Git,
the files are written `0600`, and the manifest holds paths, sizes and hashes,
never story text.

Usage::

    PYTHONPATH=backend uv run python -m composition_workbench.freeze \
        --snapshot harness-local/experiments/embeddinggemma/real-results.private.json \
        --out harness-local/corpus --profile editorial-calm
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from composition_workbench.model import (
    Scenario,
    scenario_from_dict,
    scenario_from_private_snapshot,
)

#: Bumped when the manifest gains, loses or renames a field. A reader that cannot
#: understand the version must say so instead of guessing.
MANIFEST_SCHEMA = 1


#: The git on PATH, resolved once. A fixed executable, not a string
#: concatenation: the arguments are this module's, never a snapshot's.
GIT = shutil.which("git") or "git"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(*args: str, repo: Path | None = None) -> str:
    try:
        # Fixed argv, no shell, and the repository is this machine's own.
        return subprocess.run(  # noqa: S603
            (GIT, *args), capture_output=True, text=True, check=True, cwd=repo
        # `rstrip`, never `strip`: the first line of `git status --porcelain`
        # starts with the index column, and stripping it turned " M Makefile" into
        # "M Makefile", which parsed as the path "akefile".
        ).stdout.rstrip("\n")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"



def _worktree(out: Path, name: str, repo: Path | None = None) -> dict[str, Any]:
    """Save what a clean checkout would not reproduce, and name it in the manifest.

    **The patch and the bundle are private.** An ignored output directory does not
    prove that untracked paths elsewhere hold no owner material: this tree has
    untracked experiment files that quote real items. Both files are written `0600`
    and must never be shared or attached to a report; they exist so *this machine*
    can rebuild the tree it measured.

    A revision is only replayable if the tree that produced it can be rebuilt. A
    run on a dirty tree records the base commit and then, without the diff, leaves
    a reader unable to get back to it. So the tracked changes are saved as a patch
    beside the frozen input (ignored, `0600`) and the untracked files are listed
    with their hashes: applying the patch to base + restoring those paths replays
    the run.
    """
    patch_text = _git("diff", "HEAD", repo=repo)
    patch = out / f"{name}.worktree.patch"
    # A clean tree has nothing to save, and an earlier freeze's files must not be
    # reported as this run's: the manifest said "0 files" while the bundle on disk
    # still held a previous tree's 125.
    for stale in (patch, out / f"{name}.untracked.tar.gz"):
        stale.unlink(missing_ok=True)
    if patch_text:
        _write_private(patch, patch_text + "\n")
    # `git status` collapses a new directory into one line; `ls-files --others`
    # names every file inside it. The archive has to hold the files, or the run
    # cannot be rebuilt from it: the manifest listed 63 paths, four of them
    # directories, and the bundle carried 59 files while Git knew 125.
    untracked = [
        path
        for path in _git("ls-files", "--others", "--exclude-standard", repo=repo).splitlines()
        if path.strip()
    ]
    # `git diff` never carries an untracked file, so the patch alone cannot rebuild
    # the tree. The archive does, losslessly, and it holds only files Git would see:
    # `harness-local/` is ignored, so owner material stays out of it.
    archive = out / f"{name}.untracked.tar.gz"
    root = repo or Path.cwd()
    files = [Path(path) for path in untracked if (root / path).is_file()]
    missing = [path for path in untracked if not (root / path).is_file()]
    if files:
        with tarfile.open(archive, "w:gz") as bundle:
            for path in files:
                bundle.add(root / path, arcname=str(path))
    tracked = [
        line[3:].strip()
        for line in _git("status", "--porcelain", repo=repo).splitlines()
        if line[:2].strip() and not line.startswith("?? ")
    ]
    if archive.exists():
        archive.chmod(0o600)
    return {
        "patch": (
            {"path": str(patch), "sha256": _sha256(patch), "bytes": patch.stat().st_size}
            if patch_text
            else None
        ),
        "modified": tracked,
        "untracked": untracked,
        "untracked_archive": (
            {
                "path": str(archive),
                "sha256": _sha256(archive),
                "bytes": archive.stat().st_size,
                "files": len(files),
                "private": True,
                "missing": missing,
            }
            if archive.exists()
            else None
        ),
    }


def code_revision(repo: Path | None = None) -> dict[str, Any]:
    """What code and data produced this scenario.

    `dirty` matters: a run on a modified tree is evidence about that tree, and a
    later reader must be able to see that the revision they have is not the one
    the report used.
    """
    status = _git("status", "--porcelain", repo=repo)
    return {
        "git_rev": _git("rev-parse", "HEAD", repo=repo),
        "dirty": bool(status),
        "modified_files": len(status.splitlines()),
        "converter": "composition_workbench.model:scenario_from_private_snapshot",
        "converter_sha256": _sha256(Path(__file__).with_name("model.py")),
    }


def _write_private(path: Path, text: str) -> None:
    """Write a file only this user can read, atomically."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    temporary.replace(path)


@dataclass(frozen=True)
class Freeze:
    """A frozen scenario and the manifest that names it."""

    scenario_path: Path
    manifest_path: Path
    scenario_sha256: str
    steps: int
    items: int
    sections: int


def _scenario_for(snapshot: Path | None, scenario: Path | None) -> Scenario:
    if snapshot is not None:
        return scenario_from_private_snapshot(snapshot)
    if scenario is not None:
        return scenario_from_dict(json.loads(scenario.read_text()), origin="synthetic")
    raise ValueError("freeze needs a snapshot or a scenario")


def freeze(
    out: Path,
    *,
    name: str,
    snapshot: Path | None = None,
    scenario: Path | None = None,
    profiles: list[str] | None = None,
    rows_per_page: int | None = None,
    repo: Path | None = None,
) -> Freeze:
    """Write the generated scenario and its manifest into `out`."""
    source = snapshot or scenario
    if source is None:  # pragma: no cover - guarded by the caller's CLI check
        raise ValueError("freeze needs a snapshot or a scenario")
    composed = _scenario_for(snapshot, scenario)
    body = {
        "schema": 1,
        "name": composed.name,
        "blurb": composed.blurb,
        "origin": composed.origin,
        "sections": [],
        "items": [],
    }
    # Round-trip through the scenario's own JSON: the frozen file must be exactly
    # what the composer will read, not a second rendering of it that can drift.
    for section in composed.sections:
        body["sections"].append(
            {
                "key": section.key,
                "title": section.title,
                "style": section.style,
                "blocks": [
                    {"key": block.key, "style": block.style, "items": list(block.item_ids)}
                    for block in section.blocks
                ],
            }
        )
    for item_id in composed.all_item_ids():
        item = composed.item(item_id)
        body["items"].append(
            {
                "id": item.id,
                "title": item.title,
                "source": item.source,
                "deck": item.deck,
                "byline": item.byline,
                "kind": item.kind,
                "image": (
                    {
                        "url": item.image,
                        "width": item.image_width,
                        "height": item.image_height,
                    }
                    if item.image
                    else None
                ),
                "body": list(item.body),
            }
        )
    text = json.dumps(body, indent=2, sort_keys=True) + "\n"
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    scenario_path = out / f"{name}.scenario.json"
    _write_private(scenario_path, text)
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "created_at": datetime.now(UTC).isoformat(),
        "name": name,
        "source": {
            "path": str(source),
            "sha256": _sha256(source),
            "bytes": source.stat().st_size,
            "kind": "private snapshot" if snapshot else "scenario",
        },
        "scenario": {
            "path": str(scenario_path),
            "sha256": _sha256(scenario_path),
            "items": len(composed.items),
            "sections": len(composed.sections),
            "steps": sum(
            len(composed.item(item_id).body) for item_id in composed.all_item_ids()
        ),
        },
        "code": {**code_revision(repo), "worktree": _worktree(out, name, repo)},
        "profiles": profiles or [],
        "rows_per_page": rows_per_page,
        "python": sys.version.split()[0],
    }
    manifest_path = out / f"{name}.manifest.json"
    _write_private(manifest_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return Freeze(
        scenario_path=scenario_path,
        manifest_path=manifest_path,
        scenario_sha256=manifest["scenario"]["sha256"],
        steps=manifest["scenario"]["steps"],
        items=len(composed.items),
        sections=len(composed.sections),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", default=None, help="authorized local item snapshot")
    parser.add_argument("--scenario", default=None, help="scenario file to copy")
    parser.add_argument("--out", default="harness-local/corpus", help="ignored directory")
    parser.add_argument("--name", default="frozen", help="file stem for the frozen pair")
    parser.add_argument("--profile", action="append", default=[], help="experiment names")
    args = parser.parse_args(argv)
    if bool(args.snapshot) == bool(args.scenario):
        parser.error("give exactly one of --snapshot or --scenario")
    frozen = freeze(
        Path(args.out),
        name=args.name,
        snapshot=Path(args.snapshot) if args.snapshot else None,
        scenario=Path(args.scenario) if args.scenario else None,
        profiles=args.profile,
    )
    # Counts and hashes only: the frozen file holds owner material.
    print(f"scenario: {frozen.scenario_path}")
    print(f"manifest: {frozen.manifest_path}")
    print(f"sha256:   {frozen.scenario_sha256}")
    print(f"items:    {frozen.items} in {frozen.sections} sections, {frozen.steps} steps")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
