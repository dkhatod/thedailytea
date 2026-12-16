#!/usr/bin/env python3
"""Re-derive the P4 page census from the tree: page tools, page-orphans, consumers, IR reads.

Operational rule used here (the brief's 21 was measured at an earlier sha; re-run this to check):

  A *page module* is a non-test module under `scripts/` or `harness/` (excluding the visibility
  library's own formatters, `harness/bin/tdt_test_visibility/`) that defines a page renderer:
  a top-level function named `render`, `render_*` or `page`, or a class method `render_md` /
  `render_html`. `targets` are the Makefile recipes that name the module directly, or that name a
  module which imports it (the page halves split out at the 700-line budget).

  The *four page tools* are declared data (`PAGE_TOOLS`): the four the brief names, with the page
  modules each owns. Every other page module is a *page-orphan*, and each carries a hand
  adjudication (`ORPHANS`) into `view` / `one-off` / `different` with its reason, so the split is
  auditable data, not an implication of the script.

Run: `uv run python evidence/projection/census.py` (writes evidence/projection/census.json).
"""

from __future__ import annotations

import ast
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after ROOT

#: The four page tools the brief names, and the page modules each owns. Data, one row per tool.
PAGE_TOOLS: dict[str, dict[str, object]] = {
    "explain": {
        "entry": "scripts/explain.py",
        "owns": [
            "scripts/explain.py",
            "scripts/explain_brief.py",
        ],
        "shape": "default brief (<400 B), --map full, --from-log, --list; no --json yet",
    },
    "selftest": {
        "entry": "harness/core/selftest.py",
        "owns": ["harness/core/selftest.py", "harness/core/selftest_page.py"],
        "shape": "default brief, --full old page (--only, --manifest, --allow-dirty); no --json",
    },
    "tip-audit": {
        "entry": "scripts/tip_audit.py",
        "owns": ["scripts/tip_audit.py", "scripts/tip_inputs.py", "scripts/tip_stamps.py"],
        "shape": "one line per wall · --require-tip · --record; wall page, "
        "certificates are a wall input",
    },
    "scorecard": {
        "entry": "harness/scorecard/__init__.py",
        "owns": [
            "harness/scorecard/__init__.py",
            "harness/scorecard/facts.py",
            "harness/scorecard/capture.py",
            "harness/scorecard/worktree.py",
        ],
        "shape": "--json, --check, --md; reuses scripts/report_facts.py Cell/Row vocabulary",
    },
}

#: Stored IR each page reads: name -> regex over module text.
IR: dict[str, str] = {
    "reds": r"reds\.jsonl",
    "reviews": r"reviews\.jsonl",
    "receipts": r"receipts|run_root",
    "tip_stamps": r"tip_stamps|tip_stamps\.json",
    "taxonomy": r"test-taxonomy-queue|taxonomy",
    "facts": r"facts\.jsonl",
    "claims": r"claims\.jsonl",
    "knob_proofs": r"knob_proofs\.toml",
    "registry": r"selftest\.toml",
}

#: Page-printing modules the name rule cannot see: they render through their own vocabulary
#: (`report_lines`, `evaluate`, `block`, `write_page`, `cmd_list`) instead of a function named
#: `render` -- which is itself the finding (there is no one name for "render a page"), so they are
#: declared here and counted with the rule's output instead of being dropped silently.
RULE_BLIND_SPOT: dict[str, str] = {
    "scripts/reds.py": "prints the reds page from evidence/reds.jsonl via evaluate helpers",
    "scripts/reviews.py": "prints the reviews page from evidence/reviews.jsonl through check/due",
    "harness/bin/claims.py": "prints the claims page through cmd_list/cmd_expired",
    "scripts/lanes.py": "prints the claim ledger through main",
    "scripts/reachable.py": "prints the reachability table through report_lines",
    "scripts/ops.py": "writes the morning page through write_page (page module ops_page)",
    "scripts/toolbelt_card.py": "prints the card through block/line over explain PROVENANCE",
}

