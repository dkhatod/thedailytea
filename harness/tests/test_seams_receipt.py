"""Typed touched-seams API (`seams.touched_seams`) and the `harness check` receipt.

`scripts/seam_impact.py` used to poke the mutable `env.CFG` global (warn
paths, doc-trigger rules) and re-derive domain/tier/checks by hand. The typed
API in `harness/bin/seams.py` now owns that classification: one `SeamTouch`
per input path, in input order, unknowns represented honestly (`domain=None`)
instead of dropped. `harness check` prints one compact receipt line per
touched seam on stderr, without changing any verdict or exit code.

Direct-API tests point the real `env`/`seams` modules at a synthetic root;
receipt tests mirror `test_gate_git.py`: copy the real harness bin into a
fixture repo, give it a synthetic `harness.toml`, and drive the real CLI.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[1] / "bin"
REPO = Path(__file__).resolve().parents[2]
# Appended, never inserted at 0: `harness/bin/harness.py` would shadow the `harness`
# package, and a full-directory run then fails to import `harness.core` (13 Dec).
sys.path.append(str(BIN))

import env  # noqa: E402
import seams  # noqa: E402

SEAM = "pkg/plugins/foo.py"
UNMAPPED = "pkg/unmapped/x.py"

SYNTHETIC_TOML = """\
version = 2

[paths]
corpus = "harness/corpus"

[domain_paths]
plugins = ["pkg/plugins/"]
schema = ["pkg/schema/"]

[seam_warn]
enabled = true
warn_paths = ["pkg/plugins/", "pkg/schema/", "pkg/unmapped/"]

[doc_triggers]
[[doc_triggers.rule]]
paths = ["pkg/auto/"]
tier = "auto"
note = "auto note"

[[doc_triggers.rule]]
paths = ["pkg/plugins/", "pkg/schema/"]
tier = "gated"
note = "gated note"

[[doc_triggers.rule]]
paths = ["pkg/schema/"]
tier = "auto"
note = "schema auto note"

