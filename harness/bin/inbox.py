"""The ledger: the capture inbox, the rules, the promoted markers, the usage log.

One snapshot per command, so a command reads each file once, and the human and the
stored rule evidence cannot disagree about what a capture is worth.
"""

from __future__ import annotations

import datetime
import json
import sys
import uuid
from functools import cached_property
from pathlib import Path

import clock
import env


class InboxSnapshot:
    """One command's inbox, identity index, and derived details; never shared globally."""

    def __init__(self):
        self.entries = iter_inbox()
        self.index: dict[str, list[dict]] = {}
        self.groups: dict[str, list[dict]] = {}
        self.warned: set[str] = set()
        for entry in self.entries:
            for key in (entry["id"], f"{entry.get('task')}@{entry.get('ts')}"):
                self.index.setdefault(key, []).append(entry)
            if entry.get("type") in ("lesson", "failure", "success"):
                if not is_candidate(entry):
                    print(f"[warn] skipping capture {entry['id']}: blank summary", file=sys.stderr)
                    continue
                self.groups.setdefault(issue_key(entry), []).append(entry)

    @cached_property
    def rules(self) -> dict[str, dict]:
        rules = {}
        for path in sorted(env.paths("rules").glob("RULE-*.json")):
            try:
                rule = json.loads(path.read_text())
                rules[rule.get("id", path.stem)] = rule
            except (ValueError, OSError):
                continue
        return rules

    @cached_property
    def promoted_data(self) -> dict:
        return promoted_data()

    @cached_property
    def promoted(self) -> set[str]:
        return load_promoted(self)

    @cached_property
    def resolved(self) -> set[str]:
        return resolved_keys(self)

    @cached_property
    def stats(self) -> dict[str, dict]:
        return occurrence_stats(self.entries)

    @cached_property
    def usage(self) -> dict[str, dict]:
        return usage_stats(self)

    @cached_property
    def details(self) -> dict[str, dict]:
        return {
            key: {"stats": self.stats[key], "usage": group_usage(group, self.usage)}
            for key, group in self.groups.items()
        }


def select_capture(key: str, snapshot: InboxSnapshot, *, warn: bool = True) -> dict | None:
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


def promoted_data() -> dict:
    p = env.paths("promoted")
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


def load_promoted(snapshot: InboxSnapshot) -> set[str]:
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


def iter_inbox(window_days: int | None = None) -> list[dict]:
    inbox = env.paths("inbox")
    if not inbox.exists():
        return []
    cutoff = None
    if window_days is not None:
        cutoff = clock.days_ago(window_days)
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
            relative = str(f.relative_to(env.ROOT))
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


def resolved_keys(snapshot: InboxSnapshot) -> set[str]:
    path = env.paths("stats") / "resolved.jsonl"
    ids = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                match = select_capture(json.loads(line)["key"], snapshot)
                if match:
                    ids.add(match["id"])
            except (ValueError, KeyError):
                continue
    return ids


def candidates(snapshot: InboxSnapshot, window_days: int | None = None) -> list[dict]:
    excluded = snapshot.promoted | snapshot.resolved
    cutoff = None
    if window_days is not None:
        cutoff = clock.days_ago(window_days).isoformat()
    return [
        e
        for e in snapshot.entries
        if is_candidate(e)
        and e["id"] not in excluded
        and (cutoff is None or Path(e["_file"]).stem >= cutoff)
    ]


def is_candidate(e: dict) -> bool:
    summary = e.get("summary")
    return (
        e.get("type") in ("lesson", "failure", "success")
        and isinstance(summary, str)
        and bool(summary.strip())
    )


def issue_key(e: dict) -> str:
    """Namespaced count key for a capture.

    Convention: known issues carry a stable `issue:<slug>` tag. Captures of the
    same issue then count as one (xN) regardless of wording. Without the tag,
    the exact summary text is the key.
    """
    for t in e.get("tags") or []:
        if t.startswith("issue:"):
            return f"tag:{t}"
    return f"summary:{e.get('summary') or ''}"