#: Hand adjudication of every orphan: class + reason. view = a projection of stored IR a named read
#: verb could serve; one-off = renders one instrument's own computed rows (not a stored-IR
#: projection); different = not a terminal page/projection at all.
ORPHANS: dict[str, tuple[str, str]] = {
    "scripts/adoption.py": ("view", "receipts lake -> per-session adoption rate"),
    "scripts/concepts.py": ("view", "concept ledger -> one row per concept"),
    "scripts/denominator.py": ("view", "instrument registry -> rate/population census"),
    "scripts/knob_proofs.py": ("view", "knob_proofs.toml + selftest.toml -> per-number proof"),
    "scripts/life.py": ("view", "claims + receipts + git log -> lifecycle numbers"),
    "scripts/measure.py": ("view", "measure index -> which command prints a number for a noun"),
    "scripts/owns.py": ("view", "ownership index -> which module owns a word"),
    "scripts/upkeep.py": ("view", "git log + import graph + lake -> maintainability ranking"),
    "scripts/verdict_answer.py": ("view", "verdict rows -> the verdict page (split page module)"),
    "scripts/report.py": (
        "view",
        "seven facts from artefacts -> the report page; page vocabulary owner",
    ),
    "scripts/explain.py": ("view", "target/gate catalogue; page tool"),
    "scripts/explain_brief.py": ("view", "catalogue brief; page tool module"),
    "scripts/facts.py": ("view", "evidence/facts.jsonl -> one row per fact"),
    "scripts/test_health.py": ("view", "taxonomy queue + goldens -> test health"),
    "scripts/test_taxonomy_report.py": ("view", "taxonomy queue -> the deletion-queue page"),
    "scripts/trial_report.py": ("view", "receipts lake -> per-session trial rows"),
    "harness/core/capacity_report.py": ("view", "receipts lake -> per-command-class p50/p95"),
    "harness/session/report.py": ("view", "session lake -> aggregate"),
    "scripts/check_examples.py": (
        "one-off",
        "gate: documented commands run once; failure rows only",
    ),
    "scripts/cost.py": ("one-off", "prices one pytest command from the lake; a query"),
    "scripts/mem_profile.py": ("one-off", "prices one selection's memory; a query"),
    "scripts/ops_page.py": ("one-off", "the five sections of one `make ops` run"),
    "scripts/quick_page.py": ("one-off", "one row per stage of one `make quick` run"),
    "scripts/static_delta_page.py": ("one-off", "one static-delta run's per-check rows"),
    "scripts/value_report.py": ("one-off", "test-value rows -> the page a reader acts on"),
    "scripts/verify_commit.py": ("one-off", "one line per proof for one commit"),
    "harness/scenarios/run.py": ("one-off", "the scenarios wall's own table of case results"),
    "scripts/reds.py": (
        "view",
        "evidence/reds.jsonl -> the failures page (missed by the name rule)",
    ),
    "scripts/reviews.py": (
        "view",
        "evidence/reviews.jsonl -> the reviews page (missed by the name rule)",
    ),
    "harness/bin/claims.py": (
        "view",
        "claims.jsonl -> the claims ledger page (missed by the name rule)",
    ),
    "scripts/lanes.py": ("view", "the shared claim ledger -> lanes page (missed by the name rule)"),
    "scripts/reachable.py": (
        "view",
        "module graph + pins -> reachability table (missed by the name rule)",
    ),
    "scripts/ops.py": (
        "one-off",
        "one unattended night run's five sections (missed by the name rule)",
    ),
    "scripts/toolbelt_card.py": (
        "view",
        "explain_targets.PROVENANCE -> the toolbelt card (missed by the name rule)",
    ),
    "scripts/engine_ab.py": ("different", "composition A/B rig: composes and shoots two editions"),
    "scripts/edition_reel/loop.py": (
        "different",
        "renders the edition reel (browser pages, not a report page)",
    ),
    "scripts/gen_schema_doc.py": ("different", "regenerates the DDL block of docs/schema.md"),
    "scripts/quarantine.py": ("different", "writes a flaky test into quarantine.toml"),
}


@dataclass
class Candidate:
    module: str
    functions: list[str] = field(default_factory=list)
    targets: list[str] = field(default_factory=list)
    importers: list[str] = field(default_factory=list)
    ir: list[str] = field(default_factory=list)
    lines: int = 0
    tool: str = ""
    cls: str = ""
    why: str = ""


