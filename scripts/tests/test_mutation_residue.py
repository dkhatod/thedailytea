"""What a SIGKILL freezes: the marker, the refusal, and the one command that undoes it.

`finally` does not run under `kill -9` (which is exactly how `scripts/memguard.sh` ends a runaway
probe), so the probe's own restore cannot be the last word. Each test below reproduces the window a
kill freezes -- marker written, mutant on disk -- and then checks one claim: the marker names the
bytes to put back, the next run refuses at exit 2 instead of guessing, a stale marker says so, and
`--restore` proves the original by sha before it clears itself.
"""

from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import mutation_probe as probe  # noqa: E402  # pyrefly: ignore[missing-import]
import mutation_residue as residue  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after SCRIPTS

SRC = "def f(a, b):\n    if a and b:\n        return 1\n    return 2\n"


def checkout(root: Path) -> Path:
    """A real tiny checkout: `--restore` reads the original back from HEAD."""
    module = root / "module.py"
    module.write_text(SRC, encoding="utf-8")
    for argv in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "commit", "-qm", "the original"],
    ):
        assert proc.run(argv, cwd=root).ok
    return module


def freeze(root: Path, module: Path, deadline_s: float = 240.0) -> residue.Residue:
    """The state a SIGKILL leaves, in the probe's own order: marker first, then the mutant."""
    marker = residue.Residue(root, module, deadline_s=deadline_s)
    one = probe.mutations(SRC)[0]
    marker.note(one, SRC)
    probe.apply(module, one)
    return marker


def test_the_marker_is_written_before_the_mutant_and_names_the_bytes_to_restore(
    tmp_path: Path,
) -> None:
    module = checkout(tmp_path)
    freeze(tmp_path, module)
    found = residue.read(tmp_path)
    assert found is not None
    assert found["file"] == "module.py"
    assert found["sha256"] == hashlib.sha256(SRC.encode()).hexdigest()
    assert found["mutant_sha256"] == hashlib.sha256(module.read_bytes()).hexdigest()
    assert found["mutant"] == probe.mutations(SRC)[0].ident
    assert found["pid"] == os.getpid()
    assert found["deadline_s"] == 240.0


def test_the_next_run_refuses_at_exit_2_and_names_the_file_and_the_sha(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    module = checkout(tmp_path)
    freeze(tmp_path, module)
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    assert probe.main([str(module)]) == 2
    printed = capsys.readouterr().out
    assert "module.py" in printed
    assert hashlib.sha256(SRC.encode()).hexdigest()[:12] in printed
    assert "--restore" in printed
    # Refusal is a refusal: it changed nothing, and it certainly did not "repair" the file.
    assert module.read_text(encoding="utf-8") != SRC


def test_restore_brings_the_sha_back_and_clears_the_marker(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    module = checkout(tmp_path)
    freeze(tmp_path, module)
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    assert probe.main(["--restore"]) == 0
    assert module.read_text(encoding="utf-8") == SRC
    assert residue.read(tmp_path) is None
    assert "sha" in capsys.readouterr().out.lower()


def test_restore_with_no_marker_reports_nothing_and_succeeds(tmp_path: Path) -> None:
    checkout(tmp_path)
    code, message = residue.restore(tmp_path)
    assert (code, "no marker" in message) == (0, True)


def test_restore_refuses_when_someone_edited_on_top_of_the_mutant(tmp_path: Path) -> None:
    module = checkout(tmp_path)
    freeze(tmp_path, module)
    module.write_text(SRC + "# a human was here\n", encoding="utf-8")
    code, message = residue.restore(tmp_path)
    assert code == 2
    assert "edited on top" in message
    assert module.read_text(encoding="utf-8").endswith("# a human was here\n")
    assert residue.read(tmp_path) is not None


def test_restore_refuses_when_head_no_longer_holds_the_original(tmp_path: Path) -> None:
    """A lane committed the mutant: writing the old bytes back would silently revert a commit."""
    module = checkout(tmp_path)
    freeze(tmp_path, module)
    assert proc.run(["git", "commit", "-qam", "the mutant"], cwd=tmp_path).ok
    code, message = residue.restore(tmp_path)
    assert (code, "HEAD" in message) == (2, True)
    assert residue.read(tmp_path) is not None


def test_a_marker_older_than_the_run_s_own_deadline_says_it_looks_abandoned(
    tmp_path: Path,
) -> None:
    module = checkout(tmp_path)
    freeze(tmp_path, module, deadline_s=240.0)
    message = residue.refusal(tmp_path, now=time.time() + 3600)
    assert "looks abandoned" in message
    assert "module.py" in message


def test_a_green_run_leaves_no_marker_and_no_residue(tmp_path: Path) -> None:
    module = tmp_path / "module.py"
    module.write_text(SRC, encoding="utf-8")
    marker = residue.Residue(tmp_path, module, deadline_s=240.0)
    probe.probe(
        module,
        probe.mutations(SRC)[:2],
        select=lambda _one: (("test_module.py",), "lake"),
        run=lambda _files: (0, "1 passed in 0.1s"),
        now=iter([0.0] * 20).__next__,
        deadline_s=240.0,
        residue=marker,
    )
    assert residue.read(tmp_path) is None
    assert module.read_text(encoding="utf-8") == SRC
