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
import uuid
from functools import cached_property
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
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** (what you assumed, and the interpretations you
  saw; say why you chose this one)
- **Questions asked:** (the questions you put to the owner and the answers you
  got; write "none needed — one reasonable approach" when the ask was specific)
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


def _instant(ts: str) -> float:
    try:
        parsed = datetime.datetime.fromisoformat(ts)
        return parsed.replace(tzinfo=parsed.tzinfo or UTC).timestamp()
    except ValueError:
        return float("-inf")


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


class _InboxSnapshot:
    """One command's inbox, identity index, and derived details; never shared globally."""

    def __init__(self):
        self.entries = _iter_inbox()
        self.index: dict[str, list[dict]] = {}
        self.groups: dict[str, list[dict]] = {}
        self.warned: set[str] = set()
        for entry in self.entries:
            for key in (entry["id"], f"{entry.get('task')}@{entry.get('ts')}"):
                self.index.setdefault(key, []).append(entry)
            if entry.get("type") in ("lesson", "failure", "success"):
                if not _is_candidate(entry):
                    print(f"[warn] skipping capture {entry['id']}: blank summary", file=sys.stderr)
                    continue
                self.groups.setdefault(_issue_key(entry), []).append(entry)

    @cached_property
    def rules(self) -> dict[str, dict]:
        rules = {}
        for path in sorted(_p(CFG["paths"]["rules"]).glob("RULE-*.json")):
            try:
                rule = json.loads(path.read_text())
                rules[rule.get("id", path.stem)] = rule
            except (ValueError, OSError):
                continue
        return rules

    @cached_property
    def promoted_data(self) -> dict:
        return _promoted_data()

    @cached_property
    def promoted(self) -> set[str]:
        return _load_promoted(self)

    @cached_property
    def resolved(self) -> set[str]:
        return _resolved_keys(self)

    @cached_property
    def stats(self) -> dict[str, dict]:
        return _occurrence_stats(self.entries)

    @cached_property
    def usage(self) -> dict[str, dict]:
        return _usage_stats(self)

    @cached_property
    def details(self) -> dict[str, dict]:
        return {
            key: {"stats": self.stats[key], "usage": _group_usage(group, self.usage)}
            for key, group in self.groups.items()
        }


def _select_capture(key: str, snapshot: _InboxSnapshot, *, warn: bool = True) -> dict | None:
    matches = snapshot.index.get(key, [])
    if len(matches) == 1:
        return matches[0]
    if warn and key not in snapshot.warned:
        snapshot.warned.add(key)
        reason = (
            "ambiguous capture alias; use a stable capture ID" if matches else "no inbox capture"
        )
        print(f"[warn] {reason}: {key}", file=sys.stderr)
    return None


def _promoted_data() -> dict:
    p = _p(CFG["paths"]["promoted"])
    if not p.exists():
        return {"promoted": []}
    try:
        data = json.loads(p.read_text())
        if not isinstance(data, dict) or not isinstance(data.get("promoted"), list):
            raise ValueError("expected promoted list")
        if not all(isinstance(e, dict) for e in data["promoted"]):
            raise ValueError("expected marker objects")
        return data
    except (ValueError, OSError) as err:
        raise ValueError(f"cannot read promoted store {p}: {err}") from err


def _load_promoted(snapshot: _InboxSnapshot) -> set[str]:
    ids: set[str] = set()
    for marker in snapshot.promoted_data["promoted"]:
        if marker.get("id"):
            ids.add(marker["id"])
            continue
        alias = f"{marker.get('task', '')}@{marker.get('ts', '')}"
        matches = snapshot.index.get(alias, [])
        if len(matches) > 1:
            evidence = snapshot.rules.get(marker.get("rule"), {}).get("evidence", [])
            matches = [
                e
                for e in matches
                if any(
                    all(e.get(k) == item.get(k) for k in ("task", "ts", "summary"))
                    for item in evidence
                )
            ]
        if len(matches) == 1:
            ids.add(matches[0]["id"])
        else:
            print(f"[warn] cannot resolve historical promoted marker: {marker}", file=sys.stderr)
    return ids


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
        for line_number, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            relative = str(f.relative_to(ROOT))
            canonical = json.dumps(e, sort_keys=True, separators=(",", ":"))
            e.setdefault(
                "id",
                str(
                    uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        f"{relative}:{line_number}:{canonical}",
                    )
                ),
            )
            e["_file"] = relative
            entries.append(e)
    return entries


