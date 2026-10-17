#!/usr/bin/env python3
"""The Daily Tea agentic harness CLI. Local-first, model/editor agnostic.

Commands:
  capture   Append a failure/lesson/success/note to the inbox.
  recall    Surface relevant rules and unpromoted captures for a domain.
  use       Record that a recalled capture was actually applied.
  digest    Summarise the inbox over a time window.
  promote   List candidates, or accept one by key.
  rules     List or show promoted rules.
  check     Scan for seam touches; intended for pre-commit.
            --task/--fail-on-seam enforce the recall gate (see README).
  scrub     Scan tracked files for personal identifiers (home paths,
            hostnames, tokens, emails). Default pre-public-branch gate.
  task      Manage tasks (new, update, list, show).
  corpus    Manage the failure corpus (list, show, run).
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
UTC = datetime.UTC

_DEFAULT_TASK_TEMPLATE = """---
id: TASK-XXX
title: ""
owner: ""
branch: ""
status: NOT_STARTED
subproject: ""
depends_on: []
created: ""
updated: ""
---

## Goal

## Non-goals

## Definition
<!-- The agent fills this at creation time, before Plan. A task without a
     Definition is a request, not a task: rewrite the ask, don't just log it. -->
- **Beyond the ask:** (what a top professional in this field would do here that
  the requester is not asking for)
- **Raw material:** (the rawest sources to work from — spec sections, invariants,
  failing repro, real data — not a digest or summary of them)
- **Method and tools:** (the specific methods and tools to use)
- **Independent proof:** (what, other than the agent or the requester, would
  show the result is right)
- **Rewritten ask:** (the request restated to ask for exactly the above)

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress

## Artifacts