def makefile_targets() -> dict[str, list[str]]:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    out: dict[str, list[str]] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+):(?:\s|$)", line)
        if m and not line.startswith("\t"):
            cur = m.group(1)
            out.setdefault(cur, [])
        elif line.startswith("\t") and cur:
            out[cur].append(line.strip())
    return out


def page_functions(tree: ast.Module) -> list[str]:
    names: list[str] = []
    wanted = re.compile(r"^(render|render_[a-z0-9_]+|page)$")
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and wanted.match(node.name):
            if node.returns is not None or any(isinstance(x, ast.Return) for x in ast.walk(node)):
                names.append(node.name)
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and re.match(r"^render_(md|html)$", item.name):
                    names.append(f"{node.name}.{item.name}")
    return names


def import_edges(files: list[Path]) -> dict[str, set[str]]:
    """module rel path -> rel paths it imports (same repo, by module stem or dotted path)."""
    by_stem: dict[str, str] = {}
    for p in files:
        rel = str(p.relative_to(ROOT))
        by_stem[p.stem] = rel
        by_stem[".".join(p.relative_to(ROOT).with_suffix("").parts)] = rel
    out: dict[str, set[str]] = {}
    for p in files:
        rel = str(p.relative_to(ROOT))
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        deps: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name in by_stem:
                        deps.add(by_stem[a.name])
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module in by_stem:
                    deps.add(by_stem[node.module])
                for a in node.names:
                    key = f"{node.module}.{a.name}"
                    if key in by_stem:
                        deps.add(by_stem[key])
        out[rel] = deps
    return out


def module_hits(rel: str, recipe: list[str]) -> bool:
    body = " ".join(recipe)
    stem = Path(rel).stem
    dotted = ".".join(Path(rel).with_suffix("").parts)
    return bool(
        rel in body
        or re.search(rf"(?<![A-Za-z0-9_-]){re.escape(stem)}\.py", body)
        or f"-m {dotted}" in body
    )


def consumers(needle: str) -> dict[str, object]:
    """Files naming `needle`, split code / docs / tests / records, by `git grep -l`."""
    ran = proc.run(["git", "grep", "-l", "-E", needle, "--", "."], cwd=ROOT)
    files = str(ran.stdout).split()
    buckets: dict[str, list[str]] = {"code": [], "docs": [], "tests": [], "records": []}
    for f in files:
        if f.startswith("evidence/projection/") or f == "docs/projection-layer-design.md":
            continue  # the census and the document describing it are not consumers
        if f.startswith("docs/") or (f.endswith(".md") and not f.startswith("evidence/")):
            buckets["docs"].append(f)
        elif "/tests/" in f or f.startswith("scripts/tests") or "test_" in Path(f).name:
            buckets["tests"].append(f)
        elif f.startswith("evidence/") or f.startswith("harness-local/"):
            buckets["records"].append(f)
        else:
            buckets["code"].append(f)
    counts = {k: len(v) for k, v in buckets.items()}
    return {
        "total": sum(counts.values()),
        **counts,
        "code_files": sorted(buckets["code"]),
    }


def scan() -> tuple[list[Candidate], dict[str, set[str]]]:
    targets = makefile_targets()
    owned = {m: tool for tool, t in PAGE_TOOLS.items() for m in t["owns"]}
    all_py = [
        p
        for base in ("scripts", "harness")
        for p in sorted((ROOT / base).rglob("*.py"))
        if "/tests/" not in str(p.relative_to(ROOT))
        and "conftest" not in p.name
        and "harness/bin/tdt_test_visibility/" not in str(p.relative_to(ROOT))
    ]
    edges = import_edges(all_py)
    importers: dict[str, set[str]] = {}
    for mod, deps in edges.items():
        for d in deps:
            importers.setdefault(d, set()).add(mod)
    found: list[Candidate] = []
    for path in all_py:
        rel = str(path.relative_to(ROOT))
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        fns = page_functions(tree)
        if not fns:
            continue
        text = path.read_text(encoding="utf-8")
        hits = {t for t, recipe in targets.items() if module_hits(rel, recipe)}
        imps = sorted(importers.get(rel, ()))
        for imp in imps:
            for t, recipe in targets.items():
                if module_hits(imp, recipe):
                    hits.add(t)
        found.append(
            Candidate(
                module=rel,
                functions=fns,
                targets=sorted(hits),
                importers=imps,
                ir=sorted(k for k, pat in IR.items() if re.search(pat, text)),
                lines=len(text.splitlines()),
                tool=owned.get(rel, ""),
            )
        )
    return found, edges