# ---------- capture ----------


def cmd_capture(a) -> int:
    if not a.summary.strip():
        print("[error] summary must not be blank", file=sys.stderr)
        return 2
    inbox = _p(CFG["paths"]["inbox"])
    inbox.mkdir(parents=True, exist_ok=True)
    entry = {
        "id": str(uuid.uuid4()),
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
    print(f"captured {entry['id']} -> {path.relative_to(ROOT)}")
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
    snapshot = _InboxSnapshot()
    rules = [r for r in snapshot.rules.values() if r.get("status") != "deprecated"]
    lifetime = snapshot.stats
    usage = snapshot.usage
    window = int(CFG.get("recall_window_days", 30))
    for e in _candidates(snapshot, window):
        rules.append(
            {
                "id": "INBOX",
                "domain": e.get("domain"),
                "tags": e.get("tags", []),
                "rule": e.get("summary"),
                "status": "candidate",
                "task": e.get("task", ""),
                "_ts": e.get("ts", ""),
                "capture_id": e["id"],
                "resolution": e.get("resolution", ""),
                "lifetime": lifetime.get(_issue_key(e), {}),
                **usage.get(e["id"], {"uses": 0, "recalls": 0}),
            }
        )

    if domain:
        rules = [r for r in rules if r.get("domain") == domain]

    rules.sort(
        key=lambda r: (_score(r, domain, tags), _instant(r.get("_ts", "")), r.get("id", "")),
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
                st = r["lifetime"]
                print(
                    f"    {r['capture_id']} | resolution: {r['resolution']} | "
                    f"{r['uses']} uses / {r['recalls']} recalls | "
                    f"{st['occurrences']} lifetime occurrences / "
                    f"{len(st['sessions'])} distinct tasks"
                )
                print(f"    was this handy?  harness use {r['capture_id']}")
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
    window = _view_window(a)
    snapshot = _InboxSnapshot()
    candidates = _ranked_candidates(snapshot, window)
    stats = snapshot.stats
    unique: dict[str, dict] = {}
    for e in candidates:
        unique.setdefault(_issue_key(e), e)
    by_domain: dict[str, list[dict]] = {}
    recurring = []
    for key, e in unique.items():
        if stats[key]["occurrences"] > 1:
            recurring.append(e)
        else:
            by_domain.setdefault(e.get("domain", "general"), []).append(e)
    title = "all history" if window is None else f"last {window} days"
    lines = [
        f"# Harness digest — {title}",
        "",
        f"{len(candidates)} lesson/failure/success captures; {len(unique)} issues",
        "",
        "## Volume by domain",
        "",
        "| domain | captures |",
        "|---|---:|",
    ]
    domains = sorted({e.get("domain", "general") for e in candidates})
    for domain in domains:
        lines.append(
            f"| {domain} | {sum(e.get('domain', 'general') == domain for e in candidates)} |"
        )
    lines += ["", "## Recurring (\u00d7N > 1)", ""]
    lines += [_candidate_line(e, snapshot) for e in recurring] or ["(none this window)"]
    recall_window = int(CFG.get("recall_window_days", 30))
    cutoff = (
        datetime.datetime.now(UTC).date() - datetime.timedelta(days=recall_window - 7)
    ).isoformat()
    expiring = [e for e in _candidates(snapshot, recall_window) if _date(e.get("ts")) <= cutoff]
    lines += [
        "",
        "## Expiring soon",
        "",
        f"Aging out of the {recall_window}-day recall window within 7 days.",
    ]
    # Keep the main candidate pool window-exact; expiry is a separate advisory.
    lines += [_candidate_line(e, snapshot) for e in expiring if _issue_key(e) not in unique] or [
        "(none this window)"
    ]
    lines += ["", "## Unpromoted candidates by domain", ""]
    for domain, entries in sorted(by_domain.items()):
        lines += [f"### {domain} ({len(entries)} captures)", ""]
        lines += [_candidate_line(e, snapshot) for e in entries]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    dest = None
    if a.out:
        dest = _p(a.out)
    elif a.week:
        now = datetime.datetime.now(UTC).isocalendar()
        dest = _p(CFG["paths"]["digests"]) / f"{now.year}-W{now.week:02d}.md"
    if dest:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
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


def _resolved_keys(snapshot: _InboxSnapshot) -> set[str]:
    path = _p(CFG["paths"]["stats"]) / "resolved.jsonl"
    ids = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                match = _select_capture(json.loads(line)["key"], snapshot)
                if match:
                    ids.add(match["id"])
            except (ValueError, KeyError):
                continue
    return ids


def _candidates(snapshot: _InboxSnapshot, window_days: int | None = None) -> list[dict]:
    excluded = snapshot.promoted | snapshot.resolved
    cutoff = None
    if window_days is not None:
        cutoff = (
            datetime.datetime.now(UTC).date() - datetime.timedelta(days=window_days)
        ).isoformat()
    return [
        e
        for e in snapshot.entries
        if _is_candidate(e)
        and e["id"] not in excluded
        and (cutoff is None or Path(e["_file"]).stem >= cutoff)
    ]


def _is_candidate(e: dict) -> bool:
    summary = e.get("summary")
    return (
        e.get("type") in ("lesson", "failure", "success")
        and isinstance(summary, str)
        and bool(summary.strip())
    )


def _issue_key(e: dict) -> str:
    """Namespaced count key for a capture.

    Convention: known issues carry a stable `issue:<slug>` tag. Captures of the
    same issue then count as one (xN) regardless of wording. Without the tag,
    the exact summary text is the key.
    """
    for t in e.get("tags") or []:
        if t.startswith("issue:"):
            return f"tag:{t}"
    return f"summary:{e.get('summary') or ''}"


def _occurrence_stats(entries: list[dict]) -> dict[str, dict]:
    """Occurrence stats per issue key over the whole inbox (unpromoted and promoted).

    A key that recurred across tasks is a higher-impact promotion candidate;
    `promote list`, `digest` and `promote accept` all read the same stats so the
    human and the stored rule evidence cannot disagree.
    """
    stats: dict[str, dict] = {}
    for e in entries:
        if not _is_candidate(e):
            continue
        k = _issue_key(e)
        st = stats.setdefault(
            k, {"occurrences": 0, "sessions": [], "first_seen": None, "last_seen": None}
        )
        st["occurrences"] += 1
        task = e.get("task")
        if task and task not in st["sessions"]:
            st["sessions"].append(task)
        t = e.get("ts")
        if t:
            if st["first_seen"] is None or _instant(t) < _instant(st["first_seen"]):
                st["first_seen"] = t
            if st["last_seen"] is None or _instant(t) > _instant(st["last_seen"]):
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


def _usage_stats(snapshot: _InboxSnapshot) -> dict[str, dict]:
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
            match = _select_capture(key, snapshot)
            if not match:
                continue
            st = stats.setdefault(match["id"], {"recalls": 0, "uses": 0})
            st["recalls" if is_recall else "uses"] += 1
    return stats


def _recall_imprint(rules: list[dict]) -> None:
    """Log the inbox candidates this recall returned, so exposure counts."""
    keys = [
        r["capture_id"] for r in rules if r.get("id") == "INBOX" and r.get("task") and r.get("_ts")
    ]
    if keys:
        _record_usage({"ts": _now_iso(), "kind": "recall", "keys": keys})


def cmd_use(a) -> int:
    snapshot = _InboxSnapshot()
    match = _select_capture(a.key, snapshot)
    if not match:
        return 1
    key = match["id"]
    _record_usage({"ts": _now_iso(), "kind": "use", "key": key})
    total = snapshot.usage.get(key, {}).get("uses", 0)
    print(f"usage recorded for {key} ({total} uses total)")
    return 0


def cmd_resolve(a) -> int:
    snapshot = _InboxSnapshot()
    match = _select_capture(a.key, snapshot)
    if not match:
        return 1
    key = match["id"]
    path = _p(CFG["paths"]["stats"]) / "resolved.jsonl"
    if key not in snapshot.resolved:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("a") as f:
                f.write(json.dumps({"ts": _now_iso(), "key": key}) + "\n")
        except OSError as err:
            print(f"[error] {err}", file=sys.stderr)
            return 1
    print(f"resolved {key} — excluded from recall and promotion")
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


def _view_window(a) -> int | None:
    if getattr(a, "all", False):
        return None
    days = getattr(a, "days", None)
    if days is None:
        days = int(CFG.get("digest", {}).get("window_days", 7))
    if days < 0:
        raise ValueError("--days must be nonnegative")
    return days


def _group_usage(entries: list[dict], usage: dict) -> dict:
    return {
        kind: sum(usage.get(e["id"], {}).get(kind, 0) for e in entries)
        for kind in ("uses", "recalls")
    }


def _ranked_candidates(snapshot: _InboxSnapshot, window: int | None) -> list[dict]:
    details = snapshot.details

    def rank(e):
        detail = details[_issue_key(e)]
        st = detail["stats"]
        return (
            detail["usage"]["uses"],
            len(st["sessions"]),
            st["occurrences"],
            _instant(e.get("ts", "")),
        )

    return sorted(_candidates(snapshot, window), key=rank, reverse=True)


def _candidate_line(e: dict, snapshot: _InboxSnapshot) -> str:
    detail = snapshot.details[_issue_key(e)]
    st, u = detail["stats"], detail["usage"]
    return (
        f"- {e['id']}  [{e.get('domain')}]  \u00d7{st['occurrences']} lifetime occurrences / "
        f"{len(st['sessions'])} distinct tasks  {u['recalls']} recalls  {u['uses']} uses  "
        f"{e.get('summary')} | resolution: {e.get('resolution', '')}"
    )


def _editorial(rule: dict, a) -> dict:
    result = dict(rule)
    if a.by is not None:
        result["added_by"] = a.by
    for field in ("rule", "rationale", "domain", "subproject"):
        value = getattr(a, field, None)
        if value is not None:
            result[field] = value
    if a.tags is not None:
        result["tags"] = [t.strip() for t in a.tags.split(",") if t.strip()]
    if a.refs is not None:
        result["source_refs"] = [r.strip() for r in a.refs.split(",") if r.strip()]
    domains = CFG.get("domains", {}).get("values", [])
    if domains and result.get("domain") not in domains:
        raise ValueError(f"invalid domain: {result.get('domain')}")
    if not result.get("source_refs"):
        raise ValueError("nonempty --refs required")
    for ref in result["source_refs"]:
        if ref.startswith(("https://", "http://")):
            continue
        path = (ROOT / ref.split("#", 1)[0]).resolve()
        if not path.is_relative_to(ROOT.resolve()) or not path.exists():
            raise ValueError(f"invalid local source ref: {ref}")
    if not result.get("rule", "").strip():
        raise ValueError("nonempty --rule required")
    return result


def cmd_promote(a) -> int:
    if a.promote_cmd == "list":
        snapshot = _InboxSnapshot()
        for e in _ranked_candidates(snapshot, _view_window(a)):
            print(_candidate_line(e, snapshot))
        return 0
    if a.promote_cmd == "amend":
        matches = []
        for path in _p(CFG["paths"]["rules"]).glob("RULE-*.json"):
            rule = json.loads(path.read_text())
            if rule.get("id") == a.key:
                matches.append((path, rule))
        if len(matches) != 1:
            raise ValueError(f"expected one existing rule for {a.key}")
        out, old = matches[0]
        rule = _editorial(old, a)
        rule["amended"] = _today_utc()
        rule["amended_by"] = _promoter(a, "promote amend")
        if a.dry_run:
            print(json.dumps(rule, indent=2))
        else:
            out.write_text(json.dumps(rule, indent=2))
            print(f"amended {out.relative_to(ROOT)}")
        return 0
    snapshot = _InboxSnapshot()
    match = _select_capture(a.key, snapshot)
    if not match:
        return 1
    promoted = snapshot.promoted
    if match["id"] in promoted:
        print(f"already promoted {match['id']}")
        return 0
    if match["id"] not in {e["id"] for e in _candidates(snapshot)}:
        raise ValueError("no unpromoted candidate")
    # Lifetime evidence includes resolved captures, but existing promotions belong
    # to their original rule. Do not manufacture a duplicate sibling rule.
    group = snapshot.groups[_issue_key(match)]
    prior = promoted & {e["id"] for e in group}
    if prior:
        raise ValueError(
            "issue group already partly promoted; amend the existing rule instead "
            f"(promoted captures: {', '.join(sorted(prior))})"
        )
    sessions = sorted({e["task"] for e in group})
    rid = _next_rule_id()
    rule = _editorial(
        {
            "id": rid,
            "domain": match.get("domain"),
            "subproject": match.get("subproject", ""),
            "tags": match.get("tags", []),
            "rule": match.get("summary", ""),
            "rationale": match.get("resolution", ""),
            "status": "active",
            "supersedes": None,
            "promotion_evidence": {
                "occurrences": len(group),
                "sessions": sessions,
                "first_seen": min((e["ts"] for e in group), key=_instant),
                "last_seen": max((e["ts"] for e in group), key=_instant),
                "independent_sources": len(sessions) >= 2,
                **snapshot.details[_issue_key(match)]["usage"],
            },
            "evidence": [{k: v for k, v in e.items() if not k.startswith("_")} for e in group],
            "added": _today_utc(),
            "added_by": _promoter(a, "promote accept"),
        },
        a,
    )
    errors = _validate_rule(rule)
    if errors:
        raise ValueError("; ".join(errors))
    if a.dry_run:
        print(json.dumps(rule, indent=2))
        return 0
    data = snapshot.promoted_data
    data["promoted"].extend(
        {"id": e["id"], "task": e["task"], "ts": e["ts"], "rule": rid, "promoted_at": _now_iso()}
        for e in group
        if e["id"] not in promoted
    )
    rdir = _p(CFG["paths"]["rules"])
    rdir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9-]", "", "-".join(rule["rule"].lower().split()[:5])) or "rule"
    out = rdir / f"{rid}-{slug}.json"
    out.write_text(json.dumps(rule, indent=2))
    marker = _p(CFG["paths"]["promoted"])
    temporary = marker.with_name(f"{marker.name}.{uuid.uuid4()}.tmp")
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(data, indent=2))
        temporary.replace(marker)
    except OSError:
        out.unlink()
        raise
    finally:
        temporary.unlink(missing_ok=True)
    print(f"wrote {out.relative_to(ROOT)}")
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


