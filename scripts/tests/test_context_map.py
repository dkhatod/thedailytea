"""The path → context router: layer, CONTEXT.md, owner doc, tests/commands, inbound links.

The scout's tree had 248/385 docs with zero inbound links and `docs/adr/README.md` with zero
markdown links; the map is the engine for the deferred `make where PATH=…` (kept ≤ 2 KB per path)
and the link-graph stats are the scoreboard's evidence. Tests use a fixture tree with a
`CONTEXT.md`, a `governs:` block, declared data edges, a seam command and a doc trigger.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]
from scripts import context_map as cmap  # noqa: E402

HARNESS_TOML = """version = 2

[visibility]
path_roots = ["scripts/", ""]
scan_roots = ["scripts"]

[[visibility.data_edges]]
glob = "scripts/bar.py"
tests = ["scripts/tests/test_bar.py"]
why = "loaded by spec in the test; no import statement names it"

[seam_checks]
"backend/app/foo/" = ["uv run pytest backend/tests/test_foo.py -q"]

[doc_triggers]
[[doc_triggers.rule]]
paths = ["backend/app/foo/"]
tier = "gated"
note = "Foo contract. Review docs/guide.md."
"""

GUIDE = """---
governs: backend/app/foo/ scripts/bar.py
verified: 2026-12-16
---

# Guide