def main() -> int:
    found, _ = scan()
    seen = {c.module for c in found}
    for rel in sorted(RULE_BLIND_SPOT):
        if rel in seen or not (ROOT / rel).is_file():
            continue
        text = (ROOT / rel).read_text(encoding="utf-8")
        found.append(
            Candidate(
                module=rel,
                functions=[],
                targets=sorted(t for t, r in makefile_targets().items() if module_hits(rel, r)),
                ir=sorted(k for k, pat in IR.items() if re.search(pat, text)),
                lines=len(text.splitlines()),
                tool="",
            )
        )
    tools = [c for c in found if c.tool]
    orphans = [c for c in found if not c.tool]
    for c in orphans:
        cls, why = ORPHANS.get(c.module, ("UNCLASSIFIED", ""))
        c.cls, c.why = cls, why
    tool_caps = {
        "explain": {
            "code": r"scripts/explain\.py|from explain|import explain|explain_gates"
            r"|explain_targets|explain_brief",
            "docs": r"make explain|scripts/explain",
        },
        "selftest": {
            "code": r"harness\.core\.selftest|harness/core/selftest|selftest_page|make selftest",
            "docs": r"harness\.core\.selftest|harness/core/selftest",
        },
        "tip-audit": {
            "code": r"tip_audit|tip-audit|tip_inputs|tip_stamps",
            "docs": r"tip-audit|tip_audit",
        },
        "scorecard": {
            "code": r"harness/scorecard|harness\.scorecard|make scorecard",
            "docs": r"scorecard",
        },
    }
    consumer_counts = {tool: consumers(pat["code"]) for tool, pat in tool_caps.items()}
    doc = {
        "rule": "non-test scripts/ or harness/ module (excluding tdt_test_visibility) defining a "
        "renderer (top-level render/render_*/page, or Page.render_md/render_html), plus the "
        "declared RULE_BLIND_SPOT modules that print through their own vocabulary; page tools "
        "declared in PAGE_TOOLS; every other page module is an orphan classified in ORPHANS",
        "page_tools": PAGE_TOOLS,
        "tool_modules": [asdict(c) for c in tools],
        "orphans": [asdict(c) for c in orphans],
        "consumers": consumer_counts,
        "counts": {
            "page_tools": len(PAGE_TOOLS),
            "tool_modules": len(tools),
            "orphans": len(orphans),
            "views": sum(1 for c in orphans if c.cls == "view"),
            "one_off": sum(1 for c in orphans if c.cls == "one-off"),
            "different": sum(1 for c in orphans if c.cls == "different"),
            "unclassified": sum(1 for c in orphans if c.cls == "UNCLASSIFIED"),
            "orphan_lines": sum(c.lines for c in orphans),
            "rule_found_orphans": len(orphans)
            - sum(1 for c in orphans if c.module in RULE_BLIND_SPOT),
            "rule_blind_spot": len(RULE_BLIND_SPOT),
        },
    }
    out = ROOT / "evidence" / "projection" / "census.json"
    out.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc["counts"], indent=1))  # noqa: T201 - this script prints its summary
    for c in orphans:
        targets = ",".join(c.targets) or "-"
        print(  # noqa: T201
            f"{c.cls:10s} {c.module:38s} {c.lines:4d}L targets={targets}"
        )
    print(  # noqa: T201
        "UNCLASSIFIED:", [c.module for c in orphans if c.cls == "UNCLASSIFIED"]
    )
    for tool, cc in consumer_counts.items():
        print(  # noqa: T201
            f"{tool:10s} total={cc['total']} code={cc['code']} docs={cc['docs']} "
            f"tests={cc['tests']} records={cc['records']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
