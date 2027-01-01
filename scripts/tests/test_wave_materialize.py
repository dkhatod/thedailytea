"""Wave materializer: source-only convergence, receipt and gate/conflict refusals on temp repos."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import wave_materialize as wm  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BASE = "revamp/backend-revamp"
LINE_FILE = "scripts/tests/test_script_cli_imports.py"
LINE_TEXT = "def test_base():\n    assert True\n\n#: pin.\nEXPECTED = 1\n"
STYLE_ROWS = "frontend/src/lib/settingsV5/generated/styleRows.ts"
FACE_CSS = "frontend/src/lib/curated/curated-fonts.css"
FACE_PINS = "frontend/static/fonts/curated/shipped-assets-pins.json"
SCHEMA_FILE = "docs/schema.md"
SCHEMA_BASE = (
    "# Schema\n\n"
    "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->\n\n"
    "CREATE TABLE old_table (id UUID);\n\n"
    "<!-- GENERATED-DDL: end -->\n\n"
    "Hand prose stays source-owned.\n"
)


def _run(root: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=root, timeout=60)
    assert done.code == 0, (args, done.stdout, done.stderr)
    return str(done.stdout).strip()


def _repo(tmp_path: Path) -> tuple[Path, Path, str]:
    root = tmp_path / "repo"
    root.mkdir()
    origin = tmp_path / "origin.git"
    _run(tmp_path, "init", "--bare", "-q", str(origin))
    _run(root, "init", "-q", "-b", BASE)
    _run(root, "config", "user.email", "t@example.com")
    _run(root, "config", "user.name", "t")
    _run(root, "remote", "add", "origin", str(origin))
    files = {
        "backend/app/source1.py": "VALUE = 1\n",
        "backend/app/source2.py": "VALUE = 1\n",
        "shared.py": "A = 1\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 1\n",
        "scripts/view.py": '"""hand view."""\nVALUE = 1\n',
        "harness/scripts.toml": ("header = 1\nbody1 = 1\nbody2 = 1\nbody3 = 1\nfooter = 1\n"),
        "pyproject.toml": "header = 1\nbody1 = 1\nbody2 = 1\nbody3 = 1\nfooter = 1\n",
        "scripts/concepts.json": "{}\n",
        "docs/concepts.md": "base concepts\n",
        STYLE_ROWS: "// base rows\n",
        FACE_CSS: "/* base fonts */\n",
        FACE_PINS: "{}\n",
        SCHEMA_FILE: SCHEMA_BASE,
        "scripts/size_budgets.json": "{}\n",
        "scripts/reachable_pins.json": "{}\n",
        "scripts/scripts_inventory.json": "{}\n",
        "harness/report/report.md": "report\n",
        "harness/report/report.html": "<html></html>\n",
        "scripts/tip_stamps.json": "{}\n",
        "openapi.json": "{}\n",
        "frontend/src/lib/api/generated/client.ts": "export {};\n",
        LINE_FILE: LINE_TEXT,
        "scripts/review_verdict.py": (
            "import json, sys\n"
            "data=json.load(open(sys.argv[sys.argv.index('--check')+1]))\n"
            "bad = data.get('verdict') == 'not yet worth reading' or data.get('blockers')\n"
            "print('NOT LANDABLE' if bad else 'OK')\n"
            "sys.exit(1 if bad else 0)\n"
        ),
    }
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _run(root, "add", "-A")
    _run(root, "commit", "-qm", "base")
    _run(root, "branch", "-M", BASE)
    base = _run(root, "rev-parse", "HEAD")
    _run(root, "push", "-q", "origin", f"{BASE}:refs/heads/{BASE}")
    return root, origin, base


def _branch(root: Path, name: str, files: dict[str, str], *, base: str | None = None) -> str:
    _run(root, "checkout", "-q", "-B", name, base or BASE)
    if not files:
        files = {f"head-{name.replace('/', '-')}.txt": name + "\n"}
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    _run(root, "add", "-A")
    _run(root, "commit", "-qm", name)
    sha = _run(root, "rev-parse", "HEAD")
    _run(root, "checkout", "-q", BASE)
    return sha


def _review(review_dir: Path, pr: int, head: str, **extra: object) -> str:
    name = f"review-pr{pr}.json"
    data: dict[str, object] = {
        "lane": f"lane/pr{pr}",
        "sha": head,
        "verdict": "trustworthy",
        "blockers": [],
        "followups": [],
        "could_not_check": [],
        "revamp_criteria_gate": {"disposition": "PASS", "rationale": "test"},
    }
    data.update(extra)
    review_dir.mkdir(parents=True, exist_ok=True)
    (review_dir / name).write_text(json.dumps(data), encoding="utf-8")
    return name


def _entry(pr: int, head: str, review_file: str, **over: object) -> dict[str, object]:
    row: dict[str, object] = {
        "pr": pr,
        "head": head,
        "state": "OPEN",
        "draft": False,
        "owner_hold": False,
        "unknown": [],
        "ready": True,
        "blockers": [],
        "wave_ownership": {"eligible": False, "owned_blockers": [], "remaining_blockers": []},
        "review": {"file": review_file, "match_live_head": True, "blockers_count": 0, "sha": head},
        "review_currency": {"exit": 0, "status": "ok", "detail": "CURRENCY OK"},
        "required_pr_ci": {"state": "success", "runs": [], "detail": "success"},
        "merge_tree": {
            "status": "clean",
            "conflict_kind": "none",
            "semantic_conflicts": [],
            "derived_conflicts": [],
        },
        "mergeable": "MERGEABLE",
        "merge_state": "CLEAN",
    }
    row.update(over)
    return row


def _commit_paths(root: Path, paths: list[str], message: str) -> None:
    _run(root, "add", "--", *paths)
    _run(root, "commit", "-qm", message)


def _commands() -> wm.Commands:
    def codegen(tree: Path) -> tuple[int, str]:
        (tree / "openapi.json").write_text('{"openapi":"3.1.0"}\n', encoding="utf-8")
        (tree / "frontend/src/lib/api/generated/client.ts").write_text(
            "export type Generated = string;\n", encoding="utf-8"
        )
        return 0, "fake codegen"

    def rederive_commit(tree: Path) -> tuple[int, str]:
        (tree / "docs/concepts.md").write_text("derived concepts\n", encoding="utf-8")
        (tree / "scripts/size_budgets.json").write_text('{"x": 1}\n', encoding="utf-8")
        (tree / "scripts/tip_stamps.json").write_text('{"sha": "derived"}\n', encoding="utf-8")
        (tree / STYLE_ROWS).write_text("// derived rows\n", encoding="utf-8")
        (tree / FACE_CSS).write_text("/* derived fonts */\n", encoding="utf-8")
        _commit_paths(
            tree,
            [
                "docs/concepts.md",
                "scripts/size_budgets.json",
                "scripts/tip_stamps.json",
                "openapi.json",
                "frontend/src/lib/api/generated/client.ts",
                STYLE_ROWS,
                FACE_CSS,
            ],
            "fake rederive",
        )
        return 0, "fake rederive"

    return wm.Commands(
        codegen=codegen,
        size_pins=lambda _tree, _why: (0, "fake size pins"),
        rederive_commit=rederive_commit,
        rederive_check=lambda tree: (0, "clean"),
        docs_drift=lambda tree: (0, "no drift"),
    )


def _materialize(
    root: Path,
    origin: Path,
    base: str,
    prs: list[dict[str, object]],
    entries: list[dict[str, object]],
    review_dir: Path,
    receipt: Path,
    tmp_path: Path,
    **over: object,
) -> int:
    return wm.materialize(
        root,
        base,
        prs,
        {"entries": entries},
        review_dir,
        receipt,
        branch=over.pop("branch", "wave/test"),
        remote="origin",
        base_ref=BASE,
        commands=over.pop("commands", _commands()),
        **over,
    )


def _wave(
    tmp_path: Path,
    head1_files: dict[str, str],
    head2_files: dict[str, str],
    *,
    review_over: dict[int, dict[str, object]] | None = None,
) -> tuple[Path, Path, str, list[dict[str, Any]], list[dict[str, Any]], Path, Path]:
    root, origin, base = _repo(tmp_path)
    h1 = _branch(root, "lane/one", head1_files, base=base)
    h2 = _branch(root, "lane/two", head2_files, base=base)
    reviews = tmp_path / "reviews"
    r1 = _review(reviews, 1, h1, **((review_over or {}).get(1, {})))
    r2 = _review(reviews, 2, h2, **((review_over or {}).get(2, {})))
    prs = [{"pr": 1, "head": h1}, {"pr": 2, "head": h2}]
    entries = [_entry(1, h1, r1), _entry(2, h2, r2)]
    return root, origin, base, prs, entries, reviews, tmp_path / "receipt.json"


def test_source_only_wave_materializes_codegen_once_and_emits_receipt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {
            "backend/app/source1.py": "VALUE = 2\n",
            "docs/concepts.md": "stale generated one\n",
            "openapi.json": "stale one\n",
            "scripts/tip_stamps.json": "stale one\n",
        },
        {
            "backend/app/source2.py": "VALUE = 3\n",
            LINE_FILE: LINE_TEXT.replace("EXPECTED = 1", "EXPECTED = 9")
            + "\ndef test_two():\n    assert 2\n",
            "scripts/tip_stamps.json": "stale two\n",
        },
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    assert data["base"]["sha"] == base and data["base"]["live_checked"] is True
    assert data["no_push"] is True and data["no_merge"] is True
    assert data["derived_before_materialize"] == []
    assert data["source_only_tip"] != data["wave_tip"]
    assert [c["name"] for c in data["commands"]] == [
        "codegen docs-openapi",
        "size-pins --write --why",
        "rederive --commit",
        "rederive --check",
        "docs-drift",
    ]
    assert all(c["exit"] == 0 for c in data["commands"])
    eq = data["source_equivalence"]
    assert eq["all_preserved"] is True
    assert eq["prs"]["1"]["criteria_disposition"] == "PASS"
    assert eq["prs"]["1"]["source_files"]["backend/app/source1.py"]["status"] == "exact"
    assert eq["prs"]["2"]["source_files"]["backend/app/source2.py"]["status"] == "exact"
    line = eq["prs"]["2"]["source_files"][LINE_FILE]
    assert line["status"] == "line_hand_exact"
    assert "openapi.json" in data["derived_changed_paths"]
    assert "scripts/tip_stamps.json" in data["derived_changed_paths"]
    assert _run(root, "branch", "--list", "wave/test")
    assert _run(root, "ls-remote", "origin", "refs/heads/wave/test") == ""
    assert _run(origin, "rev-parse", BASE) == base
    assert _run(root, "worktree", "list").count("wave-materialize-") == 0
    assert "green" in capsys.readouterr().out


def test_source_only_resets_derived_and_pins_but_preserves_hand_source(
    tmp_path: Path,
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {
            "scripts/view.py": '"""hand view."""\nVALUE = 2\n',
            "docs/concepts.md": "stale generated\n",
        },
        {"backend/app/source2.py": "VALUE = 3\n"},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    source_tip = data["source_only_tip"]
    assert _run(root, "diff", "--name-only", f"{base}..{source_tip}").splitlines() == [
        "backend/app/source2.py",
        "scripts/view.py",
    ]
    assert "VALUE = 2" in _run(root, "show", f"{data['wave_tip']}:scripts/view.py")


def test_tree_style_exports_are_reset_and_rederived(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {
            STYLE_ROWS: "// stale rows\n",
            FACE_CSS: "/* stale fonts */\n",
            "backend/app/source1.py": "VALUE = 2\n",
        },
        {"backend/app/source2.py": "VALUE = 3\n"},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    source_tip = data["source_only_tip"]
    touched = _run(root, "diff", "--name-only", f"{base}..{source_tip}").splitlines()
    assert STYLE_ROWS not in touched and FACE_CSS not in touched
    tip = data["wave_tip"]
    assert _run(root, "show", f"{tip}:{STYLE_ROWS}") == "// derived rows"
    assert _run(root, "show", f"{tip}:{FACE_CSS}") == "/* derived fonts */"
    assert STYLE_ROWS in data["derived_changed_paths"]
    assert FACE_CSS in data["derived_changed_paths"]


def test_section_generated_change_in_source_pr_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {SCHEMA_FILE: SCHEMA_BASE.replace("CREATE TABLE old_table", "CREATE TABLE lane_one")},
        {"backend/app/source2.py": "VALUE = 3\n"},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    err = capsys.readouterr().err
    assert SCHEMA_FILE in err and "derived paths" in err
    assert not receipt.exists()


def test_section_conflict_refuses_and_names_section_owner(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {SCHEMA_FILE: SCHEMA_BASE.replace("CREATE TABLE old_table", "CREATE TABLE lane_one")},
        {SCHEMA_FILE: SCHEMA_BASE.replace("CREATE TABLE old_table", "CREATE TABLE lane_two")},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    err = capsys.readouterr().err
    assert SCHEMA_FILE in err and "section" in err
    assert not receipt.exists()


def test_section_hand_prose_preserved_when_base_generated_block_moves(tmp_path: Path) -> None:
    root, origin, base = _repo(tmp_path)
    old = base
    prose = SCHEMA_BASE + "\nA lane clarifies the hand prose.\n"
    head = _branch(root, "lane/prose", {SCHEMA_FILE: prose}, base=old)
    _run(root, "checkout", "-q", BASE)
    (root / SCHEMA_FILE).write_text(
        SCHEMA_BASE.replace("CREATE TABLE old_table", "CREATE TABLE new_table"),
        encoding="utf-8",
    )
    _run(root, "commit", "-aqm", "schema advance")
    new_base = _run(root, "rev-parse", "HEAD")
    _run(root, "push", "-q", "origin", f"{BASE}:refs/heads/{BASE}")
    reviews = tmp_path / "reviews"
    review = _review(reviews, 1, head)
    prs: list[dict[str, object]] = [{"pr": 1, "head": head}]
    entries = [_entry(1, head, review)]
    receipt = tmp_path / "receipt.json"
    assert _materialize(root, origin, new_base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    assert data["source_equivalence"]["prs"]["1"]["source_files"][SCHEMA_FILE]["status"] == (
        "section_hand_exact"
    )
    tip = data["wave_tip"]
    shown = _run(root, "show", f"{tip}:{SCHEMA_FILE}")
    assert "CREATE TABLE new_table" in shown and "A lane clarifies" in shown


def test_line_pinned_conflict_resolves_and_resets_to_base_pin(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {
            LINE_FILE: "def test_one():\n    assert 1\n\n"
            + LINE_TEXT.replace("EXPECTED = 1", "EXPECTED = 2")
        },
        {
            LINE_FILE: LINE_TEXT.replace("EXPECTED = 1", "EXPECTED = 3"),
            "backend/app/source2.py": "VALUE = 3\n",
        },
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    tip = json.loads(receipt.read_text())["wave_tip"]
    text = _run(root, "show", f"{tip}:{LINE_FILE}")
    assert "EXPECTED = 1" in text and "def test_one():" in text


def test_line_pinned_change_is_reset_and_hand_line_preserved(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {
            LINE_FILE: LINE_TEXT.replace("EXPECTED = 1", "EXPECTED = 9")
            + "\ndef test_one():\n    assert 1\n"
        },
        {"backend/app/source2.py": "VALUE = 3\n"},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    tip = json.loads(receipt.read_text())["wave_tip"]
    text = _run(root, "show", f"{tip}:{LINE_FILE}")
    assert "EXPECTED = 1" in text
    assert "def test_one():" in text


@pytest.mark.parametrize(
    ("change", "needle"),
    [
        ({"revamp_criteria_gate": {"disposition": "FIX-IN-PR"}}, "not PASS"),
        ({"revamp_criteria_gate": {}}, "no recorded revamp criteria"),
        ({"delta_files": ["x"]}, "no recorded revamp criteria"),
    ],
)
def test_preflight_refuses_missing_or_non_pass_criteria(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: dict[str, object], needle: str
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path, {"backend/app/source1.py": "VALUE = 2\n"}, {}
    )
    data = json.loads((reviews / "review-pr1.json").read_text())
    data.pop("revamp_criteria_gate", None)
    if "revamp_criteria_gate" in change:
        data["revamp_criteria_gate"] = change["revamp_criteria_gate"]
    (reviews / "review-pr1.json").write_text(json.dumps(data))
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    assert needle in capsys.readouterr().err
    assert not receipt.exists()


@pytest.mark.parametrize(
    ("entry_change", "needle"),
    [
        ({"owner_hold": True}, "owner hold"),
        (
            {"review_currency": {"exit": 1, "status": "refused", "detail": "stale"}},
            "review_currency exit 1",
        ),
        (
            {"required_pr_ci": {"state": "failure", "runs": [], "detail": "red"}},
            "required PR CI state failure",
        ),
        (
            {
                "merge_tree": {
                    "status": "conflicts",
                    "conflict_kind": "semantic",
                    "semantic_conflicts": ["a.py"],
                    "derived_conflicts": [],
                },
                "blockers": ["merge:semantic_conflicts"],
                "mergeable": "CONFLICTING",
                "merge_state": "DIRTY",
            },
            "semantic conflicts",
        ),
    ],
)
def test_preflight_refuses_each_gate(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    entry_change: dict[str, object],
    needle: str,
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path, {"backend/app/source1.py": "VALUE = 2\n"}, {}
    )
    entries[0].update(entry_change)
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    assert needle in capsys.readouterr().err
    assert not receipt.exists()


def test_wave_owned_derived_conflict_blockers_are_accepted(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {"backend/app/source1.py": "VALUE = 2\n", "scripts/tip_stamps.json": "one\n"},
        {"backend/app/source2.py": "VALUE = 3\n", "scripts/tip_stamps.json": "two\n"},
    )
    owned = ["merge:derived_conflicts", "mergeable:CONFLICTING", "merge_state:DIRTY", "sync:needed"]
    for entry in entries:
        entry.update(
            {
                "ready": False,
                "blockers": owned,
                "mergeable": "CONFLICTING",
                "merge_state": "DIRTY",
                "wave_ownership": {
                    "eligible": True,
                    "owned_blockers": owned,
                    "remaining_blockers": [],
                },
                "merge_tree": {
                    "status": "conflicts",
                    "conflict_kind": "derived",
                    "semantic_conflicts": [],
                    "derived_conflicts": ["scripts/tip_stamps.json"],
                },
            }
        )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text())
    assert data["source_equivalence"]["all_preserved"] is True


def test_hand_owned_conflict_refuses_and_never_resolves_to_ours(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {"scripts/view.py": '"""hand view."""\nVALUE = 2\n'},
        {"scripts/view.py": '"""hand view."""\nVALUE = 3\n'},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    err = capsys.readouterr().err
    assert "scripts/view.py" in err and "hand" in err
    assert not receipt.exists()
    assert _run(root, "branch", "--list", "wave/test") == ""
    assert _run(root, "ls-remote", "origin", "refs/heads/wave/test") == ""


def test_line_hand_conflict_refuses(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {LINE_FILE: LINE_TEXT + "\ndef test_one():\n    assert 1\n"},
        {LINE_FILE: LINE_TEXT + "\ndef test_two():\n    assert 2\n"},
    )
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    assert LINE_FILE in capsys.readouterr().err
    assert not receipt.exists()


def test_codegen_failure_is_exit_2_not_measured_and_writes_no_receipt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path, {"backend/app/source1.py": "VALUE = 2\n"}, {}
    )
    commands = wm.Commands(
        codegen=lambda tree: (1, "npx offline"),
        size_pins=lambda _tree, _why: (0, "never"),
        rederive_commit=lambda tree: (0, "never"),
        rederive_check=lambda tree: (0, "never"),
        docs_drift=lambda tree: (0, "never"),
    )
    assert (
        _materialize(
            root,
            origin,
            base,
            prs,
            entries,
            reviews,
            receipt,
            tmp_path,
            commands=commands,
            branch="wave/offline",
        )
        == 2
    )
    assert "NOT MEASURED" in capsys.readouterr().err
    assert not receipt.exists()
    assert _run(root, "branch", "--list", "wave/offline") == ""


def test_rederive_db_unavailable_is_exit_2_not_measured_and_writes_no_receipt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path, {"backend/app/source1.py": "VALUE = 2\n"}, {}
    )
    commands = wm.Commands(
        codegen=lambda tree: (0, "fake codegen"),
        size_pins=lambda _tree, _why: (0, "never"),
        rederive_commit=lambda tree: (2, "[schema-doc] NOT MEASURED: no database reachable"),
        rederive_check=lambda tree: (0, "never"),
        docs_drift=lambda tree: (0, "never"),
    )
    assert (
        _materialize(
            root,
            origin,
            base,
            prs,
            entries,
            reviews,
            receipt,
            tmp_path,
            commands=commands,
            branch="wave/db-down",
        )
        == 2
    )
    err = capsys.readouterr().err
    assert "NOT MEASURED" in err and "schema doc/DB fail-closed" in err
    assert not receipt.exists()
    assert _run(root, "branch", "--list", "wave/db-down") == ""


def test_wave_tip_commits_regenerated_schema_doc_and_reports_it(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path, {"backend/app/source1.py": "VALUE = 2\n"}, {}
    )

    def rederive_commit(tree: Path) -> tuple[int, str]:
        (tree / SCHEMA_FILE).write_text(
            SCHEMA_BASE.replace("old_table", "derived_table"), encoding="utf-8"
        )
        _commit_paths(tree, [SCHEMA_FILE], "fake schema doc")
        return 0, "schema doc"

    commands = wm.Commands(
        codegen=lambda tree: (0, "fake codegen"),
        size_pins=lambda _tree, _why: (0, "never"),
        rederive_commit=rederive_commit,
        rederive_check=lambda tree: (0, "clean"),
        docs_drift=lambda tree: (0, "no drift"),
    )
    assert (
        _materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, commands=commands
        )
        == 0
    )
    data = json.loads(receipt.read_text(encoding="utf-8"))
    assert SCHEMA_FILE in data["derived_changed_paths"]
    assert "derived_table" in _run(root, "show", f"{data['wave_tip']}:{SCHEMA_FILE}")


def test_live_base_mismatch_refuses_before_building(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path, {"backend/app/source1.py": "VALUE = 2\n"}, {}
    )
    newer = _branch(root, "lane/newer", {"newer.py": "X = 1\n"}, base=base)
    _run(root, "push", "-q", "origin", f"{newer}:refs/heads/{BASE}")
    assert _materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 1
    assert not receipt.exists()


def test_source_equivalence_mismatch_refuses_and_declared_delta_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, origin, base, prs, entries, reviews, receipt = _wave(
        tmp_path,
        {"shared.py": "A = 2\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 1\n"},
        {"shared.py": "A = 1\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 2\n"},
    )
    assert (
        _materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, branch="wave/mismatch"
        )
        == 1
    )
    assert "source-equivalence mismatch" in capsys.readouterr().err
    assert not receipt.exists()
    for _pr, head_file in ((1, "review-pr1.json"), (2, "review-pr2.json")):
        data = json.loads((reviews / head_file).read_text())
        data.update(
            {
                "delta_files": ["shared.py"],
                "delta_evidence": "disjoint lines merged on current base",
                "delta_kind": "declared-sync",
            }
        )
        (reviews / head_file).write_text(json.dumps(data))
    assert (
        _materialize(
            root, origin, base, prs, entries, reviews, receipt, tmp_path, branch="wave/declared"
        )
        == 0
    )
    eq = json.loads(receipt.read_text())["source_equivalence"]
    assert eq["prs"]["1"]["source_files"]["shared.py"]["status"] == "declared_delta"
    assert eq["prs"]["2"]["source_files"]["shared.py"]["status"] == "declared_delta"
