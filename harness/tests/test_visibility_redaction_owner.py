"""One owner for the redaction rule, and every call site applies that owner's function.

Red first, at `0ebf69c66`: the package held **two** identical `_redact_secrets` and two
`_scrub_paths` — `evidence_scrub.py:61` and `lake_ingest.py:84` — used by three call sites, so a
fix to one copy left the other still ingesting secrets. The two copies behaved identically, which
is why no behavioural test could have been red before the change: the falsifier is the **count**
and the **identity** below, and the third test pins the output to the literal it printed at the
base, so "one owner" cannot have been bought with a change to what a reader sees.

The three paths are the whole surface: `lake_ingest` normalizes a failure into a signature,
`lake_vitest_ingest` builds a vitest excerpt, and `pytest_plugin` captures one in-process. A token
in a fixture must leave all three redacted.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "harness" / "bin" / "tdt_test_visibility"
sys.path.insert(0, str(PACKAGE.parent))  # the package is not installed; `harness/bin` is its root
FUNCTIONS = ("_redact_secrets", "_scrub_paths")

JWT = "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxIn0" + "." + "c2lnbmF0dXJl"
# Both halves split so the fixture is not itself a token or a home path a scanner flags.
HOME = "/Users/" + "unitprobe" + "/secret/report.py"
SAMPLE = (
    "boom token=ghp_" + "Ab3dEf7Gh1Jk2 at " + HOME + ":42 "
    f"jwt {JWT} sk-" + "Ab3dEf7Gh1 Authorization: Bearer abcdef123456"
)
#: What `lake_ingest._scrub_sample(SAMPLE)` printed at `0ebf69c66`, before the single-owner change.
SCRUBBED = (
    "boom token=<redacted> at report.py:42 jwt <redacted> <redacted> "
    "Authorization: Bearer <redacted>"
)


def _defining_modules(name: str) -> list[str]:
    """Every module of the package that defines `name`, by AST.

    A string in a comment cannot satisfy this; only a definition can.
    """
    found = []
    for path in sorted(PACKAGE.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if any(isinstance(node, ast.FunctionDef) and node.name == name for node in ast.walk(tree)):
            found.append(path.name)
    return found


def test_the_redaction_rule_is_defined_once_in_the_package() -> None:
    for name in FUNCTIONS:
        assert _defining_modules(name) == ["evidence_scrub.py"], name


def test_every_call_site_applies_the_owner_s_function() -> None:
    """Three sites applying two objects was the defect; one object is the fix."""
    from tdt_test_visibility import (
        evidence_scrub,
        lake_ingest,
        lake_vitest_rows,
        pytest_plugin,
    )

    for module in (lake_ingest, lake_vitest_rows, pytest_plugin):
        for name in FUNCTIONS:
            assert getattr(module, name, None) is getattr(evidence_scrub, name), (
                module.__name__,
                name,
            )


def test_all_three_paths_redact_a_token_and_print_what_they_printed_at_the_base() -> None:
    from tdt_test_visibility import lake_ingest, lake_vitest_rows, pytest_plugin

    assert lake_ingest._scrub_sample(SAMPLE) == SCRUBBED
    assert pytest_plugin._scrub_excerpt_text(SAMPLE) == SCRUBBED
    assert lake_vitest_rows._vitest_excerpt(SAMPLE, "unit.py", 7) == "unit.py:7: " + SCRUBBED