def occurrence_stats(entries: list[dict]) -> dict[str, dict]:
    """Occurrence stats per issue key over the whole inbox (unpromoted and promoted).

    A key that recurred across tasks is a higher-impact promotion candidate;
    `promote list`, `digest` and `promote accept` all read the same stats so the
    human and the stored rule evidence cannot disagree.
    """
    stats: dict[str, dict] = {}
    for e in entries:
        if not is_candidate(e):
            continue
        k = issue_key(e)
        st = stats.setdefault(
            k, {"occurrences": 0, "sessions": [], "first_seen": None, "last_seen": None}
        )
        st["occurrences"] += 1
        task = e.get("task")
        if task and task not in st["sessions"]:
            st["sessions"].append(task)
        t = e.get("ts")
        if t:
            if st["first_seen"] is None or clock.instant(t) < clock.instant(st["first_seen"]):
                st["first_seen"] = t
            if st["last_seen"] is None or clock.instant(t) > clock.instant(st["last_seen"]):
                st["last_seen"] = t
    return stats


def usage_path() -> Path:
    return env.paths("stats") / "usage.jsonl"


def record_usage(event: dict) -> None:
    p = usage_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
    except OSError as err:
        # Usage logging is advisory: recall and use must never fail because
        # the local stats file cannot be written.
        print(f"[warn] cannot write usage log {p}: {err}", file=sys.stderr)


def usage_stats(snapshot: InboxSnapshot) -> dict[str, dict]:
    """Usage per candidate key (TASK-XXX@ISO-TIMESTAMP): recall impressions
    and explicit uses. Reads the local usage log; a missing file is zero
    usage, not an error."""
    stats: dict[str, dict] = {}
    p = usage_path()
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
            match = select_capture(key, snapshot)
            if not match:
                continue
            st = stats.setdefault(match["id"], {"recalls": 0, "uses": 0})
            st["recalls" if is_recall else "uses"] += 1
    return stats


def recall_imprint(rules: list[dict]) -> None:
    """Log the inbox candidates this recall returned, so exposure counts."""
    keys = [
        r["capture_id"] for r in rules if r.get("id") == "INBOX" and r.get("task") and r.get("_ts")
    ]
    if keys:
        record_usage({"ts": clock.now_iso(), "kind": "recall", "keys": keys})


def view_window(a) -> int | None:
    if getattr(a, "all", False):
        return None
    days = getattr(a, "days", None)
    if days is None:
        days = int(env.CFG.get("digest", {}).get("window_days", 7))
    if days < 0:
        raise ValueError("--days must be nonnegative")
    return days


def group_usage(entries: list[dict], usage: dict) -> dict:
    return {
        kind: sum(usage.get(e["id"], {}).get(kind, 0) for e in entries)
        for kind in ("uses", "recalls")
    }


def ranked_candidates(snapshot: InboxSnapshot, window: int | None) -> list[dict]:
    details = snapshot.details

    def rank(e):
        detail = details[issue_key(e)]
        st = detail["stats"]
        return (
            detail["usage"]["uses"],
            len(st["sessions"]),
            st["occurrences"],
            clock.instant(e.get("ts", "")),
        )

    return sorted(candidates(snapshot, window), key=rank, reverse=True)


def candidate_line(e: dict, snapshot: InboxSnapshot) -> str:
    detail = snapshot.details[issue_key(e)]
    st, u = detail["stats"], detail["usage"]
    return (
        f"- {e['id']}  [{e.get('domain')}]  \u00d7{st['occurrences']} lifetime occurrences / "
        f"{len(st['sessions'])} distinct tasks  {u['recalls']} recalls  {u['uses']} uses  "
        f"{e.get('summary')} | resolution: {e.get('resolution', '')}"
    )
