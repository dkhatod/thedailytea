"""The train absorbs the generated docs: a conflict on each resolves, a non-derived doc stops.

Synthetic repo: every path `rederive_docs.PATHS` owns (`docs/adr/README.md`, `docs/concepts.md`,
`docs/projection-layer-design.md`, `scripts/concepts.json`, `scripts/view.py`) conflicts when two
lanes edit it, resolves
with `--ours` and the re-derive seam rewrites it; a conflict on a hand-written doc
(`docs/decisions.md`) still stops the train naming the lane and the file. One real integration
runs the train with the real `scripts/rederive.py` and the real writers (the docs writers plus
`scripts/size_pins.py` on a conflict over `scripts/tests/test_check_sizes_write_tree.py`) in a
temp worktree of this repo, then proves the train's tree passes `test_projection_census`,
`concepts.py --check`, `adr_index.py --check`, `size_pins.py --check` and the real
`test_check_sizes_write_tree.py`.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import uuid
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import rederive_docs  # noqa: E402  # pyrefly: ignore[missing-import]
import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

TRUNK = lt.TRUNK
DOCS = {
    "docs/adr/README.md": "# ADR index\n\n<!-- BEGIN GENERATED -->\nfloor\n<!-- END -->\n",
    "docs/concepts.md": "# Concepts\n\nfloor ledger\n",
    "scripts/concepts.json": "{}\n",
    "docs/projection-layer-design.md": "# P4 — the projection layer\n\nfloor doc\n",
    "scripts/view.py": 'VIEWS = (View(\n    name="census",\n    full_budget_bytes=19861,\n))\n',
    "docs/decisions.md": "# Decisions\n\nfloor decisions\n",
}


def _census_budget(text: str) -> str:
    match = re.search(r'name="census",.*?full_budget_bytes=(\d+)', text, re.S)
    assert match is not None, "view.py lost its census full_budget_bytes row"
    return match.group(1)


def _with_census_budget(text: str, value: int) -> str:
    new = re.sub(
        r'(name="census",.*?full_budget_bytes=)\d+',
        lambda m: f"{m.group(1)}{value}",
        text,
        count=1,
        flags=re.S,
    )
    assert new != text, "the census budget row did not move"
    return new


def _with_universe(text: str, count: int) -> str:
    new = re.sub(
        r"\*\*The universe today: \d+ modules\*\*",
        f"**The universe today: {count} modules**",
        text,
        count=1,
    )
    assert new != text, "the universe-today line did not move"
    return new


class DocRecorder(lt.Recorder):
    """The fixture seams with a rederive that writes the conflicted generated doc."""

    def __init__(self, rel: str) -> None:
        super().__init__()
        self.rel = rel

    def rederive(self, tree: Path) -> int:
        self.rederive_calls += 1
        path = tree / self.rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"derived by re-derive: {self.rel}\n", encoding="utf-8")
        return 0


def _doc_repo(tmp_path: Path) -> Path:
    """The synthetic floor with every generated doc plus a hand-written one."""
    root = lt._repo(tmp_path)
    for rel, text in DOCS.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    lt._git(root, "add", "-A")
    lt._git(root, "commit", "-qm", "floor docs")
    lt._git(root, "push", "-q", "origin", f"{TRUNK}:refs/heads/{TRUNK}")
    return root


@pytest.mark.parametrize("rel", sorted(rederive_docs.PATHS))
def test_a_conflict_on_each_generated_doc_resolves_and_rederives(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    root = _doc_repo(tmp_path)
    lt._lane(root, "lane/a", {rel: f"lane a {rel}\n"})
    lt._lane(root, "lane/b", {rel: f"lane b {rel}\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = DocRecorder(rel)
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 0
    tree = rec.tree
    assert tree is not None
    assert (tree / rel).read_text(encoding="utf-8") == f"derived by re-derive: {rel}\n"
    assert rec.rederive_calls == 2, "once after the conflict resolution and once at the tip"
    out = capsys.readouterr().out.lower()
    assert "derived" in out
    assert lt._remote(root) == lt._git(tree, "rev-parse", "HEAD").strip()


@pytest.mark.parametrize("rel", sorted(rederive_docs.PATHS))
def test_each_generated_doc_is_in_the_trains_derived_set(rel: str) -> None:
    assert rel in land_train.DERIVED
    assert rel not in land_train.TRAIN_OWNED


def test_a_conflict_on_a_non_derived_doc_still_stops_naming_lane_and_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _doc_repo(tmp_path)
    floor = lt._floor(root)
    sha_a = lt._lane(root, "lane/a", {"docs/decisions.md": "lane a decisions\n"})
    sha_b = lt._lane(root, "lane/b", {"docs/decisions.md": "lane b decisions\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/b")
    rec = lt.Recorder()
    assert lt._train(root, ["lane/a", "lane/b"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "lane/b" in out and "docs/decisions.md" in out
    assert "NOT derived" in out or "non-derived" in out
    assert rec.suite_calls == 0
    assert lt._remote(root) == floor, "nothing is pushed on a stop"
    assert rec.tree is None
    paths = [
        line.split(" ", 1)[1]
        for line in lt._git(root, "worktree", "list", "--porcelain").splitlines()
        if line.startswith("worktree ")
    ]
    train = next((Path(p) for p in paths if p != str(root)), None)
    assert train is not None
    assert lt._try_git(train, "merge-base", "--is-ancestor", sha_a, "HEAD") == 0
    assert lt._try_git(train, "merge-base", "--is-ancestor", sha_b, "HEAD") == 1
    assert "CONFLICT" not in (train / "docs/decisions.md").read_text(encoding="utf-8")


def _branch(tree: Path, floor: str, name: str, files: dict[str, str]) -> str:
    lt._git(tree, "checkout", "-q", "-b", name, floor)
    for rel, text in files.items():
        path = tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    lt._git(tree, "add", "-A")
    lt._git(tree, "commit", "-qm", name)
    sha = lt._git(tree, "rev-parse", "HEAD").strip()
    lt._git(tree, "checkout", "-q", "--detach", floor)
    return sha


def _branch_with_pin(
    tree: Path, floor: str, name: str, files: dict[str, str], probe_rel: str
) -> str:
    """`_branch` plus a new >= 50 file and a real `size_pins --write` re-pin (budget conflict)."""
    lt._git(tree, "checkout", "-q", "-b", name, floor)
    for rel, text in files.items():
        path = tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    probe = tree / probe_rel
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text("".join(f"V{index} = {index}\n" for index in range(60)), encoding="utf-8")
    ran = proc.run([sys.executable, "scripts/size_pins.py", "--write"], cwd=tree, timeout=120)
    assert ran.code == 0, f"{ran.stdout}{ran.stderr}"
    lt._git(tree, "add", "-A")
    lt._git(tree, "commit", "-qm", f"{name}: {len(files) + 1} file(s)")
    sha = lt._git(tree, "rev-parse", "HEAD").strip()
    lt._git(tree, "checkout", "-q", "--detach", floor)
    return sha


def _review(tree: Path, lane: str, sha: str) -> None:
    directory = tree / lt.REVIEWS
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{lane.split('/')[-1]}.json").write_text(
        json.dumps(
            {
                "lane": lane,
                "sha": sha,
                "verdict": "trustworthy",
                "blockers": [],
                "followups": [],
                "could_not_check": [],
            }
        ),
        encoding="utf-8",
    )


def test_the_real_train_resolves_the_three_docs_and_the_train_tree_passes_the_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two lanes conflict on all four generated paths; real rederive rewrites them; checks green."""
    # A machine-wide `rerere.enabled = true` locks `MERGE_RR.lock` across linked worktrees here.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "rerere.enabled")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "false")
    suffix = uuid.uuid4().hex[:8]
    lane_a, lane_b, lane_c = (
        f"lane/ltdd-a-{suffix}",
        f"lane/ltdd-b-{suffix}",
        f"lane/ltdd-c-{suffix}",
    )
    probe_a = f"backend/tests/zz_budget_probe_a-{suffix}.py"
    probe_b = f"backend/tests/zz_budget_probe_b-{suffix}.py"
    tree = tmp_path / f"ltdd-{suffix}"
    origin = tmp_path / f"ltdd-origin-{suffix}.git"
    train: Path | None = None
    lt._git(tmp_path, "init", "--bare", "-q", str(origin))
    lt._git(REPO, "worktree", "add", "--detach", str(tree), "HEAD")
    try:
        floor = lt._git(tree, "rev-parse", "HEAD").strip()
        lt._git(tree, "push", "-q", str(origin), f"{floor}:refs/heads/{TRUNK}")
        doc = "docs/projection-layer-design.md"
        concepts = "docs/concepts.md"
        readme = "docs/adr/README.md"
        view = "scripts/view.py"
        base_doc = (tree / doc).read_text(encoding="utf-8")
        base_concepts = (tree / concepts).read_text(encoding="utf-8")
        base_readme = (tree / readme).read_text(encoding="utf-8")
        base_view = (tree / view).read_text(encoding="utf-8")
        base_budget = _census_budget(base_view)
        config_explain = (tree / "scripts/config_explain.py").read_text(encoding="utf-8")
        sha_a = _branch_with_pin(
            tree,
            floor,
            lane_a,
            {
                "scripts/config_explain.py": config_explain + "\n",
                doc: _with_universe(base_doc, 95),
                concepts: base_concepts.replace("# Concepts\n", "# Concepts A\n"),
                readme: base_readme.replace(
                    "### Everything else (", "### Everything else (9998 probe,"
                ),
                view: _with_census_budget(base_view, 19999),
                "docs/adr/9998-probe-alpha.md": (
                    "# ADR-9998 — probe alpha\n\n**Status:** proposed.\n\nBody prose only.\n"
                ),
            },
            probe_a,
        )
        sha_b = _branch_with_pin(
            tree,
            floor,
            lane_b,
            {
                doc: _with_universe(base_doc, 94),
                concepts: base_concepts.replace("# Concepts\n", "# Concepts B\n"),
                readme: base_readme.replace(
                    "### Everything else (", "### Everything else (9997 probe,"
                ),
                view: _with_census_budget(base_view, 19998),
                "docs/adr/9999-probe-beta.md": (
                    "# ADR-9999 — probe beta\n\n**Status:** proposed.\n\nBody prose only.\n"
                ),
            },
            probe_b,
        )
        facts = (tree / "scripts/facts.py").read_text(encoding="utf-8")
        sha_c = _branch(tree, floor, lane_c, {"scripts/facts.py": facts + "\n"})
        _review(tree, lane_a, sha_a)
        _review(tree, lane_b, sha_b)
        _review(tree, lane_c, sha_c)
        rec = lt.Recorder()
        cmds = land_train.Commands(
            rederive=land_train.default_rederive,
            suite=rec.suite,
            per_branch=rec.per_branch_cmd,
            floor_check=rec.floor_check,
            tip_audit=rec.tip_audit,
            own_tests=rec.own_tests,
        )
        code = land_train.run(
            tree,
            [lane_a, lane_b, lane_c],
            base=floor,
            remote=str(origin),
            commands=cmds,
            worktree_parent=tmp_path,
        )
        out = capsys.readouterr().out
        assert code == 0, f"train stopped: {out[-600:]}"
        train = rec.tree
        assert train is not None
        assert "resolving mechanically" in out
        assert "STOP" not in out
        final_doc = (train / doc).read_text(encoding="utf-8")
        assert "| `scripts/config_explain.py` | 217 |" in final_doc, (
            "re-quoted from the moved census"
        )
        assert _census_budget((train / view).read_text(encoding="utf-8")) == base_budget
        assert "# Concepts\n" in (train / concepts).read_text(encoding="utf-8")
        final_readme = (train / readme).read_text(encoding="utf-8")
        assert "probe alpha" in final_readme and "probe beta" in final_readme
        assert (train / probe_a).is_file() and (train / probe_b).is_file()
        for argv, tail in (
            (
                [sys.executable, "-m", "pytest", "scripts/tests/test_projection_census.py", "-q"],
                400,
            ),
            ([sys.executable, "scripts/concepts.py", "--check"], 200),
            ([sys.executable, "scripts/adr_index.py", "--check"], 200),
            ([sys.executable, "scripts/context_map.py", "--check"], 200),
            ([sys.executable, "scripts/size_pins.py", "--check"], 200),
            (
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "scripts/tests/test_check_sizes_write_tree.py",
                    "-q",
                ],
                400,
            ),
        ):
            ran = proc.run(argv, cwd=train, timeout=300)
            assert ran.code == 0, f"{' '.join(argv[1:])}: {ran.stdout[-tail:]}{ran.stderr[-2500:]}"
    finally:
        for name in (lane_a, lane_b, lane_c):
            proc.run(("git", "branch", "-D", name), cwd=REPO)
        for path in (train, tree):
            if path is not None:
                proc.run(("git", "worktree", "remove", "--force", str(path)), cwd=REPO)


