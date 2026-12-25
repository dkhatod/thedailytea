"""Wave-owned hub union: manifest ownership, union merge, materializer receipt and refusals."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import derived_conflict  # noqa: E402  # pyrefly: ignore[missing-import]
import test_wave_materialize as twm  # noqa: E402  # pyrefly: ignore[missing-import]
import test_wave_source_equivalence as tse  # noqa: E402  # pyrefly: ignore[missing-import]
import wave_source as ws  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

UNION = "union"
HUB_DOCS = (
    "docs/composition-packs.md",
    "docs/procedural-sections.md",
    "docs/plugins.md",
    "docs/data-model.md",
    "docs/auth-and-api.md",
    "docs/extension-seams.md",
    "docs/picture-facts.md",
    "docs/reader.md",
    "docs/tooling.md",
)
HUB_LEDGERS = ("scripts/size_debt_reasons.json", "backend/vulture_whitelist.py")
COMP_BASE = "# Composition packs\n\nIntro paragraph.\n\n## Pack contract\n\nBody paragraph.\n"
PROC_BASE = (
    "# Procedural sections\n\n"
    "Installed packs are `record_room` and `night_out`; both are data-only.\n"
)


def test_manifest_declares_wave_owned_hub_union() -> None:
    classes = {row.path: row.ownership_class for row in derive_manifest.OWNERSHIP}
    for path in (*HUB_DOCS, *HUB_LEDGERS):
        assert classes.get(path) == getattr(derive_manifest, "UNION", UNION), path
        row = derive_manifest.owner_for(path)
        assert row is not None and row.owner == "integration/wave", path
        assert row.pr_may_edit is True and row.writer == "source", path
        assert row.check == "" and row.refresh == "", path
    assert "union" in derive_manifest.CLASSES
    assert derive_manifest.manifest_problems(REPO) == []
    view = derive_manifest.ownership_view()
    assert set(view["union_paths"]) >= {*HUB_DOCS, *HUB_LEDGERS}
    assert not (set(view["union_paths"]) & derive_manifest.DERIVED_PATHS)
    assert derive_manifest.ownership_class("scripts/compose_ext.py") is None


def test_json_hub_union_merges_disjoint_keys_and_combines_string_reasons() -> None:
    path = "scripts/size_debt_reasons.json"
    base = json.dumps({"a.py": "old", "b.py": "old"}, indent=2) + "\n"
    ours = json.dumps({"a.py": "one", "b.py": "old", "c.py": "new one"}, indent=2) + "\n"
    theirs = json.dumps({"a.py": "old", "b.py": "two", "d.py": "new two"}, indent=2) + "\n"
    ok, merged, why = derived_conflict.union_merge(path, base, ours, theirs)
    assert ok and why == "" and merged is not None
    data = json.loads(merged)
    assert data == {"a.py": "one", "b.py": "two", "c.py": "new one", "d.py": "new two"}
    assert list(data)[:2] == ["a.py", "b.py"]
    both_ours = json.dumps({"a.py": "one", "b.py": "old"}, indent=2) + "\n"
    both_theirs = json.dumps({"a.py": "other", "b.py": "old"}, indent=2) + "\n"
    ok_both, text_both, why_both = derived_conflict.union_merge(path, base, both_ours, both_theirs)
    assert ok_both and why_both == "" and text_both is not None
    assert json.loads(text_both)["a.py"] == "one | other"
    delete_vs_edit = derived_conflict.union_merge(
        path, base, both_ours, json.dumps({"b.py": "old"}, indent=2) + "\n"
    )
    assert delete_vs_edit[0] is False and delete_vs_edit[1] is None
    non_string = derived_conflict.union_merge(
        path,
        json.dumps({"a.py": 1}, indent=2) + "\n",
        json.dumps({"a.py": 2}, indent=2) + "\n",
        json.dumps({"a.py": 3}, indent=2) + "\n",
    )
    assert non_string[0] is False and "a.py" in non_string[2]
    same = derived_conflict.union_merge(path, base, ours, ours)
    assert same == (True, ours, "")


def test_text_hub_union_merges_adjacent_blocks_and_intra_line_edits() -> None:
    comp_base = COMP_BASE
    comp_ours = comp_base.replace(
        "Intro paragraph.\n\n", "Intro paragraph.\n\nFirst timing fact.\n\n"
    )
    comp_theirs = comp_base.replace(
        "Intro paragraph.\n\n", "Intro paragraph.\n\nSecond recipe fact.\n\n"
    )
    ok, merged, _why = derived_conflict.union_merge(
        "docs/composition-packs.md", comp_base, comp_ours, comp_theirs
    )
    assert ok and merged is not None
    assert "First timing fact." in merged and "Second recipe fact." in merged
    assert merged.count("Intro paragraph.") == 1
    assert merged.index("First") < merged.index("Second")
    proc_ours = PROC_BASE.replace(
        "are `record_room` and `night_out`", "are `record_room`, `night_out` and `release_room`"
    )
    proc_theirs = PROC_BASE.replace(
        "both are data-only.", "both are data-only. There is no section recipe."
    )
    ok2, merged2, _why2 = derived_conflict.union_merge(
        "docs/procedural-sections.md", PROC_BASE, proc_ours, proc_theirs
    )
    assert ok2 and merged2 is not None
    line = [one for one in merged2.splitlines() if "Installed packs are" in one]
    assert len(line) == 1
    assert "`release_room`" in line[0] and "There is no section recipe." in line[0]
    identical = derived_conflict.union_merge(
        "docs/procedural-sections.md", PROC_BASE, proc_ours, proc_ours
    )
    assert identical == (True, proc_ours, "")


def _hub_base(root: Path, origin: Path, base: str) -> str:
    return tse._advance_base(
        root,
        origin,
        {
            "docs/composition-packs.md": COMP_BASE,
            "docs/procedural-sections.md": PROC_BASE,
            "scripts/size_debt_reasons.json": (
                json.dumps({"a.py": "old a", "b.py": "old b"}, indent=2) + "\n"
            ),
            "backend/vulture_whitelist.py": "# whitelist\nalpha = None\n_ = alpha\n",
        },
    )


def _hub_pr1() -> dict[str, str]:
    return {
        "backend/app/source1.py": "VALUE = 2\n",
        "docs/composition-packs.md": COMP_BASE.replace(
            "Intro paragraph.\n\n", "Intro paragraph.\n\nFirst timing fact.\n\n"
        ),
        "docs/procedural-sections.md": PROC_BASE.replace(
            "are `record_room` and `night_out`",
            "are `record_room`, `night_out` and `release_room`",
        ),
        "scripts/size_debt_reasons.json": (
            json.dumps({"a.py": "one", "b.py": "old b", "c.py": "new one"}, indent=2) + "\n"
        ),
        "backend/vulture_whitelist.py": (
            "# whitelist\nalpha = None\n_ = alpha\nbeta = None\n_ = beta\n"
        ),
    }


def _hub_pr2() -> dict[str, str]:
    return {
        "backend/app/source2.py": "VALUE = 3\n",
        "docs/composition-packs.md": COMP_BASE.replace(
            "Intro paragraph.\n\n", "Intro paragraph.\n\nSecond recipe fact.\n\n"
        ),
        "docs/procedural-sections.md": PROC_BASE.replace(
            "both are data-only.", "both are data-only. There is no section recipe."
        ),
        "scripts/size_debt_reasons.json": (
            json.dumps({"a.py": "old a", "b.py": "two", "d.py": "new two"}, indent=2) + "\n"
        ),
        "backend/vulture_whitelist.py": (
            "# whitelist\nalpha = None\n_ = alpha\ngamma = None\n_ = gamma\n"
        ),
    }


def _hub_wave(tmp_path: Path) -> tuple[Path, Path, str, list[dict], list[dict], Path, Path]:
    root, origin, _base = twm._repo(tmp_path)
    base = _hub_base(root, origin, _base)
    h1 = twm._branch(root, "lane/hub-one", _hub_pr1(), base=base)
    h2 = twm._branch(root, "lane/hub-two", _hub_pr2(), base=base)
    reviews = tmp_path / "reviews"
    r1 = twm._review(reviews, 1, h1)
    r2 = twm._review(reviews, 2, h2)
    prs = [{"pr": 1, "head": h1}, {"pr": 2, "head": h2}]
    entries = [twm._entry(1, h1, r1), twm._entry(2, h2, r2)]
    return root, origin, base, prs, entries, reviews, tmp_path / "receipt.json"


def test_wave_materialize_admits_hub_union_and_marks_receipt(tmp_path: Path) -> None:
    root, origin, base, prs, entries, reviews, receipt = _hub_wave(tmp_path)
    assert twm._materialize(root, origin, base, prs, entries, reviews, receipt, tmp_path) == 0
    data = json.loads(receipt.read_text(encoding="utf-8"))
    eq = data["source_equivalence"]
    assert eq["all_preserved"] is True
    tip = data["wave_tip"]
    comp = twm._run(root, "show", f"{tip}:docs/composition-packs.md")
    assert "First timing fact." in comp and "Second recipe fact." in comp
    proc = twm._run(root, "show", f"{tip}:docs/procedural-sections.md")
    assert "`release_room`" in proc and "There is no section recipe." in proc
    ledger = json.loads(twm._run(root, "show", f"{tip}:scripts/size_debt_reasons.json"))
    assert ledger == {
        "a.py": "one",
        "b.py": "two",
        "c.py": "new one",
        "d.py": "new two",
    }
    whitelist = twm._run(root, "show", f"{tip}:backend/vulture_whitelist.py")
    assert (
        "beta = None" in whitelist
        and "gamma = None" in whitelist
        and whitelist.count("alpha = None") == 1
    )
    for pr in ("1", "2"):
        row = eq["prs"][pr]["source_files"]
        for path in (
            "docs/composition-packs.md",
            "docs/procedural-sections.md",
            "scripts/size_debt_reasons.json",
            "backend/vulture_whitelist.py",
        ):
            assert row[path]["status"] == "wave_union_exact", (pr, path, row[path])
    assert data["derived_before_materialize"] == []
    assert "scripts/size_debt_reasons.json" not in data["derived_changed_paths"]


def test_wave_union_same_ledger_key_keeps_both_reasons(tmp_path: Path) -> None:
    root, _origin, base, _prs, _entries, _reviews, _receipt = _hub_wave(tmp_path)
    ours = _hub_pr1()
    theirs = _hub_pr2()
    theirs["scripts/size_debt_reasons.json"] = (
        json.dumps({"a.py": "two", "b.py": "old b", "d.py": "new two"}, indent=2) + "\n"
    )
    h1 = twm._branch(root, "lane/both-one", ours, base=base)
    h2 = twm._branch(root, "lane/both-two", theirs, base=base)
    tip, _steps = ws.build_source_only(root, base, [{"pr": 1, "head": h1}, {"pr": 2, "head": h2}])
    data = json.loads(twm._run(root, "show", f"{tip}:scripts/size_debt_reasons.json"))
    assert data["a.py"] == "one | two"
    assert data["b.py"] == "old b" and data["c.py"] == "new one" and data["d.py"] == "new two"


def test_semantic_source_conflict_is_still_refused(tmp_path: Path) -> None:
    root, _origin, base, _prs, _entries, _reviews, _receipt = _hub_wave(tmp_path)
    first = _hub_pr1()
    second = _hub_pr2()
    first["backend/app/source1.py"] = "A = 2\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 1\n"
    second["backend/app/source1.py"] = "A = 1\nX1 = 1\nX2 = 1\nX3 = 1\nX4 = 1\nZ = 2\n"
    h1 = twm._branch(root, "lane/src-one", first, base=base)
    h2 = twm._branch(root, "lane/src-two", second, base=base)
    with pytest.raises(ws.Refusal) as caught:
        ws.build_source_only(root, base, [{"pr": 1, "head": h1}, {"pr": 2, "head": h2}])
    assert "non-mechanical conflict" in caught.value.message
    assert "backend/app/source1.py" in caught.value.message


def test_derive_gate_allows_union_hub_source_edits(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "backend").mkdir()
    for rel, text in (
        ("docs/composition-packs.md", COMP_BASE),
        ("scripts/size_debt_reasons.json", "{}\n"),
        ("backend/vulture_whitelist.py", "alpha = None\n_ = alpha\n"),
    ):
        (tmp_path / rel).write_text(text, encoding="utf-8")
    (tmp_path / "docs" / "composition-packs.md").write_text(
        COMP_BASE + "new fact\n", encoding="utf-8"
    )
    (tmp_path / "scripts" / "size_debt_reasons.json").write_text(
        '{"a.py": "reason"}\n', encoding="utf-8"
    )
    import derive_gate as dg  # pyrefly: ignore[missing-import]

    orig_changed, orig_show = dg._changed_paths, dg._show
    try:
        dg._changed_paths = lambda root, base: {
            "docs/composition-packs.md",
            "scripts/size_debt_reasons.json",
        }
        dg._show = lambda root, base, path: COMP_BASE if path.endswith(".md") else "{}\n"
        assert dg.derived_path_problems(tmp_path, "base") == []
        dg._changed_paths = lambda root, base: {"docs/concepts.md"}
        dg._show = lambda root, base, path: "base concepts\n"
        (tmp_path / "docs" / "concepts.md").write_text("changed\n", encoding="utf-8")
        problems = dg.derived_path_problems(tmp_path, "base")
        assert problems and "docs/concepts.md" in problems[0]
    finally:
        dg._changed_paths, dg._show = orig_changed, orig_show


def test_land_train_disposition_and_union_resolver(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    rel = "scripts/size_debt_reasons.json"
    (root / "scripts").mkdir()
    base = json.dumps({"a.py": 1, "z.py": 1}, indent=2) + "\n"
    (root / rel).write_text(base, encoding="utf-8")

    def git(*args: str) -> str:
        done = proc.run(("git", *args), cwd=root, timeout=60)
        assert done.code == 0, (args, done.stderr)
        return str(done.stdout).strip()

    git("init", "-q")
    git("config", "user.email", "t@b.c")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-qm", "base")
    base_sha = git("rev-parse", "HEAD")
    git("checkout", "-q", "-b", "ours", base_sha)
    (root / rel).write_text(json.dumps({"a.py": 2, "z.py": 1}, indent=2) + "\n", encoding="utf-8")
    git("commit", "-qam", "ours")
    git("checkout", "-q", "-b", "theirs", base_sha)
    (root / rel).write_text(json.dumps({"a.py": 3, "z.py": 1}, indent=2) + "\n", encoding="utf-8")
    git("commit", "-qam", "theirs")
    git("checkout", "-q", "ours")
    ran = proc.run(("git", "merge", "--no-edit", "theirs"), cwd=root, timeout=60)
    assert ran.code != 0
    conflicted = git("diff", "--name-only", "--diff-filter=U").splitlines()
    assert conflicted == [rel]
    assert derived_conflict.conflict_disposition(root, rel)[0] == "mechanical"
    assert derived_conflict.resolve_wave_union(root, rel) == 1
    git("merge", "--abort")


def test_land_train_union_resolver_merges_text_conflict(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    rel = "docs/composition-packs.md"
    (root / "docs").mkdir()
    base = "Header.\n\nInstalled packs are alpha and beta; both are data-only.\n"
    (root / rel).write_text(base, encoding="utf-8")

    def git(*args: str) -> str:
        done = proc.run(("git", *args), cwd=root, timeout=60)
        assert done.code == 0, (args, done.stderr)
        return str(done.stdout).strip()

    git("init", "-q")
    git("config", "user.email", "t@b.c")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-qm", "base")
    base_sha = git("rev-parse", "HEAD")
    git("checkout", "-q", "-b", "ours", base_sha)
    (root / rel).write_text(
        base.replace("alpha and beta", "alpha, beta and gamma"), encoding="utf-8"
    )
    git("commit", "-qam", "ours")
    git("checkout", "-q", "-b", "theirs", base_sha)
    (root / rel).write_text(
        base.replace("both are data-only.", "both are data-only. No recipe."), encoding="utf-8"
    )
    git("commit", "-qam", "theirs")
    git("checkout", "-q", "ours")
    ran = proc.run(("git", "merge", "--no-edit", "theirs"), cwd=root, timeout=60)
    assert ran.code != 0
    assert derived_conflict.conflict_disposition(root, rel)[0] == "mechanical"
    assert derived_conflict.resolve_wave_union(root, rel) == 0
    text = (root / rel).read_text(encoding="utf-8")
    line = [one for one in text.splitlines() if "Installed packs are" in one]
    assert len(line) == 1
    assert "alpha, beta and gamma" in line[0] and "No recipe." in line[0]
