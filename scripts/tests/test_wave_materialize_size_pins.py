"""Wave materializer: size-pins budget step, reason preservation, fail-closed guards."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import test_size_pins as tsp  # noqa: E402  # pyrefly: ignore[missing-import]
import test_wave_materialize as twm  # noqa: E402  # pyrefly: ignore[missing-import]
import wave_materialize as wm  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BASE = twm.BASE
BUDGETS = "scripts/size_budgets.json"
TEST_REL = "scripts/tests/test_check_sizes_write_tree.py"
REASONS = "scripts/size_debt_reasons.json"
PROBE = "backend/tests/probe.py"
OTHER = "backend/tests/other.py"
FRESH = "backend/tests/fresh.py"
UNREASONED = "backend/tests/unreasoned.py"


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _lines(n: int, prefix: str) -> str:
    return "".join(f"{prefix}{index} = {index}\n" for index in range(n))


def _json(value: dict[str, Any]) -> str:
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def _size_repo(
    tmp_path: Path,
    files: dict[str, str],
    reasons: dict[str, str],
) -> tuple[Path, Path, str]:
    root, origin, _base = twm._repo(tmp_path)
    _write(root, ".gitignore", "__pycache__/\n*.pyc\n")
    for rel in (*tsp.SIZE_SCRIPTS, *tsp.HARNESS, tsp.TEST_REL):
        _write(root, rel, (REPO / rel).read_text(encoding="utf-8"))
    for rel, text in files.items():
        _write(root, rel, text)
    _write(root, REASONS, _json(reasons))
    budgets = {
        rel: size
        for rel, size, _ceiling in check_sizes.tracked_files(root=root)
        if size >= check_sizes.SMALL_FILE_LINES
    }
    _write(root, BUDGETS, _json(budgets))
    twm._run(root, "add", "-A")
    twm._run(root, "commit", "-qm", "size-gate fixture")
    ran = proc.run([sys.executable, "scripts/size_pins.py", "--write"], cwd=root, timeout=120)
    assert ran.code == 0, (ran.stdout, ran.stderr)
    twm._run(root, "add", "-A")
    twm._run(root, "commit", "-qm", "normalize fixture pins")
    base = twm._run(root, "rev-parse", "HEAD")
    twm._run(root, "push", "-q", "origin", f"{BASE}:refs/heads/{BASE}")
    return root, origin, base


def _commands(on_size_pins: Any = None) -> tuple[wm.Commands, list[str]]:
    seen: list[str] = []

    def codegen(tree: Path) -> tuple[int, str]:
        _write(tree, "openapi.json", '{"openapi":"3.1.0"}\n')
        _write(
            tree,
            "frontend/src/lib/api/generated/client.ts",
            "export type Generated = string;\n",
        )
        return 0, "fake codegen"

    def size_pins(tree: Path, why: str) -> tuple[int, str]:
        seen.append(why)
        if on_size_pins is not None:
            return on_size_pins(tree, why)
        return wm._run_argv(
            [sys.executable, "scripts/size_pins.py", "--write", "--why", why],
            tree,
            120.0,
        )

    def rederive_commit(tree: Path) -> tuple[int, str]:
        checked = proc.run(
            [sys.executable, "scripts/size_pins.py", "--check"], cwd=tree, timeout=60
        )
        detail = (str(checked.stdout or "") + "\n" + str(checked.stderr or "")).strip()
        if checked.code != 0:
            return checked.code, detail[-600:]
        _write(tree, "docs/concepts.md", "derived concepts\n")
        twm._commit_paths(
            tree,
            [
                "docs/concepts.md",
                "openapi.json",
                "frontend/src/lib/api/generated/client.ts",
            ],
            "chore(derived): refresh fake rederive",
        )
        return 0, "fake rederive"

    def rederive_check(tree: Path) -> tuple[int, str]:
        checked = proc.run(
            [sys.executable, "scripts/size_pins.py", "--check"], cwd=tree, timeout=60
        )
        detail = (str(checked.stdout or "") + "\n" + str(checked.stderr or "")).strip()
        return checked.code, detail[-600:]

    commands = wm.Commands(
        codegen=codegen,
        size_pins=size_pins,
        rederive_commit=rederive_commit,
        rederive_check=rederive_check,
        docs_drift=lambda tree: (0, "no drift"),
    )
    return commands, seen


def _wrap_materialize(
    root: Path,
    origin: Path,
    base: str,
    prs: list[dict[str, Any]],
    entries: list[dict[str, Any]],
    reviews: Path,
    receipt: Path,
    tmp_path: Path,
    commands: wm.Commands,
    branch: str,
) -> int:
    return twm._materialize(
        root,
        origin,
        base,
        prs,
        entries,
        reviews,
        receipt,
        tmp_path,
        commands=commands,
        branch=branch,
    )


def test_h1_like_wave_materializes_size_growth_and_new_file_budget_row(
    tmp_path: Path,
) -> None:
    base_reasons = {
        PROBE: "base reason for probe within the 700-line ceiling",
        OTHER: "base reason for other within the 700-line ceiling",
    }
    root, origin, base = _size_repo(
        tmp_path, {PROBE: _lines(100, "P"), OTHER: _lines(60, "O")}, base_reasons
    )
    base_budgets = json.loads((root / BUDGETS).read_text(encoding="utf-8"))
    source_reasons = {
        **base_reasons,
        PROBE: "source PR fresh reason: probe adds measured field within the 700 ceiling",
    }
    pr1 = twm._branch(
        root,
        "lane/h1-one",
        {
            PROBE: _lines(105, "P"),
            OTHER: _lines(66, "O"),
            REASONS: _json(source_reasons),
            BUDGETS: _json({**base_budgets, PROBE: 699}),
        },
        base=base,
    )
    pr2 = twm._branch(root, "lane/h1-two", {FRESH: _lines(60, "F")}, base=base)
    reviews = tmp_path / "reviews"
    r1 = twm._review(reviews, 1, pr1)
    r2 = twm._review(reviews, 2, pr2)
    prs = [{"pr": 1, "head": pr1}, {"pr": 2, "head": pr2}]
    entries = [twm._entry(1, pr1, r1), twm._entry(2, pr2, r2)]
    receipt = tmp_path / "receipt.json"
    commands, seen = _commands()
    assert (
        _wrap_materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, commands, "wave/h1"
        )
        == 0
    )
    data = json.loads(receipt.read_text(encoding="utf-8"))
    assert [row["name"] for row in data["commands"]] == [
        "codegen docs-openapi",
        "size-pins --write --why",
        "rederive --commit",
        "rederive --check",
        "docs-drift",
    ]
    why = data["size_pins"]["why"]
    assert seen == [why]
    assert base[:9] in why and f"#1@{pr1[:9]}" in why and f"#2@{pr2[:9]}" in why
    assert data["size_pins"]["source_reasons_preserved"] is True
    assert BUDGETS in data["size_pins"]["changed_paths"]
    assert TEST_REL in data["size_pins"]["changed_paths"]
    assert REASONS not in data["size_pins"]["changed_paths"]
    source_tip = data["source_only_tip"]
    wave_tip = data["wave_tip"]
    source_only_changed = set(
        twm._run(root, "diff", "--name-only", f"{base}..{source_tip}").splitlines()
    )
    assert source_only_changed & derive_manifest.DERIVED_PATHS == set()
    assert twm._run(root, "rev-parse", f"{source_tip}:{BUDGETS}") == twm._run(
        root, "rev-parse", f"{base}:{BUDGETS}"
    )
    assert twm._run(root, "show", f"{source_tip}:{REASONS}") == _json(source_reasons).strip()
    assert twm._run(root, "show", f"{wave_tip}:{REASONS}") == twm._run(
        root, "show", f"{source_tip}:{REASONS}"
    )
    final_budgets = json.loads(twm._run(root, "show", f"{wave_tip}:{BUDGETS}"))
    assert final_budgets[PROBE] == 105 and final_budgets[OTHER] == 66
    assert final_budgets[FRESH] == 60
    assert all(
        value <= 700
        for rel, value in final_budgets.items()
        if rel.endswith(".py") and not rel.startswith("frontend/")
    )
    assert "699" in twm._run(root, "show", f"{pr1}:{BUDGETS}")
    assert twm._run(root, "rev-parse", "lane/h1-one") == pr1
    assert twm._run(root, "rev-parse", "lane/h1-two") == pr2
    assert data["source_equivalence"]["all_preserved"] is True
    assert data["derived_before_materialize"] == []
    assert BUDGETS in data["derived_changed_paths"]
    assert TEST_REL in data["derived_changed_paths"]
    twm._run(root, "checkout", "-q", "wave/h1")
    try:
        assert derive_gate.wave_materialized_derived_refresh(root, base) is True
    finally:
        twm._run(root, "checkout", "-q", BASE)


def test_wave_refuses_wave_tip_growth_above_ceiling(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reasons = {PROBE: "base reason: probe sits at the 700-line ceiling"}
    root, origin, base = _size_repo(tmp_path, {PROBE: _lines(700, "P")}, reasons)
    pr1 = twm._branch(
        root,
        "lane/too-big",
        {
            PROBE: _lines(705, "P"),
            REASONS: _json({PROBE: "source PR reason: probe grows past the ceiling"}),
        },
        base=base,
    )
    reviews = tmp_path / "reviews"
    r1 = twm._review(reviews, 1, pr1)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": pr1}]
    entries = [twm._entry(1, pr1, r1)]
    receipt = tmp_path / "receipt.json"
    commands, _seen = _commands()
    assert (
        _wrap_materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, commands, "wave/big"
        )
        == 1
    )
    err = capsys.readouterr().err
    assert "size-pins --write --why" in err and "ceiling" in err.lower()
    assert not receipt.exists()
    assert twm._run(root, "branch", "--list", "wave/big") == ""
    assert twm._run(root, "worktree", "list").count("wave-materialize-") == 0
    assert json.loads(twm._run(root, "show", f"{base}:{BUDGETS}"))[PROBE] == 700
    assert twm._run(root, "rev-parse", "lane/too-big") == pr1


@pytest.mark.parametrize("target", ["scripts/view.py", "backend/app/unowned.py"])
def test_wave_refuses_size_pins_writer_touching_non_owned_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], target: str
) -> None:
    reasons = {PROBE: "base reason for probe within the 700-line ceiling"}
    root, origin, base = _size_repo(tmp_path, {PROBE: _lines(100, "P")}, reasons)
    source_reasons = {PROBE: "source PR fresh reason: probe grows within the 700 ceiling"}
    pr1 = twm._branch(
        root,
        "lane/non-owned",
        {PROBE: _lines(105, "P"), REASONS: _json(source_reasons)},
        base=base,
    )
    reviews = tmp_path / "reviews"
    r1 = twm._review(reviews, 1, pr1)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": pr1}]
    entries = [twm._entry(1, pr1, r1)]
    receipt = tmp_path / "receipt.json"

    def bad_writer(tree: Path, _why: str) -> tuple[int, str]:
        path = tree / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            (path.read_text(encoding="utf-8") if path.exists() else "") + "TOUCH = 1\n",
            encoding="utf-8",
        )
        return 0, "wrote non-owned path"

    commands, _seen = _commands(on_size_pins=bad_writer)
    assert (
        _wrap_materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, commands, "wave/bad"
        )
        == 1
    )
    err = capsys.readouterr().err
    assert "non-owned" in err and target in err
    assert not receipt.exists()
    assert twm._run(root, "branch", "--list", "wave/bad") == ""
    assert twm._run(root, "worktree", "list").count("wave-materialize-") == 0


def test_wave_refuses_size_pins_writer_adding_source_reason_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base = _size_repo(tmp_path, {UNREASONED: _lines(60, "U")}, {})
    pr1 = twm._branch(
        root,
        "lane/unreasoned",
        {UNREASONED: _lines(66, "U")},
        base=base,
    )
    reviews = tmp_path / "reviews"
    r1 = twm._review(reviews, 1, pr1)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": pr1}]
    entries = [twm._entry(1, pr1, r1)]
    receipt = tmp_path / "receipt.json"
    commands, _seen = _commands()
    assert (
        _wrap_materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, commands, "wave/why"
        )
        == 1
    )
    err = capsys.readouterr().err
    assert "reason" in err.lower() and "source PR" in err
    assert not receipt.exists()
    assert twm._run(root, "branch", "--list", "wave/why") == ""
    assert twm._run(root, "worktree", "list").count("wave-materialize-") == 0


def test_wave_refuses_source_change_after_size_pins_and_cleans_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    reasons = {PROBE: "base reason for probe within the 700-line ceiling"}
    root, origin, base = _size_repo(tmp_path, {PROBE: _lines(100, "P")}, reasons)
    source_reasons = {PROBE: "source PR fresh reason: probe grows within the 700 ceiling"}
    pr1 = twm._branch(
        root,
        "lane/tamper",
        {PROBE: _lines(105, "P"), REASONS: _json(source_reasons)},
        base=base,
    )
    reviews = tmp_path / "reviews"
    r1 = twm._review(reviews, 1, pr1)
    prs: list[dict[str, Any]] = [{"pr": 1, "head": pr1}]
    entries = [twm._entry(1, pr1, r1)]
    receipt = tmp_path / "receipt.json"
    commands, _seen = _commands()

    def tampering_commit(tree: Path) -> tuple[int, str]:
        checked = proc.run(
            [sys.executable, "scripts/size_pins.py", "--check"], cwd=tree, timeout=60
        )
        if checked.code != 0:
            return checked.code, str(checked.stderr or "")[-300:]
        _write(tree, PROBE, _lines(105, "Q"))
        _write(tree, "docs/concepts.md", "derived concepts")
        twm._commit_paths(
            tree,
            [
                PROBE,
                "docs/concepts.md",
                "openapi.json",
                "frontend/src/lib/api/generated/client.ts",
            ],
            "tampered source",
        )
        return 0, "tampered"

    commands = wm.Commands(
        codegen=commands.codegen,
        size_pins=commands.size_pins,
        rederive_commit=tampering_commit,
        rederive_check=commands.rederive_check,
        docs_drift=commands.docs_drift,
    )
    assert (
        _wrap_materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, commands, "wave/src"
        )
        == 1
    )
    assert "source-equivalence mismatch" in capsys.readouterr().err
    assert not receipt.exists()
    assert twm._run(root, "branch", "--list", "wave/src") == ""
    assert twm._run(root, "worktree", "list").count("wave-materialize-") == 0


def test_default_commands_size_pins_uses_canonical_writer_and_wave_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[list[str]] = []

    def fake(argv: list[str], cwd: Path, timeout: float) -> tuple[int, str]:
        seen.append(list(argv))
        return 0, "ok"

    monkeypatch.setattr(wm, "_run_argv", fake)
    commands = wm.default_commands("fallback wave reason")
    assert commands.size_pins(tmp_path, "frozen wave reason") == (0, "ok")
    argv = seen[0]
    assert any(str(part).endswith("scripts/size_pins.py") for part in argv)
    assert argv[-3:] == ["--write", "--why", "frozen wave reason"]