def test_census_consumer_counts_never_count_mutable_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """STATE.md is the train's mutable page; a page-tool word in it never moves a count."""
    repo = tmp_path / "state-census"
    repo.mkdir()
    lt._git(repo, "init", "-q")
    (repo / "docs").mkdir()
    (repo / "docs" / "guide.md").write_text("make tip-audit\n", encoding="utf-8")
    (repo / "STATE.md").write_text("# Lane state\n\nmake tip-audit\n", encoding="utf-8")
    lt._git(repo, "add", "STATE.md", "docs/guide.md")
    lt._git(repo, "commit", "-q", "-m", "fixture")
    # scripts/ on sys.path shadows the evidence/ namespace package with scripts/evidence.py,
    # so load census.py the way its writer runs: repo root only, no scripts/.
    evidence_before = {k for k in sys.modules if k == "evidence" or k.startswith("evidence.")}
    shadowed = [p for p in sys.path if Path(p).resolve() != SCRIPTS]
    old_path, sys.path = sys.path[:], shadowed
    old_modules = {
        k: sys.modules.pop(k)
        for k in list(sys.modules)
        if k == "evidence" or k.startswith("evidence.")
    }
    try:
        spec = importlib.util.spec_from_file_location(
            "census_state_guard", REPO / "evidence" / "projection" / "census.py"
        )
        assert spec and spec.loader, "evidence/projection/census.py did not load"
        census = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = census
        spec.loader.exec_module(census)
    finally:
        sys.path = old_path
        sys.modules.pop("census_state_guard", None)
        # The load created `evidence`, `evidence.projection`, … namespace entries while scripts/
        # was off sys.path. Restoring only the keys that existed before left those behind, and a
        # later bare `import evidence` found the namespace package instead of scripts/evidence.py
        # (PR #129: two land-suite reds printed NOT MEASURED). Remove what the load added, then
        # put back what was there.
        for name in [k for k in sys.modules if k == "evidence" or k.startswith("evidence.")]:
            sys.modules.pop(name, None)
        sys.modules.update(old_modules)
    assert {
        k for k in sys.modules if k == "evidence" or k.startswith("evidence.")
    } == evidence_before, (
        "loading census.py leaked its `evidence` namespace modules into sys.modules; a later "
        "bare `import evidence` resolves to them and `make lanes` prints NOT MEASURED"
    )
    monkeypatch.setattr(census, "ROOT", repo)
    assert census.consumers("tip-audit")["total"] == 1
    assert census.consumers("tip-audit")["docs"] == 1
    (repo / "STATE.md").write_text(
        "# Lane state\n\nmake tip-audit explain scorecard\n", encoding="utf-8"
    )
    lt._git(repo, "commit", "-qam", "state names every page tool")
    assert census.consumers("explain")["total"] == 0
    assert census.consumers("tip-audit")["total"] == 1
    (repo / "docs" / "control.md").write_text("make tip-audit\n", encoding="utf-8")
    lt._git(repo, "add", "docs/control.md")
    assert census.consumers("tip-audit")["total"] == 2