[[doc_triggers.rule]]
paths = ["pkg/spec/"]
tier = "spec"
note = "spec note"
"""


def _write_config(root: Path) -> Path:
    harness_dir = root / "harness"
    harness_dir.mkdir(parents=True, exist_ok=True)
    (harness_dir / "harness.toml").write_text(SYNTHETIC_TOML)
    (root / "pyproject.toml").write_text(
        '[tool.tdt.seam_checks]\n"pkg/plugins/" = ["true"]\n"pkg/schema/" = ["check-schema"]\n'
    )
    return root


@pytest.fixture()
def synthetic_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = _write_config(tmp_path)
    monkeypatch.setattr(env, "ROOT", root)
    monkeypatch.setattr(env, "CFG", env.load_toml(root))
    return root


def test_touched_seams_classifies_auto_gated_spec_and_unknown(
    synthetic_root: Path,
) -> None:
    paths = [
        "pkg/plugins/foo.py",  # warn + domain + gated + check
        "pkg/schema/m.sql",  # warn + domain + auto&gated + check
        "pkg/auto/only.txt",  # doc-triggered auto only, no domain/warn
        "pkg/spec/thing.py",  # doc-triggered spec only
        UNMAPPED,  # warn hit with no domain mapping: kept, domain None
        "notes/plain.txt",  # unknown to every table: kept, all empty
    ]
    touches = seams.touched_seams(paths)

    # One record per input path, in input order: nothing is dropped.
    assert [t.path for t in touches] == paths
    assert all(isinstance(t, seams.SeamTouch) for t in touches)
    by_path = {t.path: t for t in touches}

    plugins = by_path["pkg/plugins/foo.py"]
    assert plugins.domain == "plugins"
    assert plugins.tier == "gated"
    assert plugins.tiers == ("gated",)
    assert plugins.seam_warn is True
    assert plugins.checks == ["true"]

    schema = by_path["pkg/schema/m.sql"]
    assert schema.domain == "schema"
    # Both doc tiers are preserved; `tier` is the binding (strongest) one.
    assert schema.tiers == ("auto", "gated")
    assert schema.tier == "gated"
    assert schema.seam_warn is True
    assert schema.checks == ["check-schema"]

    auto_only = by_path["pkg/auto/only.txt"]
    assert auto_only.domain is None
    assert auto_only.tier == "auto"
    assert auto_only.tiers == ("auto",)
    assert auto_only.seam_warn is False
    assert auto_only.checks == []

    spec = by_path["pkg/spec/thing.py"]
    assert spec.domain is None
    assert spec.tier == "spec"
    assert spec.seam_warn is False

    unmapped = by_path[UNMAPPED]
    assert unmapped.domain is None
    assert unmapped.tier is None
    assert unmapped.tiers == ()
    assert unmapped.seam_warn is True
    assert unmapped.checks == []

    plain = by_path["notes/plain.txt"]
    assert plain.domain is None
    assert plain.tier is None
    assert plain.seam_warn is False
    assert plain.checks == []


def test_touched_seams_disabled_seam_warn_never_hits(synthetic_root: Path) -> None:
    env.CFG["seam_warn"]["enabled"] = False
    touches = seams.touched_seams(["pkg/plugins/foo.py"])
    assert touches[0].seam_warn is False
    # Domain/tier classification is independent of the warn switch.
    assert touches[0].domain == "plugins"
    assert touches[0].tier == "gated"


def test_touched_seams_root_loads_that_roots_config_and_restores_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _write_config(tmp_path / "fixture")
    sentinel_cfg: dict = {"sentinel": True}
    sentinel_root = tmp_path / "elsewhere"
    monkeypatch.setattr(env, "ROOT", sentinel_root)
    monkeypatch.setattr(env, "CFG", sentinel_cfg)

    touches = seams.touched_seams([SEAM, "notes/plain.txt"], root=root)

    assert touches[0].domain == "plugins"
    assert touches[0].tier == "gated"
    assert touches[0].seam_warn is True
    assert touches[1].domain is None
    # The caller's configured env is restored untouched afterwards.
    assert env.CFG is sentinel_cfg
    assert sentinel_root == env.ROOT


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return r.stdout.strip()


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "harness/bin/harness.py", *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def _make_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = _write_config(tmp_path)
    shutil.copytree(
        BIN,
        repo / "harness" / "bin",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    for rel in (SEAM, UNMAPPED):
        seam_file = repo / rel
        seam_file.parent.mkdir(parents=True, exist_ok=True)
        seam_file.write_text("# seam\n")
    (repo / "README.md").write_text("fixture\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo, _git(repo, "rev-parse", "HEAD")


RECEIPT_PLUGINS = f"{SEAM} — domain: plugins, tier: gated, checks: true"
RECEIPT_UNMAPPED = f"{UNMAPPED} — domain: unmapped, tier: none, checks: none"


def test_check_receipt_line_printed_and_gate_still_passes(tmp_path: Path) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / SEAM).write_text("# edited\n")

    advisory = _run(repo, "check")
    assert advisory.returncode == 0
    assert "seam touches detected:" in advisory.stderr
    assert RECEIPT_PLUGINS in advisory.stderr

    gate = _run(repo, "check", "--fail-on-seam", "--base", head)
    assert gate.returncode == 0, gate.stderr
    assert "seam gate passed" in gate.stdout
    assert RECEIPT_PLUGINS in gate.stderr


def test_check_receipt_unmapped_warn_path_honest_and_verdict_unchanged(
    tmp_path: Path,
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / UNMAPPED).write_text("# edited\n")

    advisory = _run(repo, "check")
    assert advisory.returncode == 0
    assert RECEIPT_UNMAPPED in advisory.stderr

    # Receipt is additive only: the gate still fails closed on the
    # unmapped domain, with the pre-existing error text intact.
    gate = _run(repo, "check", "--fail-on-seam", "--base", head)
    assert gate.returncode == 1
    assert RECEIPT_UNMAPPED in gate.stderr
    assert "no domain mapping for touched seam path" in gate.stderr
