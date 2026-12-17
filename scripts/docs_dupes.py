"""Rule-owner first: a restated root rule is a second home; shingles are the secondary signal.

The scout measured the two duplication measures disagreeing, and that disagreement is the finding:
5-gram overlap was 2.2 % of the corpus while the eight root `AGENTS.md` rules were restated in
~10.9 non-ADR docs each (`verify-fast` 19, `404` 15, reasons 14 on its stale tree). A threshold-only
shingle gate at 40 % passes today and would stay green while every non-negotiable lives in a dozen
copies (scout R8). So this script reports the **rule-owner table first** — each rule, its owner,
and every doc that restates it, with line + example context — and the **5-gram shingle queue
second** (overall shared ratio + top pairs, with a document-frequency cap so boilerplate does not
quadratically swamp the pair list).

**Scope (data, stated):** the eight rules are in `RULES`, owned by root `AGENTS.md` (the one owner
of the contracts; `verify_fast` is the command rule that lives in the same file). The restatement
population is tracked `*.md` excluding records — `docs/adr/`, `docs/archive/`, `evidence/` — and
the owner file itself. Shingles exclude `docs/archive/` and `evidence/`, include ADRs, and are
word 5-grams over lowercase alphanumerics.

**Report-only by default; `--check` is the ratchet.** `--write-baseline` records today's
restatements in `evidence/docs-dupes-baseline.json` and refuses to add a doc or rule (a baseline
may only shrink). `--check` fails when any restatement is not in the baseline, names the improved
rows (non-fatal; `--write-baseline` shrinks the baseline), and refuses (exit 2) when no baseline
exists so a green cannot be claimed on nothing.

    uv run python scripts/docs_dupes.py                     # report: rules table + shingles
    uv run python scripts/docs_dupes.py --json              # the same as data
    uv run python scripts/docs_dupes.py --check             # red on a new restatement
    uv run python scripts/docs_dupes.py --write-baseline    # shrink the baseline (never raises)

Exit: 0 printed / check green · 1 `--check` finding or a refused baseline write · 2 not measured
(not a git checkout, no tracked markdown, no root `AGENTS.md`, or no baseline).
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

DEFAULT_BASELINE = "evidence/docs-dupes-baseline.json"
#: The owner of the root rules: `AGENTS.md`'s non-negotiables plus the verify-fast command rule.
OWNER = "AGENTS.md"
#: Records quote history; they are not a second home for a live rule.
RECORD_PREFIXES = ("docs/adr/", "docs/archive/", "evidence/")
SCOPE_NOTE = (
    "tracked *.md excluding docs/adr/, docs/archive/, evidence/ and the rule owner AGENTS.md"
)
#: The deny-list of phrases: one row per root rule, owner and example statement. Patterns are
#: alternatives; a doc restates the rule when any pattern matches (case-insensitive).
RULES: tuple[dict[str, Any], ...] = (
    {
        "id": "user_id",
        "owner": OWNER,
        "statement": "Every repository query takes user_id",
        "patterns": (r"\buser_id\b",),
    },
    {
        "id": "404_not_403",
        "owner": OWNER,
        "statement": "Foreign resource -> 404, not 403",
        "patterns": (r"\b404\b", r"\bnot 403\b"),
    },
    {
        "id": "append_only",
        "owner": OWNER,
        "statement": "editions and item_versions are append-only",
        "patterns": (r"append-only",),
    },
    {
        "id": "never_update",
        "owner": OWNER,
        "statement": "Never update either",
        "patterns": (r"never update",),
    },
    {
        "id": "plugins_sdk",
        "owner": OWNER,
        "statement": "Plugins import only the SDK",
        "patterns": (r"import only the (?:plugin )?SDK", r"only the plugin SDK"),
    },
    {
        "id": "reasons_shape",
        "owner": OWNER,
        "statement": "Reasons are {kind, code, params}, never prose",
        "patterns": (r"kind,\s*code,\s*params",),
    },
    {
        "id": "never_log_secrets",
        "owner": OWNER,
        "statement": "Never log secrets or item content",
        "patterns": (
            r"never log secrets",
            r"do not log secrets",
            r"secrets or item content",
            r"never log an item",
        ),
    },
    {
        "id": "verify_fast",
        "owner": OWNER,
        "statement": "verify-fast is advisory; the merge question is make verdict",
        "patterns": (r"verify-fast",),
    },
)
#: Shingle parameters: word 5-grams, and pairs only from grams shared by at most this many docs.
NGRAM = 5
PAIR_DF_CAP = 20
TOP_PAIRS = 10
TOKEN = re.compile(r"[a-z0-9_]+")
SHINGLE_EXCLUDES = ("docs/archive/", "evidence/")


class Unmeasurable(Exception):
    """Nothing was measured: not a checkout, no tracked markdown, no owner, or no baseline."""


def _resolve(root: Path, value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def tracked_md(root: Path) -> list[str]:
    """Every tracked `*.md`, sorted; `Unmeasurable` outside a checkout or on an empty tree."""
    if proc.run(["git", "rev-parse", "--git-dir"], cwd=root).code != 0:
        raise Unmeasurable(f"{root} is not a git repository")
    done = proc.run(["git", "ls-files", "-z", "--", "*.md"], cwd=root, text=False)
    docs = sorted(one.decode("utf-8", "replace") for one in done.stdout.split(b"\0") if one)
    if not docs:
        raise Unmeasurable(f"no tracked *.md in {root}")
    return docs


def in_scope(rel: str) -> bool:
    """A tracked doc that may restate a root rule: not a record and not the owner."""
    return rel != OWNER and not rel.startswith(RECORD_PREFIXES)


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8", errors="replace")


def _matcher(rule: dict[str, Any]) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in rule["patterns"]), re.IGNORECASE)


def rule_report(root: Path, tracked: Sequence[str] | None = None) -> dict[str, Any]:
    """The rule-owner table: every rule, its owner, and every doc restating it with a line."""
    docs = list(tracked) if tracked is not None else tracked_md(root)
    if OWNER not in docs:
        raise Unmeasurable(f"no root {OWNER} in {root}: the rule owner is not on this tree")
    scope = [rel for rel in sorted(docs) if in_scope(rel)]
    rows: list[dict[str, Any]] = []
    for rule in RULES:
        matcher = _matcher(rule)
        hits: list[dict[str, Any]] = []
        for rel in scope:
            target = root / rel
            if not target.is_file():
                continue
            for number, line in enumerate(_read(root, rel).splitlines(), 1):
                if matcher.search(line):
                    hits.append({"path": rel, "line": number, "example": line.strip()[:160]})
                    break
        rows.append(
            {
                "rule": rule["id"],
                "owner": rule["owner"],
                "statement": rule["statement"],
                "count": len(hits),
                "docs": [hit["path"] for hit in hits],
                "hits": hits,
            }
        )
    restatements = sum(row["count"] for row in rows)
    return {
        "schema": 1,
        "scope": SCOPE_NOTE,
        "rules": len(RULES),
        "in_scope_docs": len(scope),
        "restatements": restatements,
        "avg": round(restatements / len(RULES), 1),
        "per_rule": {row["rule"]: row["count"] for row in rows},
        "rows": rows,
    }


def shingle_report(root: Path, tracked: Sequence[str] | None = None) -> dict[str, Any]:
    """Word 5-gram overlap: overall shared ratio and the top pairs by shared grams."""
    docs = list(tracked) if tracked is not None else tracked_md(root)
    corpus = [rel for rel in sorted(docs) if not rel.startswith(SHINGLE_EXCLUDES)]
    grams: dict[tuple[str, ...], set[int]] = {}
    per_file: dict[int, int] = {}
    for index, rel in enumerate(corpus):
        if not (root / rel).is_file():
            per_file[index] = 0
            continue
        words = TOKEN.findall(_read(root, rel).lower())
        own = set(
            zip(words, words[1:], words[2:], words[3:], words[4:], strict=False)
            if len(words) >= NGRAM
            else ()
        )
        per_file[index] = len(own)
        for gram in own:
            grams.setdefault(gram, set()).add(index)
    shared = sum(1 for owners in grams.values() if len(owners) > 1)
    total = len(grams)
    pairs: Counter[tuple[int, int]] = Counter()
    for owners in grams.values():
        if 1 < len(owners) <= PAIR_DF_CAP:
            for left, right in itertools.combinations(sorted(owners), 2):
                pairs[(left, right)] += 1
    top: list[dict[str, Any]] = []
    for (left, right), count in sorted(
        pairs.items(), key=lambda row: (-row[1], corpus[row[0][0]], corpus[row[0][1]])
    )[:TOP_PAIRS]:
        smaller = min(per_file[left], per_file[right])
        top.append(
            {
                "a": corpus[left],
                "b": corpus[right],
                "shared": count,
                "pct_of_smaller": round(100.0 * count / smaller, 1) if smaller else 0.0,
            }
        )
    return {
        "schema": 1,
        "documents": len(corpus),
        "unique_grams": total,
        "shared_grams": shared,
        "shared_ratio": round(shared / total, 3) if total else 0.0,
        "pair_df_cap": PAIR_DF_CAP,
        "top_pairs": top,
    }


def _baseline_document(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": 1,
        "scope": SCOPE_NOTE,
        "rules": {
            row["rule"]: {"owner": row["owner"], "docs": sorted(row["docs"])}
            for row in report["rows"]
        },
    }


def load_baseline(path: Path) -> dict[str, Any]:
    """The baseline's rules table, or `Unmeasurable` when the file cannot be read."""
    if not path.is_file():
        raise Unmeasurable(f"no baseline at {path} — run --write-baseline once")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        rules = document["rules"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Unmeasurable(f"unreadable baseline {path}: {exc}") from exc
    if not isinstance(rules, dict):
        raise Unmeasurable(f"baseline {path} has no rules table")
    return document


def check(
    root: Path, baseline_path: Path, tracked: Sequence[str] | None = None
) -> tuple[list[str], dict[str, Any]]:
    """Findings are new restatements; improved rows are named so the baseline can shrink."""
    baseline = load_baseline(baseline_path)
    report = rule_report(root, tracked)
    findings: list[str] = []
    improved: list[str] = []
    for row in report["rows"]:
        known = set(baseline["rules"].get(row["rule"], {}).get("docs", []))
        current = {hit["path"]: hit for hit in row["hits"]}
        for path in sorted(set(current) - known):
            hit = current[path]
            findings.append(
                f"new restatement of {row['rule']}: {path}:{hit['line']} — {hit['example']} "
                f"(owner {row['owner']}; link to the owner instead)"
            )
        for path in sorted(known - set(current)):
            improved.append(f"{row['rule']}: {path}")
    info = {
        "in_scope_docs": report["in_scope_docs"],
        "restatements": report["restatements"],
        "avg": report["avg"],
        "baseline_rows": sum(len(v.get("docs", [])) for v in baseline["rules"].values()),
        "new": len(findings),
        "improved": improved,
    }
    return findings, info


def write_baseline(root: Path, target: Path, tracked: Sequence[str] | None = None) -> int:
    """Record today's restatements; refuse to add a row (the baseline may only shrink)."""
    report = rule_report(root, tracked)
    current = {row["rule"]: sorted(row["docs"]) for row in report["rows"]}
    if target.is_file():
        old = load_baseline(target)["rules"]
        added: list[str] = []
        for rule, docs in current.items():
            known = set(old.get(rule, {}).get("docs", []))
            added.extend(f"{rule}: {path}" for path in docs if path not in known)
        if added:
            for line in added:
                print(
                    f"dupes baseline: refuses to add restatement — {line} (fix the doc or the rule "
                    "instead; the baseline may only shrink)"
                )
            return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(_baseline_document(report), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"dupes baseline: {report['restatements']} restatement(s) across {len(RULES)} rule(s) "
        f"in {report['in_scope_docs']} doc(s) -> {target.name}"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rule-owner duplication detector + shingles.")
    parser.add_argument(
        "--root", default=str(ROOT), help="repository root (default: this checkout)"
    )
    parser.add_argument("--json", action="store_true", help="print rules + shingles as JSON")
    parser.add_argument("--check", action="store_true", help="red on a new restatement")
    parser.add_argument("--baseline", default=DEFAULT_BASELINE, help="baseline JSON to read")
    parser.add_argument("--out", default=None, help="baseline JSON to write (default: --baseline)")
    parser.add_argument(
        "--write-baseline", action="store_true", help="shrink the baseline to today's restatements"
    )
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        if args.write_baseline:
            target = _resolve(root, args.out if args.out is not None else args.baseline)
            return write_baseline(root, target)
        if args.check:
            findings, info = check(root, _resolve(root, args.baseline))
            if findings:
                for line in findings:
                    print(f"dupes: {line}")
                print(
                    f"dupes: check red — {len(findings)} new restatement(s) · "
                    f"{info['restatements']} total in {info['in_scope_docs']} doc(s)"
                )
                return 1
            for line in info["improved"]:
                print(f"dupes: baseline may shrink — {line} no longer restates the rule")
            print(
                f"dupes: check green — {info['restatements']} restatement(s) (avg {info['avg']} "
                f"per rule) in {info['in_scope_docs']} doc(s) · {len(info['improved'])} improved"
            )
            return 0
        report = rule_report(root)
        shingles = shingle_report(root)
        if args.json:
            print(
                json.dumps(
                    {"schema": 1, "rules": report, "shingles": shingles},
                    indent=2,
                    sort_keys=True,
                )
            )
            return 0
        print(
            f"dupes: {report['restatements']} restatement(s) across {report['rules']} rule(s), "
            f"avg {report['avg']} doc(s)/rule, in {report['in_scope_docs']} doc(s) "
            f"(scope: {SCOPE_NOTE})"
        )
        for row in report["rows"]:
            print(f"  {row['rule']:<18} {row['count']:>3} doc(s) — owner {row['owner']}")
        print(
            f"shingles: {shingles['shared_grams']} of {shingles['unique_grams']} 5-gram(s) shared "
            f"({shingles['shared_ratio'] * 100:.1f} %) over {shingles['documents']} doc(s)"
        )
        for row in shingles["top_pairs"][:3]:
            print(
                f"  {row['shared']:>4} shared ({row['pct_of_smaller']}% of smaller) "
                f"{row['a']} <-> {row['b']}"
            )
        return 0
    except Unmeasurable as exc:
        print(f"dupes: NOT MEASURED — {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
