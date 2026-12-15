"""The ratchet on a primitive: one raw runner per site, and only fewer of them.

ADR 0189 measured the cost of a primitive with no owner: on 13 Dec, `scripts/` carried 63 raw
`subprocess.run` calls in 25 files, each with its own opinion about timeouts, environment and exit
codes. Stage 1 put the primitive in one file (`harness/core/proc.py`) and repointed the files no
other lane held tonight; this test keeps the next three-lane night from refilling the hole.

The allowlist is the remaining debt, one entry per file with the reason it is not repointed yet.
Two numbers pin it -- the files and the sites -- so a lane cannot add a call *and* an allowlist
entry: it has to delete one first. Growing either number is the review question, asked as a red
test rather than as a paragraph in a report.

Counting is by syntax, not by text: a docstring that mentions `subprocess.run` is prose, and a
future `subprocess.run` reached through a different spelling (`from subprocess import run`) is a
fresh opinion this gate cannot see -- said here rather than implied.
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"

#: Why an entry is still here, one reason per file, each true of every site in that file.
_LANE = "another lane owns this file tonight (the brief excludes it); repoint after it lands"
_PLAIN = "a plain call proc.run already covers; outside the five files stage 1 repointed"
_STREAM = "streams the child with check=True and no capture; proc.run captures and never raises"
_TEST = "test plumbing: it launches this repo's own CLI or git for a fixture, not a product run"
_CHECKED = (
    "a product run under `check=True`: one site raises on a failed `sips`, the other catches "
    "`CalledProcessError`; repointing swaps an exception contract for a sentinel"
)
_TREE = "kills a process *tree*, not a child: a session and killpg, a contract proc.run refuses"

#: path -> (sites today, why it is not repointed). Both numbers may only go down.
GRANDFATHERED: dict[str, tuple[int, str]] = {
    "scripts/check_sizes.py": (3, _LANE),
    "scripts/static_delta.py": (3, _LANE),
    "scripts/setup.py": (3, _STREAM),
    "scripts/edition_reel/reel.py": (4, _STREAM),
    "scripts/edition_reel/grab_watching.py": (1, _PLAIN),
    "scripts/edition_reel/loop.py": (1, _PLAIN),
    "scripts/edition_reel/verdict_draft.py": (1, _PLAIN),
    "scripts/edition_reel/tests/test_page_shots.py": (2, _TREE),
    "scripts/morning_review/build.py": (2, _CHECKED),
    "scripts/nightly_export.py": (2, _PLAIN),
    "scripts/page_png.py": (2, _PLAIN),
    "scripts/run_drills.py": (2, _PLAIN),
    "scripts/seam_impact.py": (1, _PLAIN),
    "scripts/showcase_png.py": (1, _PLAIN),
    "scripts/tests/test_check_sizes.py": (1, _TEST),
    "scripts/tests/test_page_pictures.py": (1, _TEST),
    "scripts/tests/test_reel_warm.py": (1, _TEST),
    "scripts/tests/test_sabotage.py": (1, _TEST),
}


def raw_runners(path: Path) -> int:
    """How many `subprocess.run(...)` calls this file makes; a docstring is not a call."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "subprocess"
    )


def counted() -> dict[str, int]:
    """The sites this tree actually has, per file, relative to the repository root."""
    found: dict[str, int] = {}
    for path in sorted(SCRIPTS.rglob("*.py")):
        sites = raw_runners(path)
        if sites:
            found[path.relative_to(REPO).as_posix()] = sites
    return found


def test_no_file_under_scripts_gained_a_raw_runner() -> None:
    found = counted()
    added = sorted(set(found) - set(GRANDFATHERED))
    grown = {
        path: (GRANDFATHERED[path][0], sites)
        for path, sites in found.items()
        if path in GRANDFATHERED and sites > GRANDFATHERED[path][0]
    }
    assert not added and not grown, (
        f"a raw `subprocess.run` under scripts/ (added: {added}, grown: {grown}). "
        "Use harness.core.proc.run -- argv, cwd, env, timeout, input, text -- and take the "
        "sentinel it documents: a child's code passes through, our own timeout comes back as "
        "proc.TIMEOUT."
    )


def test_the_allowlist_may_only_shrink() -> None:
    """A lane may not answer the gate above by adding an entry: the sizes are pinned here."""
    found = counted()
    gone = sorted(set(GRANDFATHERED) - set(found))
    # `gone` was computed and only interpolated into a message, so a row for a deleted file rotted
    # in silence: ten modules went and the register still listed them (2026-12-15). The register is
    # only a pin if it must match the tree, so the stale direction is asserted, not described.
    assert not gone, (
        f"{gone} no longer runs a raw child: delete the row, and lower the two numbers below"
    )
    assert len(GRANDFATHERED) == 18, (
        f"the allowlist holds {len(GRANDFATHERED)} files and may only shrink; {gone} no longer "
        "runs a raw child, so delete its entry and lower this number"
    )
    sites = sum(sites for sites, _why in GRANDFATHERED.values())
    assert sites == 32, (
        f"the allowlist holds {sites} sites and may only shrink; {gone} may be the reason, so "
        "delete its entries and lower this number"
    )