# The five rules in AGENTS.md "Before you start" each own a field here, plus the
# two ambition fields that follow from `.agents/skills/be-ambitious/SKILL.md`.
# A field still holding its `<...>` hint is a frame nobody made: the task can obey
# the seam gate while the work itself is still a request.
_DEFINITION_FIELDS = (
    "Assumptions and readings",
    "Questions asked",
    "Beyond the ask",
    "Raw material",
    "Method and tools",
    "Independent proof",
    "Rewritten ask",
)
# A status at which a task claims to have been framed. NOT_STARTED is exempt: a
# task is created before its owner answers, and the placeholders are honest then.
_FRAMED_STATUSES = ("IN_PROGRESS", "READY_FOR_REVIEW", "BLOCKED")


# Tasks framed before 2026-11-08 were written before the framing fields existed.
# `check` warns about them; `task update` requires the full set, because claiming a
# status is an act taken today.
_FRAMING_SINCE = "2026-11-08"


def _definition_problems(text: str) -> list[str]:
    """Definition fields left unanswered, as short phrases."""
    return list(_framing_of(text)[1])


def _framing_of(text: str) -> tuple[str, tuple[str, ...]]:
    """(created date, unanswered fields) for one task file.

    A tuple, not a dataclass: `harness.py` is also loaded as a bare module by the
    tests, and `@dataclass(slots=True)` needs a real `sys.modules` entry.
    """
    created = re.search(r'^created:\s*"?([0-9-]+)', text, re.M)
    when = created.group(1) if created else ""
    section = re.search(r"^## Definition\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not section:
        return when, ("no ## Definition section",)
    body = section.group(1)
    problems: list[str] = []
    for field in _DEFINITION_FIELDS:
        found = re.search(
            rf"^- \*\*{re.escape(field)}:\*\*(.*?)(?=^- \*\*|\Z)", body, re.S | re.M
        )
        if not found:
            problems.append(f"missing {field}")
            continue
        value = " ".join(found.group(1).split())
        # The template hints are angle-bracket prose or a parenthesised question.
        if not value or value.startswith(("<", "(")) or "<what " in value or "<the " in value:
            problems.append(f"unfilled {field}")
    return when, tuple(problems)


def _task_status(text: str) -> str:
    found = re.search(r"^status:\s*(\S+)", text, re.M)
    return found.group(1) if found else ""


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

    # The Definition gate is a whole-repo question, the one `make verify-docs`
    # asks. A per-task check stays a seam question, so a probe can ask "does this
    # diff touch a seam" without first writing an essay. A NOT_STARTED task is
    # exempt: it exists before its owner has answered anything.
    if not a.task:
        stale: list[tuple[str, list[str]]] = []
        unframed: list[tuple[str, list[str]]] = []
        for tf in record_scope:
            text = tf.read_text()
            if _task_status(text) not in _FRAMED_STATUSES:
                continue
            created, problems = _framing_of(text)
            if not problems:
                continue
            bucket = stale if created and created < _FRAMING_SINCE else unframed
            bucket.append((tf.name, list(problems)))
        if stale:
            # A rule that ratchets does not re-judge the work written before it.
            for name, problems in stale:
                print(
                    f"[warn] {name}: Definition predates the rule — " + ", ".join(problems),
                    file=sys.stderr,
                )
        if unframed:
            for name, problems in unframed:
                print(
                    f"[error] {name}: Definition not answered — " + ", ".join(problems),
                    file=sys.stderr,
                )
            print(
                "[error] read .agents/skills/be-ambitious/SKILL.md and answer every field",
                file=sys.stderr,
            )
            return 1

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
            with path.open("rb") as fh:
                head = fh.read(8000)
            if b"\x00" in head:
                continue  # binary artifact (a screenshot, a fixture): bytes are not prose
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


def _promoter(a, action: str) -> str:
    """The person a promotion is attributed to, or a legible error.

    CI runners have no git identity, so falling back to it silently wrote an
    empty `added_by` and left validation to complain about a missing field. Say
    what to do instead.
    """

    who = a.by or _git_identity()[0]
    if not who:
        raise ValueError(
            f"{action} needs an author: pass --by NAME, or set git config user.name. "
            "Promotion records who accepted the rule."
        )
    return who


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
        # The rule lives in AGENTS.md, the task template and here. The template is
        # the one that travels with the work; this line is the nudge at the moment
        # the frame is made, and it names the order so nothing is guessed.
        print(
            "next:\n"
            "  1. read .agents/skills/be-ambitious/SKILL.md, then fill ## Definition\n"
            f"  2. harness recall --domain <d> --for {tid}\n"
            f"  3. harness task update {tid} --status IN_PROGRESS"
        )
        return 0

    if a.task_cmd == "update":
        f = _find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        text = f.read_text()

        if a.status:
            gate_statuses = CFG.get("verify", {}).get("gate_statuses", ["READY_FOR_REVIEW"])
            if a.status in gate_statuses:
                # Refuse before the gate command runs: a task that claims review
                # with an unanswered Definition is a request wearing a status.
                problems = _definition_problems(text)
                if problems:
                    print(
                        "[error] Definition not answered — " + ", ".join(problems),
                        file=sys.stderr,
                    )
                    print(
                        "        read .agents/skills/be-ambitious/SKILL.md and answer every"
                        " field; status NOT changed",
                        file=sys.stderr,
                    )
                    return 1
                # An open question is a decision that is missing, not a detail: asking is
                # part of the job, and gating with one open is the manager deciding by default.
                open_questions = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "questions.py"), "--quiet"],
                    capture_output=True,
                    text=True,
                    cwd=ROOT,
                )
                if open_questions.returncode != 0:
                    print(
                        "[error] a question is still open — status NOT changed\n"
                        "        run `make questions` to see it, and answer it in\n"
                        "        harness-local/answers.md before gating.",
                        file=sys.stderr,
                    )
                    return 1
            if a.status in gate_statuses and not a.skip_verify:
                key = "docs" if a.docs_only else "full" if a.full else "fast"
                cmd = CFG.get("verify", {}).get(key, "" if a.docs_only else "make verify-fast")
                if not isinstance(cmd, str) or not cmd.strip():
                    print(
                        f"[gate] verify.{key} is missing or empty; status NOT changed",
                        file=sys.stderr,
                    )
                    return 1
                print(
                    f"[gate] {key}: running {cmd} before setting status={a.status}...",
                    file=sys.stderr,
                )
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
        metavar="CAPTURE_ID",
        help="stable capture ID; TASK@timestamp is accepted only when unique in the whole inbox",
    )
    u.set_defaults(fn=cmd_use)
    rs = sub.add_parser(
        "resolve",
        help="mark an inbox entry as handled (leaves recall and promotion pools)",
    )
    rs.add_argument("key", help="stable capture ID, or an unambiguous TASK@timestamp alias")
    rs.set_defaults(fn=cmd_resolve)

    d = sub.add_parser("digest")
    d.add_argument("--week", action="store_true")
    d.add_argument("--out")
    dw = d.add_mutually_exclusive_group()
    dw.add_argument("--days", type=int)
    dw.add_argument("--all", action="store_true")
    d.set_defaults(fn=cmd_digest)

    pr = sub.add_parser("promote")
    psp = pr.add_subparsers(dest="promote_cmd", required=True)
    pl = psp.add_parser("list")
    window = pl.add_mutually_exclusive_group()
    window.add_argument("--days", type=int)
    window.add_argument("--all", action="store_true")
    pa = psp.add_parser("accept")
    pa.add_argument("key")
    pa.add_argument("--by", help="author; defaults to git user.name")
    pa.add_argument(
        "--refs", required=True, help="comma-separated source refs (e.g. docs/schema.md)"
    )
    am = psp.add_parser("amend")
    am.add_argument("key", help="existing RULE-NNN ID")
    am.add_argument("--refs")
    am.add_argument("--by", help="correct added_by; also records amended_by")
    for editor in (pa, am):
        for flag in ("rule", "rationale", "domain", "tags", "subproject"):
            editor.add_argument(f"--{flag}")
        editor.add_argument("--dry-run", action="store_true")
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
    level = tu.add_mutually_exclusive_group()
    level.add_argument(
        "--full",
        action="store_true",
        help="run verify.full (make verify-full) in the gate instead of verify.fast",
    )
    level.add_argument(
        "--docs-only", action="store_true", help="run verify.docs for a docs-only task"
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
    try:
        return a.fn(a) or 0
    except (ValueError, OSError) as err:
        print(f"[error] {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