## Claims

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification
"""

_FALLBACK_CFG: dict[str, Any] = {
    "paths": {
        "rules": "harness/memory/rules",
        "inbox": "harness-local/inbox",
        "stats": "harness-local/stats",
        "tasks": "harness/tasks",
        "digests": "harness/digests",
        "corpus": "harness/corpus",
        "promoted": "harness/memory/promoted.json",
    },
    "seam_warn": {"enabled": False, "warn_paths": []},
    "domain_paths": {},
    "verify": {"fast": "make verify-fast", "gate_statuses": ["READY_FOR_REVIEW"]},
    "digest": {"window_days": 7},
    "recall_window_days": 30,
}


def _p(rel: str) -> Path:
    return ROOT / rel


def _now_iso() -> str:
    return datetime.datetime.now(UTC).isoformat(timespec="seconds")


def _today_utc() -> str:
    return datetime.datetime.now(UTC).date().isoformat()


# ---------- config ----------


def load_toml() -> dict[str, Any]:
    cfg_path = ROOT / "harness/harness.toml"
    if not cfg_path.exists():
        return _FALLBACK_CFG
    try:
        import tomllib
    except ImportError:
        print("[error] Python 3.11+ required for tomllib", file=sys.stderr)
        sys.exit(2)
    try:
        raw = cfg_path.read_bytes()
    except OSError as e:
        print(f"[error] cannot read {cfg_path}: {e}", file=sys.stderr)
        sys.exit(2)
    try:
        user_cfg = tomllib.loads(raw.decode("utf-8"))
    except Exception as e:
        print(f"[error] harness.toml is malformed: {e}", file=sys.stderr)
        sys.exit(2)
    merged = dict(_FALLBACK_CFG)
    for k, v in user_cfg.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = {**merged[k], **v}
        else:
            merged[k] = v
    return merged


CFG = load_toml()


# ---------- git helpers ----------


def _git_changed_paths() -> list[str]:
    """Union of unstaged, staged, untracked, and (if a base exists) committed-not-merged."""
    if not (ROOT / ".git").exists():
        return []
    cmds = [
        ["git", "diff", "--name-only", "HEAD"],
        ["git", "diff", "--name-only", "--cached"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ]
    has_remote = subprocess.run(
        ["git", "remote"], capture_output=True, text=True, cwd=ROOT
    ).stdout.strip()
    if has_remote:
        for base in ("origin/main", "origin/master"):
            r = subprocess.run(
                ["git", "rev-parse", "--verify", base],
                capture_output=True,
                cwd=ROOT,
            )
            if r.returncode == 0:
                cmds.append(["git", "diff", "--name-only", f"{base}...HEAD"])
                break
    paths: set[str] = set()
    for c in cmds:
        try:
            out = subprocess.check_output(c, text=True, cwd=ROOT)
        except subprocess.CalledProcessError:
            continue
        paths.update(p for p in out.split() if p)
    return sorted(paths)


def _domain_for_path(path: str) -> str | None:
    mapping = CFG.get("domain_paths", {})
    for domain, prefixes in mapping.items():
        if any(path.startswith(prefix) for prefix in prefixes):
            return domain
    return None


def _seam_hits() -> list[tuple[str, str | None]]:
    sw = CFG.get("seam_warn", {})
    if not sw.get("enabled"):
        return []
    warn_paths = sw.get("warn_paths", [])
    hits = []
    for p in _git_changed_paths():
        if any(p.startswith(w) for w in warn_paths):
            hits.append((p, _domain_for_path(p)))
    return hits


def _warn_if_seam_touched() -> None:
    for path, domain in _seam_hits():
        suffix = f" (domain: {domain})" if domain else ""
        print(f"[warn] touches critical seam: {path}{suffix}", file=sys.stderr)


def _head_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=ROOT).strip()
    except subprocess.CalledProcessError:
        return ""


def _diff_paths(base: str | None) -> list[str]:
    """Changed paths since `base`, plus unstaged/staged/untracked."""
    paths: set[str] = set()
    cmds = ([["git", "diff", "--name-only", f"{base}..HEAD"]] if base else []) + [
        ["git", "diff", "--name-only", "HEAD"],
        ["git", "diff", "--name-only", "--cached"],
        ["git", "ls-files", "--others", "--exclude-standard"],
    ]
    for c in cmds:
        try:
            out = subprocess.check_output(c, text=True, cwd=ROOT)
        except subprocess.CalledProcessError:
            continue
        paths.update(p for p in out.split() if p)
    return sorted(paths)


def _task_base(f: Path) -> str | None:
    m = re.search(r'^base: "([0-9a-f]{7,40})"', f.read_text(), flags=re.M)
    return m.group(1) if m else None


def _active_task_files() -> list[Path]:
    d = _active_dir()
    return sorted(d.glob("TASK-*.md"))


def _section_domains(text: str) -> set[str]:
    """Domains recorded in a task file's `## Recall` section.

    Record lines start with `### ` (distinct from the template's HTML comments).
    Format: `### <ts> <domain1, domain2>: <rule ids>.
    """
    out: set[str] = set()
    in_sec = False
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("## "):
            in_sec = s == "## Recall"
            continue
        if in_sec and s.startswith("### "):
            body = s[4:].split(" ", 1)[1] if " " in s[4:] else ""
            left = body.split(":", 1)[0].strip()
            for d in left.split(","):
                d = d.strip()
                if d:
                    out.add(d)
    return out


def _record_recall(f: Path, domain: str, ids: list[str]) -> bool:
    """Append a recall record line. Returns False if already recorded."""
    text = f.read_text()
    if domain in _section_domains(text):
        return False
    line = f"### {_now_iso()} {domain}: {', '.join(ids) if ids else 'none'}"
    lines = text.splitlines()
    if "## Recall" in lines:
        i = lines.index("## Recall")
        j = i
        k = i + 1
        while k < len(lines) and not lines[k].startswith("## "):
            if lines[k].strip().startswith("### "):
                j = k
            k += 1
        lines.insert(j + 1, line)
    else:
        lines += ["", "## Recall", line]
    f.write_text("\n".join(lines) + "\n")
    return True


def _active_rules() -> list[dict]:
    rules: list[dict] = []
    rdir = _p(CFG["paths"]["rules"])
    if rdir.exists():
        for f in sorted(rdir.glob("RULE-*.json")):
            try:
                r = json.loads(f.read_text())
            except Exception:
                continue
            if r.get("status", "active") == "active":
                rules.append(r)
    return rules


def _dead_prefixes() -> list[str]:
    dead = []
    for prefixes in CFG.get("domain_paths", {}).values():
        for p in prefixes:
            if not (ROOT / p).exists():
                dead.append(p)
    return dead


# ---------- promoted set ----------


def _load_promoted() -> set[tuple[str, str]]:
    p = _p(CFG["paths"]["promoted"])
    if not p.exists():
        return set()
    try:
        data = json.loads(p.read_text())
    except Exception:
        return set()
    return {(e.get("task", ""), e.get("ts", "")) for e in data.get("promoted", [])}


def _append_promoted(task: str, ts: str, rule_id: str) -> None:
    p = _p(CFG["paths"]["promoted"])
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        try:
            data = json.loads(p.read_text())
        except Exception:
            data = {"promoted": []}
    else:
        data = {"promoted": []}
    data["promoted"].append(
        {
            "task": task,
            "ts": ts,
            "rule": rule_id,
            "promoted_at": _now_iso(),
        }
    )
    p.write_text(json.dumps(data, indent=2))


# ---------- inbox iteration ----------


def _iter_inbox(window_days: int | None = None) -> list[dict]:
    inbox = _p(CFG["paths"]["inbox"])
    if not inbox.exists():
        return []
    cutoff = None
    if window_days is not None:
        cutoff = datetime.datetime.now(UTC).date() - datetime.timedelta(days=window_days)
    entries = []
    for f in sorted(inbox.glob("*.jsonl")):
        try:
            file_date = datetime.date.fromisoformat(f.stem)
        except ValueError:
            continue
        if cutoff and file_date < cutoff:
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            e["_file"] = str(f.relative_to(ROOT))
            entries.append(e)
    return entries


# ---------- capture ----------


def cmd_capture(a) -> int:
    inbox = _p(CFG["paths"]["inbox"])
    inbox.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": _now_iso(),
        "task": a.task,
        "type": a.type,
        "domain": a.domain,
        "subproject": a.subproject or "",
        "tags": [t.strip() for t in a.tags.split(",") if t.strip()] if a.tags else [],
        "summary": a.summary,
        "resolution": a.resolution or "",
    }
    domain_values = CFG.get("domains", {}).get("values", [])
    if domain_values and a.domain not in domain_values:
        print(
            f"error: domain '{a.domain}' is not in harness.toml [domains].values:\n"
            f"  {', '.join(domain_values)}",
            file=sys.stderr,
        )
        return 2
    if not re.match(r"^TASK-[A-Z]{2}\d{4}$", a.task) and not re.match(r"^TASK-\d{4}$", a.task):
        print(
            f"warning: task '{a.task}' does not look like a task id "
            "(TASK-DK0001 or legacy TASK-0001); recording anyway",
            file=sys.stderr,
        )
    path = inbox / f"{_today_utc()}.jsonl"
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError as err:
        print(f"[error] cannot write {path.relative_to(ROOT)}: {err}", file=sys.stderr)
        return 1
    print(f"captured -> {path.relative_to(ROOT)}")
    _warn_if_seam_touched()
    return 0


# ---------- recall ----------


def _score(rule: dict, domain: str | None, tags: list[str]) -> int:
    score = 0
    if domain and rule.get("domain") == domain:
        score += 3
    score += 2 * len(set(rule.get("tags", [])) & set(tags))
    if rule.get("status", "active") == "active":
        score += 1
    return score


def cmd_recall(a) -> int:
    domain = a.domain
    domain_values = CFG.get("domains", {}).get("values", [])
    if domain and domain_values and domain not in domain_values:
        print(
            f"error: domain '{domain}' is not in harness.toml [domains].values:\n"
            f"  {', '.join(domain_values)}",
            file=sys.stderr,
        )
        return 2
    tags = [t.strip() for t in a.tags.split(",") if t.strip()] if a.tags else []
    promoted_keys = _load_promoted()
    resolved_keys = _resolved_keys()

    rules: list[dict] = []
    rdir = _p(CFG["paths"]["rules"])
    if rdir.exists():
        for f in sorted(rdir.glob("RULE-*.json")):
            try:
                r = json.loads(f.read_text())
            except Exception:
                continue
            if r.get("status") == "deprecated":
                continue
            rules.append(r)

    window = int(CFG.get("recall_window_days", 30))
    for e in _iter_inbox(window_days=window):
        if e.get("type") not in ("lesson", "failure"):
            continue
        if (e.get("task", ""), e.get("ts", "")) in promoted_keys:
            continue
        if (e.get("task", ""), e.get("ts", "")) in resolved_keys:
            continue
        rules.append(
            {
                "id": "INBOX",
                "domain": e.get("domain"),
                "tags": e.get("tags", []),
                "rule": e.get("summary"),
                "status": "candidate",
                "task": e.get("task", ""),
                "_ts": e.get("ts", ""),
            }
        )

    if domain:
        rules = [r for r in rules if r.get("domain") == domain]

    rules.sort(
        key=lambda r: (_score(r, domain, tags), r.get("_ts", ""), r.get("id", "")),
        reverse=True,
    )
    rules = rules[: a.limit]

    _recall_imprint(rules)

    if a.format == "json":
        print(json.dumps(rules, indent=2))
        return 0
    if rules:
        for r in rules:
            tags_str = ",".join(r.get("tags", []))
            status = r.get("status", "active")
            suffix = status + (f":{tags_str}" if tags_str else "")
            print(f"- [{r.get('id')}] ({r.get('domain')}, {suffix}) {r.get('rule')}")
            if r.get("id") == "INBOX" and r.get("task") and r.get("_ts"):
                print(f"    was this handy?  harness use {r['task']}@{r['_ts']}")
    else:
        print(f"No rules for domain '{domain}'.")
    if getattr(a, "for_task", None):
        f = _find_task(a.for_task)
        if not f:
            print(f"[error] task {a.for_task} not found", file=sys.stderr)
            return 1
        domain = a.domain or "all"
        if _record_recall(f, domain, [x.get("id", "") for x in rules]):
            print(f"recall recorded in {f.relative_to(ROOT)}")
        else:
            print(f"domain '{domain}' already recorded in {f.name}")
    return 0


# ---------- digest ----------


def _date(ts) -> str:
    return (ts or "")[:10]


def cmd_digest(a) -> int:
    window = CFG.get("digest", {}).get("window_days", 7)
    promoted_keys = _load_promoted()
    resolved_keys = _resolved_keys()
    stats = _occurrence_stats()
    by_domain: dict[str, int] = {}
    candidates: dict[str, dict] = {}
    total = 0
    for e in _iter_inbox(window_days=window):
        if (e.get("task", ""), e.get("ts", "")) in promoted_keys:
            continue
        if (e.get("task", ""), e.get("ts", "")) in resolved_keys:
            continue
        total += 1
        d = e.get("domain", "general")
        by_domain[d] = by_domain.get(d, 0) + 1
        if e.get("type") not in ("lesson", "failure"):
            continue
        k = _issue_key(e)
        # One line per issue; the most recent capture represents it, and the
        # total (whole inbox) is the occurrence count.
        prev = candidates.get(k)
        if prev is None or (e.get("ts", "") >= prev.get("ts", "")):
            candidates[k] = e

    recurring = [
        (s, e) for s, e in candidates.items() if stats.get(s, {}).get("occurrences", 1) > 1
    ]
    recurring.sort(key=lambda x: (-stats[x[0]]["occurrences"], x[1].get("ts", "")))
    recurring_summaries = {s for s, _ in recurring}
    singles = [e for s, e in candidates.items() if s not in recurring_summaries]

    lines = [f"# Harness digest — last {window} days", ""]
    lines.append(
        f"{total} captures across {len(by_domain)} domains; "
        f"{len(candidates)} unique lesson/failure candidates "
        f"({len(recurring)} recurring)."
    )
    lines.append("")

    lines.append("## Volume by domain")
    lines.append("")
    lines.append("| domain | captures |")
    lines.append("|---|---:|")
    for d, n in sorted(by_domain.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"| {d} | {n} |")
    lines.append("")

    lines.append("## Recurring (\u00d7N > 1)")
    lines.append("")
    if recurring:
        lines.append("Same issue captured multiple times — the strongest rule candidates.")
        lines.append("")
        for _k, e in recurring:
            lines.append(
                f"- **\u00d7{stats[_k]['occurrences']}** {e.get('summary')} "
                f"_({e.get('type')} · {e.get('task')} · {_date(e.get('ts'))})_"
            )
    else:
        lines.append("(none this window)")
    lines.append("")

    recall_window = int(CFG.get("recall_window_days", 30))
    expiring_cutoff = (
        datetime.datetime.now(UTC).date() - datetime.timedelta(days=recall_window - 7)
    ).isoformat()
    # Expiring-soon reads the recall window (not the digest window above): it
    # must see candidates up to recall_window days old to know what is about
    # to fall off the cliff.
    recall_candidates: dict[str, dict] = {}
    for e in _iter_inbox(window_days=recall_window):
        if e.get("type") not in ("lesson", "failure"):
            continue
        if (e.get("task", ""), e.get("ts", "")) in promoted_keys:
            continue
        if (e.get("task", ""), e.get("ts", "")) in resolved_keys:
            continue
        k = _issue_key(e)
        prev = recall_candidates.get(k)
        if prev is None or (e.get("ts", "") >= prev.get("ts", "")):
            recall_candidates[k] = e
    expiring = [
        e
        for e in recall_candidates.values()
        if _date(e.get("ts")) and _date(e.get("ts")) <= expiring_cutoff
    ]
    expiring.sort(key=lambda e: e.get("ts", ""))
    lines.append("## Expiring soon")
    lines.append("")
    lines.append(
        f"Aging out of the {recall_window}-day recall window within 7 days — "
        "promote or resolve before the cliff."
    )
    lines.append("")
    if expiring:
        for e in expiring:
            lines.append(
                f"- {e.get('summary')} _({e.get('type')} · {e.get('task')} · {_date(e.get('ts'))})_"
            )
    else:
        lines.append("(none this window)")
    lines.append("")

    lines.append("## Unpromoted candidates by domain")
    lines.append("")
    singles = [e for e in singles if e not in expiring]
    if singles:
        by_dom: dict[str, list[dict]] = {}
        for e in singles:
            by_dom.setdefault(e.get("domain", "general"), []).append(e)
        for d, n in sorted(by_domain.items(), key=lambda x: (-x[1], x[0])):
            items = by_dom.get(d)
            if not items:
                continue
            lines.append(f"### {d} ({n} captures)")
            lines.append("")
            for e in sorted(items, key=lambda x: x.get("ts", "")):
                lines.append(
                    f"- {e.get('summary')} "
                    f"_({e.get('type')} · {e.get('task')} · {_date(e.get('ts'))})_"
                )
            lines.append("")
    else:
        lines.append("(none)")
        lines.append("")

    text = "\n".join(lines) + "\n"
    print(text, end="")

    dest: Path | None = None
    if a.out:
        dest = _p(a.out)
    elif a.week:
        now = datetime.datetime.now(UTC).isocalendar()
        dest = _p(CFG["paths"]["digests"]) / f"{now.year}-W{now.week:02d}.md"
    if dest:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
        print(f"\nwrote {dest.relative_to(ROOT)}", file=sys.stderr)
    return 0


# ---------- promote ----------

_RULE_REQUIRED = {"id", "domain", "rule", "added", "added_by"}
_RULE_ALLOWED_STATUS = {"active", "superseded", "deprecated"}


def _validate_rule(r: dict) -> list[str]:
    errs = []
    for k in _RULE_REQUIRED:
        if not r.get(k):
            errs.append(f"missing required field: {k}")
    status = r.get("status", "active")
    if status not in _RULE_ALLOWED_STATUS:
        errs.append(f"invalid status: {status}")
    return errs


def _resolved_keys() -> set[tuple[str, str]]:
    """(task, ts) pairs marked handled via `harness resolve`.

    Resolved entries stay in the inbox for the record (and the occurrence
    count), but leave the recall and promotion pools immediately instead of
    waiting out the window."""
    path = _p(CFG["paths"]["stats"]) / "resolved.jsonl"
    if not path.exists():
        return set()
    keys: set[tuple[str, str]] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            task, ts = obj["key"].split("@", 1)
            keys.add((task, ts))
        except (ValueError, KeyError):
            continue
    return keys


def _candidates() -> list[dict]:
    promoted_keys = _load_promoted()
    resolved_keys = _resolved_keys()
    out = []
    for e in _iter_inbox():
        if e.get("type") not in ("lesson", "failure", "success"):
            continue
        if (e.get("task", ""), e.get("ts", "")) in promoted_keys:
            continue
        if (e.get("task", ""), e.get("ts", "")) in resolved_keys:
            continue
        out.append(e)
    return out


def _issue_key(e: dict) -> str:
    """Count key for a capture.

    Convention: known issues carry a stable `issue:<slug>` tag. Captures of the
    same issue then count as one (xN) regardless of wording. Without the tag,
    the exact summary text is the key.
    """
    for t in e.get("tags") or []:
        if t.startswith("issue:"):
            return t
    return e.get("summary") or ""


def _occurrence_stats() -> dict[str, dict]:
    """Occurrence stats per issue key over the whole inbox (unpromoted and promoted).

    A key that recurred across tasks is a higher-impact promotion candidate;
    `promote list`, `digest` and `promote accept` all read the same stats so the
    human and the stored rule evidence cannot disagree.
    """
    stats: dict[str, dict] = {}
    for e in _iter_inbox():
        k = _issue_key(e)
        if not k:
            continue
        st = stats.setdefault(
            k, {"occurrences": 0, "sessions": [], "first_seen": None, "last_seen": None}
        )
        st["occurrences"] += 1
        task = e.get("task")
        if task and task not in st["sessions"]:
            st["sessions"].append(task)
        t = e.get("ts")
        if t:
            if st["first_seen"] is None or t < st["first_seen"]:
                st["first_seen"] = t
            if st["last_seen"] is None or t > st["last_seen"]:
                st["last_seen"] = t
    return stats


# ---------- usage tracking ----------


def _usage_path() -> Path:
    return _p(CFG["paths"]["stats"]) / "usage.jsonl"


def _record_usage(event: dict) -> None:
    p = _usage_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
    except OSError as err:
        # Usage logging is advisory: recall and use must never fail because
        # the local stats file cannot be written.
        print(f"[warn] cannot write usage log {p}: {err}", file=sys.stderr)


def _usage_stats() -> dict[str, dict]:
    """Usage per candidate key (TASK-XXX@ISO-TIMESTAMP): recall impressions
    and explicit uses. Reads the local usage log; a missing file is zero
    usage, not an error."""
    stats: dict[str, dict] = {}
    p = _usage_path()
    if not p.exists():
        return stats
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        is_recall = ev.get("kind") == "recall"
        keys = ev.get("keys") if is_recall else [ev.get("key")]
        for key in keys or []:
            if not key:
                continue
            st = stats.setdefault(key, {"recalls": 0, "uses": 0})
            st["recalls" if is_recall else "uses"] += 1
    return stats


def _recall_imprint(rules: list[dict]) -> None:
    """Log the inbox candidates this recall returned, so exposure counts."""
    keys = [
        f"{r['task']}@{r['_ts']}"
        for r in rules
        if r.get("id") == "INBOX" and r.get("task") and r.get("_ts")
    ]
    if keys:
        _record_usage({"ts": _now_iso(), "kind": "recall", "keys": keys})


def cmd_use(a) -> int:
    key = a.key
    if "@" not in key:
        print("[error] key must be TASK-XXX@ISO-TIMESTAMP", file=sys.stderr)
        return 2
    task, ts = key.split("@", 1)
    found = any(e.get("task") == task and e.get("ts") == ts for e in _iter_inbox())
    if not found:
        print(f"[error] no inbox capture for {key}", file=sys.stderr)
        return 1
    _record_usage({"ts": _now_iso(), "kind": "use", "key": key})
    total = _usage_stats().get(key, {}).get("uses", 0)
    print(f"usage recorded for {key} ({total} uses total)")
    return 0


def cmd_resolve(a) -> int:
    key = a.key
    if "@" not in key:
        print("[error] key must be TASK-XXX@ISO-TIMESTAMP", file=sys.stderr)
        return 2
    task, ts = key.split("@", 1)
    match = next(
        (e for e in _iter_inbox() if e.get("task") == task and e.get("ts") == ts),
        None,
    )
    if not match:
        print(f"[error] no inbox entry for {key}", file=sys.stderr)
        return 1
    path = _p(CFG["paths"]["stats"]) / "resolved.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: set[str] = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    existing.add(json.loads(line)["key"])
                except (ValueError, KeyError):
                    continue
    if key not in existing:
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": _now_iso(), "key": key}) + "\n")
        except OSError as err:
            print(f"[error] cannot write {path}: {err}", file=sys.stderr)
            return 1
    print(f"resolved {key} \u2014 excluded from recall and promotion")
    return 0


def _next_rule_id() -> str:
    rdir = _p(CFG["paths"]["rules"])
    nums = []
    if rdir.exists():
        for f in rdir.glob("RULE-*.json"):
            m = re.match(r"RULE-(\d+)", f.stem)
            if m:
                nums.append(int(m.group(1)))
    return f"RULE-{max(nums or [0]) + 1:03d}"


def cmd_promote(a) -> int:
    if a.promote_cmd == "list":
        cands = _candidates()
        if not cands:
            print("No unpromoted lessons in inbox.")
            return 0
        stats = _occurrence_stats()
        usage = _usage_stats()

        def occurrences(e: dict) -> int:
            return stats.get(_issue_key(e), {}).get("occurrences", 1)

        def key_of(e: dict) -> str:
            return f"{e.get('task')}@{e.get('ts')}"

        def uses_of(e: dict) -> int:
            return usage.get(key_of(e), {}).get("uses", 0)

        # Applied knowledge leads: explicit uses, then recurrences, then newest.
        for e in sorted(cands, key=lambda x: (-uses_of(x), -occurrences(x), str(x.get("ts")))):
            u = usage.get(key_of(e), {})
            print(
                f"- {key_of(e)}  [{e.get('domain')}]  "
                f"\u00d7{occurrences(e)}  {u.get('recalls', 0)} recalls  {u.get('uses', 0)} uses  "
                f"{e.get('summary')}"
            )
        return 0

    if a.promote_cmd == "accept":
        key = a.key
        if "@" not in key:
            print("[error] key must be TASK-XXX@ISO-TIMESTAMP", file=sys.stderr)
            return 2
        task, ts = key.split("@", 1)
        match = next(
            (e for e in _candidates() if e.get("task") == task and e.get("ts") == ts),
            None,
        )
        if not match:
            print(f"[error] no unpromoted candidate for {key}", file=sys.stderr)
            return 1

        summary = match.get("summary", "")
        st = _occurrence_stats().get(
            _issue_key(match),
            {
                "occurrences": 1,
                "sessions": [match.get("task")],
                "first_seen": None,
                "last_seen": None,
            },
        )
        u = _usage_stats().get(key, {})

        rid = _next_rule_id()
        slug = re.sub(r"[^a-z0-9-]", "", "-".join(summary.lower().split()[:5])) or "rule"
        rule = {
            "id": rid,
            "domain": match.get("domain"),
            "subproject": match.get("subproject") or "",
            "tags": match.get("tags", []),
            "rule": summary,
            "rationale": match.get("resolution") or "",
            "source_refs": [s.strip() for s in a.refs.split(",") if s.strip()],
            "status": "active",
            "supersedes": None,
            "promotion_evidence": {
                "occurrences": st["occurrences"],
                "sessions": st["sessions"],
                "first_seen": st["first_seen"],
                "last_seen": st["last_seen"],
                "independent_sources": len(st["sessions"]) >= 2,
                "recalls": u.get("recalls", 0),
                "uses": u.get("uses", 0),
            },
            "evidence": [
                {
                    "ts": match.get("ts"),
                    "task": match.get("task"),
                    "summary": summary,
                    "resolution": match.get("resolution") or "",
                }
            ],
            "added": _today_utc(),
            "added_by": a.by,
        }
        errs = _validate_rule(rule)
        if errs:
            print("[error] rule failed validation:", file=sys.stderr)
            for e in errs:
                print(f"  - {e}", file=sys.stderr)
            return 1

        rdir = _p(CFG["paths"]["rules"])
        rdir.mkdir(parents=True, exist_ok=True)
        out = rdir / f"{rid}-{slug}.json"
        out.write_text(json.dumps(rule, indent=2))
        _append_promoted(task, ts, rid)
        print(f"wrote {out.relative_to(ROOT)}")
        print("next: commit the rule file and a dated digest.")
        return 0
    return 0


# ---------- rules ----------


def cmd_rules(a) -> int:
    rdir = _p(CFG["paths"]["rules"])
    if a.show:
        for f in rdir.glob(f"{a.show}*.json"):
            print(f.read_text())
            return 0
        print(f"[error] rule {a.show} not found", file=sys.stderr)
        return 1
    if not rdir.exists():
        print("no rules yet")
        return 0
    stale_days = CFG.get("digest", {}).get("stale_rule_days")
    today = datetime.date.today()
    for f in sorted(rdir.glob("RULE-*.json")):
        try:
            r = json.loads(f.read_text())
        except Exception:
            continue
        status = r.get("status", "active")
        mark = ""
        if stale_days and not r.get("permanent"):
            try:
                age = (today - datetime.date.fromisoformat(r["added"])).days
                if age > stale_days:
                    mark = "  [stale]"
            except (KeyError, ValueError):
                pass
        print(f"- [{r.get('id')}] ({status}, {r.get('domain')}) {r.get('rule')}{mark}")
    return 0


# ---------- check (pre-commit / gate) ----------


def cmd_check(a) -> int:
    sw = CFG.get("seam_warn", {})
    warn_paths = sw.get("warn_paths", [])

    if a.task:
        f = _find_task(a.task)
        if not f:
            print(f"[error] task {a.task} not found", file=sys.stderr)
            return 2
        paths = _diff_paths(_task_base(f))
        record_scope = [f]
    else:
        paths = _git_changed_paths()
        record_scope = _active_task_files()

    dead = _dead_prefixes()
    if dead:
        print(
            "[warn] domain_paths prefixes match no existing path: " + ", ".join(dead),
            file=sys.stderr,
        )

    if not sw.get("enabled", True):
        print("no seam touches detected (seam_warn disabled)")
        return 0

    hits = [(p, _domain_for_path(p)) for p in paths if any(p.startswith(w) for w in warn_paths)]
    if not hits:
        print("no seam touches detected")
        return 0

    print("seam touches detected:", file=sys.stderr)
    for path, domain in hits:
        suffix = f" [{domain}]" if domain else ""
        print(f"  - {path}{suffix}", file=sys.stderr)

    if not a.fail_on_seam:
        domains = sorted({d for _, d in hits if d})
        if domains:
            print("", file=sys.stderr)
            print("recall rules before committing:", file=sys.stderr)
            for d in domains:
                print(f"  harness recall --domain {d}", file=sys.stderr)
        # Advisory mode: never fail pre-commit.
        return 0

    # Gate mode: each touched domain needs a passing sensor or a recall record.
    missing, sensor_failed = [], []
    for d in sorted({d for _, d in hits if d}):
        sensor = next(
            (r.get("sensor") for r in _active_rules() if r.get("domain") == d and r.get("sensor")),
            None,
        )
        if sensor:
            # shlex.split, no shell: the command comes from a rule file, not a
            # shell, so config text can never reach a shell.
            r = subprocess.run(
                shlex.split(sensor["command"]),
                cwd=ROOT,
                capture_output=True,
            )
            if r.returncode != sensor.get("expect", 0):
                sensor_failed.append((d, sensor["command"]))
            continue
        have = set()
        for tf in record_scope:
            have |= _section_domains(tf.read_text())
        if d not in have:
            missing.append(d)
    if sensor_failed:
        for d, cmd in sensor_failed:
            print(f"[error] sensor failed for domain '{d}': {cmd}", file=sys.stderr)
        return 1
    if missing:
        for d in missing:
            hint = f" --for {a.task}" if a.task else ""
            print(f"[error] no recall record for domain: {d}", file=sys.stderr)
            print(f"        run: harness recall --domain {d}{hint}", file=sys.stderr)
        return 1
    print("seam gate passed: domains recorded or sensor-verified")
    return 0


# ---------- scrub (pre-public-branch gate) ----------

# Patterns that must never reach a public branch. Test fixtures with fake
# hosts (`u:p@h/dailytea`) and placeholder domains (example.*) do not match.
SCRUB_PATTERNS = [
    ("home path", re.compile(r"/(Users|home)/[A-Za-z0-9_.-]+/")),
    ("machine hostname", re.compile(r"@[A-Za-z0-9-]+\.local\b")),
    ("github token", re.compile(r"\bghp_[A-Za-z0-9]{10,}\b")),
    ("aws access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
]

# A URL (user:pass@host), a placeholder home, or a fake domain in a line is
# never a personal identifier. Real emails in prose still match.
_LINE_NOISE = re.compile(r"://|/Users/USER/|/home/USER/")
_PLACEHOLDER_EMAIL = re.compile(r"example\.")


def cmd_scrub(a) -> int:
    r = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        return 0  # not a git checkout; nothing to scan
    findings = []
    for rel in sorted(r.stdout.split()):
        path = ROOT / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for label, rx in SCRUB_PATTERNS:
                if label == "home path" and "/USER/" in line:
                    continue  # placeholder path
                m = rx.search(line)
                if m:
                    if label == "email" and _PLACEHOLDER_EMAIL.search(line):
                        continue  # placeholder domain
                    if label == "email" and "://" in line:
                        continue  # user:pass@host database URL
                    findings.append(f"{rel}:{i} [{label}] {line.strip()[:80]}")
    if findings:
        print("scrub: personal identifiers in tracked files:")
        for f in findings:
            print("  " + f)
        print(f"{len(findings)} finding(s); scrub before pushing public")
        return 1
    print("scrub clean")
    return 0


# ---------- task ----------


def _active_dir() -> Path:
    d = _p(CFG["paths"]["tasks"]) / "active"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _done_dir() -> Path:
    return _p(CFG["paths"]["tasks"]) / "done"


def _task_dirs() -> list[Path]:
    return [_active_dir(), _done_dir()]


def _task_files() -> list[Path]:
    """Every task file in active/ and done/.

    Done is included on purpose: a retired number must never be reused, or two
    branches can mint the same ID for two different tasks.
    """
    out: list[Path] = []
    for d in _task_dirs():
        if d.is_dir():
            out.extend(d.glob("TASK-*.md"))
    return out


# A task id is TASK- followed by an author prefix and a 4-digit counter.
# Legacy ids (TASK-0007) have no prefix and stay valid -- six such files exist
# and rewriting them would invalidate every memory capture that references them.
_TASK_ID_RE = re.compile(r"TASK-(?:[A-Z]{1,3})?\d{4}")
_AUTHOR_RE = re.compile(r"TASK-([A-Z]{1,3})\d{4}")


def _git_identity() -> tuple[str, str]:
    """Return (user.name, user.email) as configured, or ('', '')."""

    def cfg(key: str) -> str:
        try:
            return subprocess.check_output(
                ["git", "config", "--get", key], text=True, cwd=ROOT
            ).strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return ""

    return cfg("user.name"), cfg("user.email")


def _author_prefix() -> str:
    """Initials for this checkout's git identity, e.g. 'Dhruv Khatod' -> 'DK'.

    Empty string means "no usable identity". Callers decide whether that is
    fatal; `task new` treats it as fatal rather than silently minting into a
    shared namespace, which is the failure this prefix exists to prevent.
    """
    name, _ = _git_identity()
    tokens = [t for t in re.split(r"[^A-Za-z]+", name) if t]
    if not tokens:
        return ""
    # First token plus last token, so a three-part name gives two letters and
    # a one-word name gives one.
    return (tokens[0][0] + (tokens[-1][0] if len(tokens) > 1 else "")).upper()


def _legacy_ids() -> set[str]:
    """TASK-NNNN ids already present (no author prefix).

    `task new` reuses this space when the author has no prefix to give, and
    `_next_task_id` keeps counting above it so a retired number is not reused.
    """
    found = set()
    for f in _task_files():
        m = re.match(r"(TASK-\d{4})(?:-|$)", f.stem)
        if m:
            found.add(m.group(1))
    return found


def _next_task_id(prefix: str | None = None) -> str:
    """Next free id for this author, e.g. TASK-DK0007.

    The counter is per-prefix, so two authors branching from the same HEAD
    cannot collide -- the original bug. Legacy TASK-NNNN ids are counted
    separately and never shadowed.
    """
    if prefix is None:
        prefix = _author_prefix()
    if prefix:
        # Count only ids that carry this exact prefix. 'TASK-DK0007-x' and
        # 'TASK-DK0007' both match; 'TASK-DKX0007' does not.
        pat = re.compile(rf"TASK-{re.escape(prefix)}(\d+)(?:-.*)?$")
        nums = [int(m.group(1)) for f in _task_files() if (m := pat.match(f.stem))]
        return f"TASK-{prefix}{max(nums or [0]) + 1:04d}"
    # No usable identity. The caller (cmd_task new) refuses this path; it is
    # kept behaviourally identical to the old global counter for callers that
    # legitimately have no identity, and never shadows a legacy id.
    nums = [int(tid.split("-")[1]) for tid in _legacy_ids()]
    return f"TASK-{max(nums or [0]) + 1:04d}"


def _resolve_prefix(tid: str) -> str | None:
    """Author prefix embedded in an id, or None for a legacy TASK-NNNN id."""
    m = _AUTHOR_RE.fullmatch(tid)
    return m.group(1) if m else None


def _find_task(tid: str) -> Path | None:
    matches = []
    for d in _task_dirs():
        if d.is_dir():
            matches.extend(d.glob(f"{tid}-*.md"))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(
            f"[error] ambiguous task id {tid}: " + ", ".join(m.name for m in matches),
            file=sys.stderr,
        )
    return None


def cmd_task(a) -> int:
    if a.task_cmd == "new":
        tpl_path = _p(CFG["paths"]["tasks"]) / "TEMPLATE.md"
        tpl = tpl_path.read_text() if tpl_path.exists() else _DEFAULT_TASK_TEMPLATE
        prefix = _author_prefix()
        if a.id:
            tid = a.id
        else:
            if not prefix:
                print(
                    "[error] cannot derive a task id: git user.name is unset.\n"
                    "        Task ids are namespaced per author (TASK-<initials><NNNN>)\n"
                    "        so that two branches cannot mint the same id. Set it with\n"
                    '        `git config user.name "Your Name"`, or pass --id.',
                    file=sys.stderr,
                )
                return 2
            tid = _next_task_id(prefix)
        if not _TASK_ID_RE.fullmatch(tid):
            print(
                f"[error] task id must match TASK-NNNN or TASK-XXNNNN, got {tid}", file=sys.stderr
            )
            return 2
        if _find_task(tid):
            print(f"[error] {tid} already exists", file=sys.stderr)
            return 1
        slug = re.sub(r"[^a-z0-9-]", "", "-".join((a.title or "task").lower().split()[:4]))
        dest = _active_dir() / f"{tid}-{slug}.md"
        today = _today_utc()
        name, _email = _git_identity()
        text = (
            tpl.replace("TASK-XXX", tid)
            .replace('title: ""', f'title: "{a.title or ""}"')
            .replace('owner: ""', f'owner: "{name}"')
            .replace('created: ""', f'created: "{today}"')
            .replace('updated: ""', f'updated: "{today}"')
        )
        sha = _head_sha()
        if sha:
            if 'base: ""' in text:
                text = text.replace('base: ""', f'base: "{sha}"')
            else:
                text = text.replace('branch: ""', 'branch: ""\nbase: ""', 1)
                text = text.replace('base: ""', f'base: "{sha}"', 1)
        if a.subproject:
            text = text.replace('subproject: ""', f'subproject: "{a.subproject}"')
        dest.write_text(text)
        print(f"created {dest.relative_to(ROOT)}")
        return 0

    if a.task_cmd == "update":
        f = _find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        text = f.read_text()

        if a.status:
            gate_statuses = CFG.get("verify", {}).get("gate_statuses", ["READY_FOR_REVIEW"])
            if a.status in gate_statuses and not a.skip_verify:
                key = "full" if a.full else "fast"
                cmd = CFG.get("verify", {}).get(key, "make verify-fast")
                print(f"[gate] running {cmd} before setting status={a.status}...", file=sys.stderr)
                # shlex.split, no shell: cmd comes from harness.toml, a config
                # value, and must never reach a shell.
                r = subprocess.run(shlex.split(cmd), cwd=ROOT, text=True, capture_output=True)
                if r.returncode != 0:
                    print(f"[gate] verification failed (exit {r.returncode})", file=sys.stderr)
                    print(r.stdout[-2000:], file=sys.stderr)
                    print(r.stderr[-2000:], file=sys.stderr)
                    print(
                        "[gate] status NOT changed. Fix and retry, or pass "
                        "--skip-verify to override (not recommended).",
                        file=sys.stderr,
                    )
                    return 1
                print("[gate] verification passed", file=sys.stderr)
            text = re.sub(r"^status: .*$", f"status: {a.status}", text, flags=re.M)

        text = re.sub(r"^updated: .*$", f'updated: "{_today_utc()}"', text, flags=re.M)
        # Reopen: a task that was closed via `task done` lives in done/.
        # Any return to a working status moves it back to active/.
        if f.parent == _done_dir():
            _active_dir().mkdir(parents=True, exist_ok=True)
            reopened = _active_dir() / f.name
            f.replace(reopened)
            f = reopened
        f.write_text(text)
        print(f"updated {f.name}" + (f" -> status={a.status}" if a.status else ""))
        return 0

    if a.task_cmd == "done":
        f = _find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        text = f.read_text()
        m = re.search(r"^status: (.+)$", text, flags=re.M)
        current = m.group(1).strip() if m else ""
        if f.parent != _done_dir() and current != "READY_FOR_REVIEW":
            print(
                f"[error] task {a.id} is {current or 'unstatused'}, not READY_FOR_REVIEW.\n"
                "        Run `harness task update " + a.id + " --status READY_FOR_REVIEW` first",
                file=sys.stderr,
            )
            return 1
        if a.pr:
            text = re.sub(r"^- \*\*PR:\*\*.*$", f"- **PR:** {a.pr}", text, flags=re.M)
        text = re.sub(r"^status: .*$", "status: DONE", text, flags=re.M)
        text = re.sub(r"^updated: .*$", f'updated: "{_today_utc()}"', text, flags=re.M)
        if f.parent != _done_dir():
            _done_dir().mkdir(parents=True, exist_ok=True)
            dest = _done_dir() / f.name
            f.write_text(text)
            f.replace(dest)
            print(f"done {a.id} -> moved {dest.relative_to(ROOT)}")
        else:
            f.write_text(text)
            print(f"done {a.id} (already in done/)")
        return 0

    if a.task_cmd == "list":
        for f in sorted(_active_dir().glob("TASK-*.md")):
            print(f.name)
        return 0

    if a.task_cmd == "show":
        f = _find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        print(f.read_text())
        return 0
    return 0


# ---------- corpus ----------


def cmd_corpus(a) -> int:
    cdir = _p(CFG["paths"]["corpus"])
    if a.corpus_cmd == "list":
        if not cdir.exists():
            print("no corpus scenarios")
            return 0
        for f in sorted(cdir.glob("*.json")):
            try:
                s = json.loads(f.read_text())
            except Exception:
                continue
            print(f"- [{s.get('id', f.stem)}] {s.get('title', '')}")
        return 0
    if a.corpus_cmd == "show":
        for f in cdir.glob(f"*{a.id}*.json"):
            print(f.read_text())
            return 0
        return 1
    if a.corpus_cmd == "run":
        if not cdir.exists():
            print("no corpus scenarios")
            return 0
        passed = failed = 0
        for f in sorted(cdir.glob("*.json")):
            try:
                s = json.loads(f.read_text())
            except Exception:
                continue
            cmd = s.get("command")
            if not cmd:
                continue
            expected = s.get("expect_returncode", 0)
            # shlex.split, no shell: scenario commands are config, not shell text.
            r = subprocess.run(shlex.split(cmd), cwd=ROOT, text=True, capture_output=True)
            ok = r.returncode == expected
            print(f"[{'PASS' if ok else 'FAIL'}] {s.get('id', f.stem)}")
            if ok:
                passed += 1
            else:
                failed += 1
                print(f"       cmd: {cmd}")
                print(f"       expected rc {expected}, got {r.returncode}")
                if r.stderr:
                    print("       stderr: " + r.stderr.strip()[:300])
        print(f"\n{passed} passed, {failed} failed")
        return 0 if failed == 0 else 1
    return 0


# ---------- main ----------


def main() -> int:
    ap = argparse.ArgumentParser(prog="harness")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("capture")
    c.add_argument("--task", required=True)
    c.add_argument("--type", default="note", choices=["failure", "success", "lesson", "note"])
    c.add_argument("--domain", required=True)
    c.add_argument("--subproject")
    c.add_argument("--tags")
    c.add_argument("--summary", required=True)
    c.add_argument("--resolution")
    c.set_defaults(fn=cmd_capture)

    r = sub.add_parser("recall")
    r.add_argument("--domain")
    r.add_argument("--tags")
    r.add_argument("--limit", type=int, default=5)
    r.add_argument("--format", default="text", choices=["text", "json"])
    r.add_argument(
        "--for",
        dest="for_task",
        metavar="TASK-XXXXNNNN",
        help="record the recall in the task file's ## Recall section",
    )
    r.set_defaults(fn=cmd_recall)

    u = sub.add_parser("use")
    u.add_argument(
        "key",
        metavar="TASK-XXX@ISO-TIMESTAMP",
        help="candidate key from recall output or `promote list`",
    )
    u.set_defaults(fn=cmd_use)
    rs = sub.add_parser(
        "resolve",
        help="mark an inbox entry as handled (leaves recall and promotion pools)",
    )
    rs.add_argument("key", help="TASK-XXX@ISO-TIMESTAMP")
    rs.set_defaults(fn=cmd_resolve)

    d = sub.add_parser("digest")
    d.add_argument("--week", action="store_true")
    d.add_argument("--out")
    d.set_defaults(fn=cmd_digest)

    pr = sub.add_parser("promote")
    psp = pr.add_subparsers(dest="promote_cmd", required=True)
    psp.add_parser("list")
    pa = psp.add_parser("accept")
    pa.add_argument("key")
    pa.add_argument("--by", default="anon")
    pa.add_argument(
        "--refs", required=True, help="comma-separated source refs (e.g. docs/schema.md)"
    )
    pr.set_defaults(fn=cmd_promote)

    ru = sub.add_parser("rules")
    ru.add_argument("--show")
    ru.set_defaults(fn=cmd_rules)

    ck = sub.add_parser("check")
    ck.add_argument(
        "--task",
        metavar="TASK-XXXXNNNN",
        help="precise mode: diff since the task base commit, "
        "recall records must be in that task file",
    )
    ck.add_argument(
        "--fail-on-seam",
        action="store_true",
        help="exit 1 if a touched seam domain has no recall record and no passing rule sensor",
    )
    ck.set_defaults(fn=cmd_check)

    sb = sub.add_parser(
        "scrub",
        help="scan tracked files for personal identifiers; default gate before a public branch",
    )
    sb.set_defaults(fn=cmd_scrub)

    t = sub.add_parser("task")
    tsp = t.add_subparsers(dest="task_cmd", required=True)
    tn = tsp.add_parser("new")
    tn.add_argument("--id", help="override the derived TASK-<initials><NNNN> id")
    tn.add_argument("--title")
    tn.add_argument("--subproject")
    tu = tsp.add_parser("update")
    tu.add_argument("id")
    tu.add_argument(
        "--status",
        choices=["NOT_STARTED", "IN_PROGRESS", "BLOCKED", "READY_FOR_REVIEW"],
    )
    tu.add_argument("--skip-verify", action="store_true")
    tu.add_argument(
        "--full",
        action="store_true",
        help="run verify.full (make verify-full) in the gate instead of verify.fast",
    )
    tsp.add_parser("list")
    ts = tsp.add_parser("show")
    ts.add_argument("id")
    td = tsp.add_parser(
        "done", help="close the task at PR creation (moves it to done/, sets status DONE)"
    )
    td.add_argument("id")
    td.add_argument("--pr", help="PR URL to record in Terminal Status")
    td.set_defaults(task_cmd="done")
    t.set_defaults(fn=cmd_task)

    co = sub.add_parser("corpus")
    cosp = co.add_subparsers(dest="corpus_cmd", required=True)
    cosp.add_parser("list")
    cos = cosp.add_parser("show")
    cos.add_argument("id")
    cosp.add_parser("run")
    co.set_defaults(fn=cmd_corpus)

    a = ap.parse_args()
    return a.fn(a) or 0


if __name__ == "__main__":
    sys.exit(main())