The one owner page. See [the other page](other.md#part) and [root](../AGENTS.md).
"""


def git(root: Path, *args: str) -> str:
    done = proc.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout.strip()


def write(root: Path, rel: str, text: str) -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def repo(tmp_path: Path, files: dict[str, str] | None = None) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    default: dict[str, str] = {
        "AGENTS.md": "---\ngoverns: Makefile\nverified: 2026-12-17\n---\n\n# Root\n",
        "docs/README.md": "# Task map\n\nRead [the guide](guide.md).\n",
        "docs/guide.md": GUIDE,
        "docs/other.md": "# Other\n\nLinks [the service](../backend/app/foo/service.py).\n",
        "docs/orphan.md": "# Orphan\n\nNothing links here.\n",
        "docs/concepts.md": "# Generated concepts\n",
        "docs/adr/README.md": "# ADRs\n\n- ADR 0001\n",
        "docs/adr/0001-x.md": "# ADR 0001\n",
        "backend/app/foo/CONTEXT.md": "# Foo\n\nContext for foo.\n",
        "backend/app/foo/service.py": "VALUE = 1\n",
        "scripts/bar.py": "VALUE = 1\n",
        "scripts/tests/test_bar.py": "def test_bar():\n    assert True\n",
        "harness/harness.toml": HARNESS_TOML,
    }
    if files:
        default.update(files)
    for rel, text in default.items():
        write(root, rel, text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "tree")
    return root


def test_layer_for_classifies_every_layer() -> None:
    assert cmap.layer_for("AGENTS.md") == "L0"
    assert cmap.layer_for("backend/AGENTS.md") == "L0"
    assert cmap.layer_for("docs/README.md") == "L1"
    assert cmap.layer_for("backend/app/foo/CONTEXT.md") == "L2"
    assert cmap.layer_for("docs/guide.md") == "L3"
    assert cmap.layer_for("docs/adr/0001-x.md") == "L4"
    assert cmap.layer_for("docs/concepts.md") == "L4"
    assert cmap.layer_for("evidence/facts.jsonl") == "L4"
    assert cmap.layer_for("STATE.md") == "L4"
    assert cmap.layer_for("scripts/bar.py") == "L5"
    assert cmap.layer_for("Makefile") == "L5"
    assert cmap.layer_for("harness/harness.toml") == "L5"
    assert cmap.layer_for("backend/app/foo/service.py") == "product-code"
    assert cmap.layer_for("docs/README.md") != cmap.layer_for("docs/orphan.md")


def test_describe_file_gives_layer_context_owner_tests_commands_and_inbound(tmp_path: Path) -> None:
    root = repo(tmp_path)
    record = cmap.describe(root, "backend/app/foo/service.py")
    assert record["kind"] == "file"
    assert record["layer"] == "product-code"
    assert record["role"]
    assert record["context_file"] == "backend/app/foo/CONTEXT.md"
    assert record["context_present"] is True
    assert record["governing_docs"] == [{"doc": "docs/guide.md", "verified": "2026-12-16"}]
    assert record["unmapped"] is False
    assert record["tests"] == []
    assert record["commands"] == ["uv run pytest backend/tests/test_foo.py -q"]
    assert record["triggers"] == [
        {
            "paths": ["backend/app/foo/"],
            "tier": "gated",
            "note": "Foo contract. Review docs/guide.md.",
        }
    ]
    assert record["inbound"] == ["docs/other.md"]
    assert record["inbound_count"] == 1


def test_describe_script_gets_its_declared_test(tmp_path: Path) -> None:
    root = repo(tmp_path)
    record = cmap.describe(root, "scripts/bar.py")
    assert record["layer"] == "L5"
    assert record["tests"] == ["scripts/tests/test_bar.py"]
    assert record["governing_docs"] == [{"doc": "docs/guide.md", "verified": "2026-12-16"}]
    assert record["commands"] == []


def test_unmapped_page_says_unmapped_and_context_absent(tmp_path: Path) -> None:
    root = repo(tmp_path)
    record = cmap.describe(root, "docs/orphan.md")
    assert record["layer"] == "L3"
    assert record["governing_docs"] == []
    assert record["unmapped"] is True
    assert record["context_file"] is None
    assert record["context_present"] is False
    text = cmap.format_record(record)
    assert "UNMAPPED" in text
    assert len(text.encode("utf-8")) <= 2048


def test_missing_path_is_refused_with_exit_two(tmp_path: Path, capsys: Any) -> None:
    """`make where REL=<absent>` refuses with exit 2 and names the absent path, never a `(file)`."""
    root = repo(tmp_path)
    assert cmap.main(["--root", str(root), "backend/app/nope.py"]) == 2
    captured = capsys.readouterr()
    assert "no such path: backend/app/nope.py" in captured.out
    assert "(file)" not in captured.out
    assert cmap.main(["--root", str(root), "backend/app/nope-dir"]) == 2


def test_output_over_the_cap_is_truncated_with_a_marker_and_the_cap_holds() -> None:
    """The 2 KB cap is a contract, not an aside: a large record loses its tail and says so.

    Mutating MAX_OUTPUT_BYTES breaks this fixture either way: raised past the record it stops
    truncating at all, lowered below the cap it leaves the 2 KB band the test pins.
    """
    long = "x" * 300
    record = {
        "path": "backend/app/foo/" + "nested/" * 40 + "thing.py",
        "kind": "file",
        "layer": "L5",
        "role": "executable spec",
        "context_file": None,
        "context_present": False,
        "governing_docs": [
            {"doc": f"docs/owner-{i}-{long}.md", "verified": "2026-12-16"} for i in range(4)
        ],
        "unmapped": False,
        "tests": [f"backend/tests/test_{long}_{i}.py" for i in range(4)],
        "commands": [f"uv run pytest backend/tests/test_{long}_{i}.py -q" for i in range(4)],
        "triggers": [],
        "inbound": [f"docs/page-{long}-{i}.md" for i in range(4)],
        "inbound_count": 4,
    }
    text = cmap.format_record(record)
    encoded = text.encode("utf-8")
    assert text.endswith("\n… truncated\n"), "an over-cap record must end in the truncation marker"
    assert len(encoded) <= 2048, "the human output stays within the 2 KB cap"
    assert len(encoded) >= 2020, "the cap is the 2 KB contract, not a smaller accidental slice"
    assert context_map_default_cap() == 2048


def context_map_default_cap() -> int:
    return cmap.MAX_OUTPUT_BYTES


def test_directory_query_aggregates(tmp_path: Path) -> None:
    root = repo(tmp_path)
    record = cmap.describe(root, "backend/app/foo")
    assert record["kind"] == "dir"
    assert record["context_file"] == "backend/app/foo/CONTEXT.md"
    assert record["context_present"] is True
    assert record["governing_docs"] == [{"doc": "docs/guide.md", "verified": "2026-12-16"}]
    assert record["commands"] == ["uv run pytest backend/tests/test_foo.py -q"]
    assert record["triggers"] and record["triggers"][0]["tier"] == "gated"
    assert record["unmapped"] is False
    text = cmap.format_record(record)
    assert "backend/app/foo/CONTEXT.md" in text
    assert len(text.encode("utf-8")) <= 2048


def test_directory_query_without_context_is_honest(tmp_path: Path) -> None:
    root = repo(tmp_path)
    record = cmap.describe(root, "scripts")
    assert record["kind"] == "dir"
    assert record["context_present"] is False
    assert "absent" in cmap.format_record(record).lower()


def test_index_has_link_graph_and_orphans(tmp_path: Path) -> None:
    root = repo(tmp_path)
    index = cmap.index(root)
    assert index["schema"] == 1
    for key in (
        "governing_docs",
        "owners",
        "context_files",
        "data_edges",
        "seam_checks",
        "doc_triggers",
        "link_graph",
    ):
        assert key in index
    graph = index["link_graph"]
    assert graph["adr_readme_links"] == 0
    assert graph["adr_orphans"] >= 1
    assert graph["orphan_docs"] >= 1
    assert "docs/orphan.md" in graph["orphans"]
    assert graph["orphan_bytes"] >= (root / "docs/orphan.md").stat().st_size
    assert graph["documents"] == len(cmap.tracked_docs(root))
    assert index["governing_docs"]["docs/guide.md"]["governs"] == [
        "backend/app/foo/",
        "scripts/bar.py",
    ]
    assert index["context_files"] == [
        {"path": "backend/app/foo/CONTEXT.md", "dir": "backend/app/foo"}
    ]


def test_adr_readme_link_removes_the_click_orphan(tmp_path: Path) -> None:
    root = repo(tmp_path)
    write(root, "docs/adr/README.md", "# ADRs\n\n- [ADR 0001](0001-x.md)\n")
    graph = cmap.index(root)["link_graph"]
    assert graph["adr_readme_links"] == 1
    assert graph["adr_orphans"] == 0
    assert "docs/adr/0001-x.md" not in graph["orphans"]


def test_inbound_links_resolve_anchor_and_parent_paths(tmp_path: Path) -> None:
    root = repo(tmp_path)
    assert cmap.describe(root, "docs/other.md")["inbound"] == ["docs/guide.md"]
    assert cmap.describe(root, "AGENTS.md")["inbound"] == ["docs/guide.md"]
    assert cmap.describe(root, "docs/guide.md")["inbound"] == ["docs/README.md"]


def test_verified_is_null_when_the_date_is_missing_or_invalid(tmp_path: Path) -> None:
    root = repo(
        tmp_path,
        {
            "docs/bad.md": "---\ngoverns: scripts/bar.py\nverified: someday\n---\n\n# Bad\n",
        },
    )
    record = cmap.describe(root, "scripts/bar.py")
    docs = {row["doc"]: row for row in record["governing_docs"]}
    assert docs["docs/bad.md"]["verified"] is None
    assert docs["docs/guide.md"]["verified"] == "2026-12-16"


def test_write_and_check_map_is_deterministic(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path)
    out = tmp_path / "context-map.json"
    assert cmap.main(["--root", str(root), "--write", "--out", str(out)]) == 0
    first = out.read_bytes()
    assert cmap.main(["--root", str(root), "--write", "--out", str(out)]) == 0
    assert out.read_bytes() == first
    assert cmap.main(["--root", str(root), "--check", "--out", str(out)]) == 0
    write(root, "docs/guide.md", GUIDE.replace("2026-12-16", "2026-12-18"))
    assert cmap.main(["--root", str(root), "--check", "--out", str(out)]) == 1
    assert "stale" in capsys.readouterr().out.lower()
    assert cmap.main(["--root", str(root), "--write", "--out", str(out)]) == 0
    assert cmap.main(["--root", str(root), "--check", "--out", str(out)]) == 0


MAKEFILE = ROOT / "Makefile"
MAP_CHECK = "scripts/context_map.py --check"


def _make_variable(name: str) -> str:
    text = MAKEFILE.read_text(encoding="utf-8")
    match = re.search(rf"^{re.escape(name)}\s*=(.*)$", text, re.MULTILINE)
    assert match, f"{name} is not a simple `NAME = value` assignment in the Makefile"
    return match.group(1).strip()


def _recipe(target: str) -> list[str]:
    """One target's tab-indented recipe lines in order, every `ifeq` arm in file order."""
    lines = MAKEFILE.read_text(encoding="utf-8").splitlines()
    assert f"{target}:" in lines, f"there is no `{target}:` line in the Makefile"
    body: list[str] = []
    for line in lines[lines.index(f"{target}:") + 1 :]:
        if line.startswith("\t"):
            body.append(line[1:])
        elif line.strip() and not line.startswith(("#", "ifeq", "else", "endif")):
            break
    assert body, f"`{target}` has no recipe lines"
    return body


def test_both_static_stages_carry_the_context_map_check() -> None:
    """The tracked map is a fact no gate read until 18 Dec: 25 of 35 `visibility.data_edges` rows
    were stale at 08386e4eb while `--check` exited 1 on the real tree and no Makefile arm,
    workflow or harness.toml trigger ran it (review worklog-census-decouple-1). A guard a lane can
    delete with nothing going red is a comment, so membership is asserted at the three sites a
    lane's gate reaches: verify-static's whole-tree arm, the shared `SCOPED_STATIC` chain (the
    python-changed arm of both stages) and verify-static-changed's 0-changed arm.
    """
    assert MAP_CHECK in _make_variable("MAP_CHECK"), (
        f"`MAP_CHECK` no longer runs `{MAP_CHECK}`: a stale evidence/context-map.json can land "
        "unnoticed again"
    )
    assert MAP_CHECK in _make_variable("SCOPED_STATIC"), (
        f"`SCOPED_STATIC` no longer runs `{MAP_CHECK}`: the python-changed arm of both "
        "verify-static and verify-static-changed stops checking the tracked map"
    )
    full = _recipe("verify-static")
    calls = [index for index, line in enumerate(full) if "$(MAP_CHECK)" in line]
    assert len(calls) == 1, (
        f"`verify-static` carries `$(MAP_CHECK)` on {len(calls)} recipe lines, not one (the "
        "whole-tree arm spells it; the scoped arm reaches it through SCOPED_STATIC):\n  "
        + "\n  ".join(full)
    )
    first_linter = next(index for index, line in enumerate(full) if "uv run ruff check ." in line)
    assert calls[0] < first_linter, (
        "the whole-tree arm of verify-static runs the context-map check after its linters: a stale "
        "map is a page fact a type check must not hide"
    )
    changed = _recipe("verify-static-changed")
    calls = [index for index, line in enumerate(changed) if "$(MAP_CHECK)" in line]
    assert len(calls) == 1, (
        f"the lane's gate (verify-static-changed) carries `$(MAP_CHECK)` on {len(calls)} recipe "
        "lines, not one (the 0-changed arm spells it; the python-changed arm reaches it through "
        "SCOPED_STATIC):\n  " + "\n  ".join(changed)
    )


def test_the_tracked_map_matches_this_tree(capsys: Any) -> None:
    """`evidence/context-map.json` is tracked, and until 18 Dec no gate compared it with the tree:
    it was stale on 25 of 35 `visibility.data_edges` rows at 08386e4eb (review
    worklog-census-decouple-1) while `--check` exited 1 and no Makefile arm, workflow or
    harness.toml trigger ran it. The fix for a stale map is the writer, never a hand edit:
    `uv run python scripts/context_map.py --write`. This assertion is the fact one layer below
    `MAP_CHECK` in verify-static / verify-static-changed: a stale map is red here too.
    """
    code = cmap.main(["--root", str(ROOT), "--check"])
    assert code == 0, (
        "evidence/context-map.json is stale for this tree - run "
        "`uv run python scripts/context_map.py --write`:\n" + capsys.readouterr().out
    )


def test_check_map_without_file_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = repo(tmp_path)
    assert cmap.main(["--root", str(root), "--check", "--out", str(tmp_path / "absent.json")]) == 2


def test_json_query_and_full_index(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path)
    assert cmap.main(["--root", str(root), "--json", "scripts/bar.py"]) == 0
    one = json.loads(capsys.readouterr().out)
    assert one["path"] == "scripts/bar.py"
    assert one["tests"] == ["scripts/tests/test_bar.py"]
    assert cmap.main(["--root", str(root), "--json"]) == 0
    full = json.loads(capsys.readouterr().out)
    assert full["link_graph"]["documents"] > 0


def test_human_query_prints_the_router_lines(tmp_path: Path, capsys: Any) -> None:
    root = repo(tmp_path)
    assert cmap.main(["--root", str(root), "scripts/bar.py"]) == 0
    out = capsys.readouterr().out
    assert "scripts/bar.py" in out
    assert "L5" in out
    assert "docs/guide.md" in out
    assert "scripts/tests/test_bar.py" in out


def test_non_git_tree_is_not_measured_exit_2(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    write(plain, "docs/guide.md", "# Guide\n")
    assert cmap.main(["--root", str(plain), "--json"]) == 2


def test_empty_git_tree_is_not_measured_exit_2(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "commit", "-q", "--allow-empty", "-m", "empty")
    assert cmap.main(["--root", str(root), "--json"]) == 2
