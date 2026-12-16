"""The guard↔recipe join, **executed**: one real `make <target>`, one real row.

Before this file the wiring half of the kit was a **text regex on the Makefile**
(`test_kit_receipts.py` asserts `"$(KIT_GUARD)" in recipe`), and the row half set `MEMGUARD_KIT`
itself. Neither could fail when `make` stopped expanding `$@`, when the guard was reached through a
different shell, or when the recipe's payload became something the row does not describe: the two
halves were joined by a reader's belief. The nightly question — *did this verb leave a receipt?* —
was answered by the same reading that wrote the recipe.

So this runs the real Makefile in a throwaway checkout (real git repo on `lane/probe`, copied
`scripts/` and `harness/`, no `.venv`) with the guard's lake in `tmp_path`, and asserts the row that
arrives: `kit` is the target `make` ran, `lane` is the branch without its prefix, `exit` is the
child's. The interpreter is the one running the tests, exposed as both `python3` and `uv` on the
throwaway `PATH`: `uv run python …` in the recipe would otherwise sync a project (and create the
`.venv` this repo does not keep), and `uv run python …` is also what the guard's capacity helper
picks when a tree has no `.venv` — so the shim has to understand both spellings,
`uv run python` and `uv run --quiet python`.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402 - after REPO

SKIP = f"{shutil.which('make')} / {shutil.which('git')}"


def throwaway(tmp_path: Path) -> Path:
    """The real Makefile, scripts and harness in a fresh git repo on `lane/probe`."""
    root = tmp_path / "throwaway"
    root.mkdir()
    shutil.copy2(REPO / "Makefile", root / "Makefile")
    for name in ("scripts", "harness"):
        shutil.copytree(
            REPO / name, root / name, ignore=shutil.ignore_patterns("__pycache__", "tests")
        )
    bin_dir = root / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text(
        "#!/bin/sh\n# `uv run [--quiet] python <argv…>` is the spelling in the recipe and the\n"
        "# guard; the payload is <argv…> after the name.\n"
        "while [ $# -gt 0 ]; do\n"
        '  case "$1" in run|--quiet) shift;; python) shift; break;; *) break;; esac\n'
        "done\n"
        'exec "$PYTHON_BIN" "$@"\n',
        encoding="utf-8",
    )
    (bin_dir / "uv").chmod(0o755)
    (bin_dir / "python3").symlink_to(Path(sys.executable))
    git = ("git", "-c", "user.email=t@t", "-c", "user.name=t")
    for argv in (
        ("init", "-q"),
        ("checkout", "-q", "-b", "lane/probe"),
        ("add", "-A"),
        ("commit", "-qm", "throwaway"),
    ):
        done = proc.run((*git, *argv), cwd=root, timeout=120)
        assert done.code == 0, (argv, done.code, done.stderr[-400:])
    return root


@pytest.mark.skipif(not shutil.which("make") or not shutil.which("git"), reason=SKIP)
def test_one_guarded_target_writes_one_row_naming_what_make_ran(tmp_path: Path) -> None:
    """`make lanes ARGS=--help` → `kit:"lanes"`, `lane:"probe"`, `exit:0`, in the temp lake.

    A forged label is what this cannot buy: `MEMGUARD_KIT` is set *by the recipe* from `$@`, so
    the row names the target make expanded. A recipe that stopped passing it, a renamed target, or
    a guard reached outside the recipe all break this assertion — the three failures a text regex
    on the Makefile reads as green.
    """
    root = throwaway(tmp_path)
    rows = tmp_path / "receipts.jsonl"
    env = {
        "PATH": f"{root / 'bin'}:/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHON_BIN": sys.executable,
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
    }
    ran = proc.run(("make", "lanes", "ARGS=--help"), cwd=root, env=env, timeout=120)
    assert ran.code == 0, (ran.code, ran.stderr[-800:])

    written = [line for line in rows.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(written) == 1, written
    row = json.loads(written[0])
    assert (row["kit"], row["lane"], row["branch"], row["exit"]) == (
        "lanes",
        "probe",
        "lane/probe",
        0,
    ), row
    assert "scripts/lanes.py" in row["cmd"], row["cmd"]
    # `capacity:"inert"` means the queue never engaged, which the row still reports for a run whose
    # command happened to pass. The guard reaches the helper through `uv run --quiet python`, so a
    # shim that only understood `uv run python` leaves this green with the queue switched off.
    assert row["capacity"] != "inert", row


@pytest.mark.skipif(not shutil.which("make"), reason=SKIP)
def test_no_make_target_is_recorded_under_a_name_it_did_not_run(tmp_path: Path) -> None:
    """The same run twice in one tree is two rows, each naming its own target: no shared name.

    `MEMGUARD_KIT=$@` is the whole trick, so the cheap way to get a second row must not be a second
    spelling of the first. Two different targets, two rows, the kit field following `$@`.
    """
    root = throwaway(tmp_path)
    rows = tmp_path / "receipts.jsonl"
    env = {
        "PATH": f"{root / 'bin'}:/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHON_BIN": sys.executable,
        "MEMGUARD_QUIET": "1",
        "MEMGUARD_RECEIPT": str(tmp_path / "receipt.txt"),
        "MEMGUARD_RECEIPTS": str(rows),
    }
    for target in ("log-lint", "lanes"):
        ran = proc.run(("make", target, "ARGS=--help"), cwd=root, env=env, timeout=120)
        assert ran.code == 0, (target, ran.code, ran.stderr[-800:])
    made = [json.loads(line) for line in rows.read_text(encoding="utf-8").splitlines() if line]
    assert [row["kit"] for row in made] == ["log-lint", "lanes"], made
    assert {row["lane"] for row in made} == {"probe"}, made


def test_the_scoreboard_reads_every_guarded_verb_from_the_makefile() -> None:
    """The guarded set is parsed, so a multi-line recipe must not hide a verb behind its first line.

    Measured: `lane-start` was invisible to the parser because its guard is the *second* recipe
    line, and a `make lanes` row for it would have printed `not corroborated` for a verb that has a
    receipt. All ten are asserted by name because an eleventh is a decision, not a parse.

    The gate is `verify-fast`, and it is a decision taken on a measurement: the gate left three
    run dirs in the lake and no receipt row, so a census over `receipts.jsonl` read the gate as
    "nothing ran". Its guard sits *inside* the `--stage "suite=…"` argument, which is why this
    parser (tab lines, `$(KIT_GUARD)` in the text) has to see it at all.
    """
    sys.path.insert(0, str(REPO / "scripts"))
    import lanes_claims

    assert lanes_claims.guarded_verbs() == {
        "quick",
        "selftest",
        "lanes",
        "lane-start",
        "law-check",
        "log-lint",
        "harness-docs",
        "parameter-proofs",
        "search-selftest",
        "verify-fast",
    }


def test_a_column_zero_comment_does_not_end_a_recipe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A `#` line between recipe lines is a comment, not the end of the target it explains.

    Latent at the subject (no recipe in today's Makefile has one), and the failure it would cause is
    the silent one this parser exists to stop: a genuinely guarded verb read as unguarded, so the
    scoreboard waits forever for a receipt that arrives. A variable line still ends the recipe.
    """
    sys.path.insert(0, str(REPO / "scripts"))
    import lanes_claims

    (tmp_path / "Makefile").write_text(
        "probe:\n\t@true\n# a note at column zero\n\t@$(KIT_GUARD) true\n"
        "other = 1\nnot_probed:\n\t@true\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(lanes_claims.ledger, "ROOT", tmp_path)

    assert lanes_claims.guarded_verbs() == frozenset({"probe"})
