"""The four page tools the census declares: entry, owned modules, shape. Data only."""

from __future__ import annotations

from typing import TypedDict


#: The four page tools the brief names, and the .py modules each declares it owns. Data, one row per
#: tool; a declared-owned module enters the universe only if a leg finds it.
class PageTool(TypedDict):
    entry: str
    owns: list[str]
    shape: str


PAGE_TOOLS: dict[str, PageTool] = {
    "explain": {
        "entry": "scripts/explain.py",
        "owns": ["scripts/explain.py", "scripts/explain_brief.py"],
        "shape": "default brief, --map full, --from-log, --list; no --json",
    },
    "selftest": {
        "entry": "harness/core/selftest.py",
        "owns": ["harness/core/selftest.py", "harness/core/selftest_page.py"],
        "shape": "default brief, --full old page (--only, --manifest, --allow-dirty); no --json",
    },
    "tip-audit": {
        "entry": "scripts/tip_audit.py",
        "owns": [
            "scripts/tip_audit.py",
            "scripts/tip_inputs.py",
            "scripts/tip_stamps.py",
            "scripts/tip_stamps.json",
        ],
        "shape": "one line per wall · --require-tip · --record; wall page, certificates are a wall "
        "input",
    },
    "scorecard": {
        "entry": "harness/scorecard/__init__.py",
        "owns": [
            "harness/scorecard/__init__.py",
            "harness/scorecard/__main__.py",
            "harness/scorecard/facts.py",
            "harness/scorecard/capture.py",
            "harness/scorecard/worktree.py",
        ],
        "shape": "--json, --check, --md; reuses report_facts.py Cell/Row",
    },
}

#: Generated artifacts and mutable pages never count as a tool's consumers.
NON_CONSUMERS = frozenset(
    {
        "docs/projection-layer-design.md",
        "STATE.md",
        "scripts/tests/test_projection_census.py",
        "evidence/suite_green.json",
        "evidence/precheck_obligations.json",
        "evidence/corpus_quality.json",
    }
)


def is_consumer_record(path: str) -> bool:
    return path in NON_CONSUMERS or path.startswith(("evidence/projection/", "evidence/worklogs/"))
