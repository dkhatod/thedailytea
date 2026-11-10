"""`recall`: the rules and unpromoted captures that answer a domain and some tags."""

from __future__ import annotations

import json
import sys

import clock
import env
import words
from inbox import (
    InboxSnapshot,
    candidates,
    issue_key,
    recall_imprint,
)
from tasks import find_task, record_recall


def score(rule: dict, domain: str | None, tags: list[str]) -> int:
    score = 0
    if domain and rule.get("domain") == domain:
        score += 3
    score += 2 * len(set(rule.get("tags", [])) & set(tags))
    if rule.get("status", "active") == "active":
        score += 1
    return score


def cmd_recall(a) -> int:
    domain = a.domain
    message = env.domain_error(domain)
    if message:
        print(message, file=sys.stderr)
        return 2
    tags = words.csv(a.tags)
    snapshot = InboxSnapshot()
    rules = [r for r in snapshot.rules.values() if r.get("status") != "deprecated"]
    lifetime = snapshot.stats
    usage = snapshot.usage
    window = env.recall_window_days()
    for e in candidates(snapshot, window):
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
                "lifetime": lifetime.get(issue_key(e), {}),
                **usage.get(e["id"], {"uses": 0, "recalls": 0}),
            }
        )

    if domain:
        rules = [r for r in rules if r.get("domain") == domain]

    rules.sort(
        key=lambda r: (score(r, domain, tags), clock.instant(r.get("_ts", "")), r.get("id", "")),
        reverse=True,
    )
    rules = rules[: a.limit]

    recall_imprint(rules)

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
        f = find_task(a.for_task)
        if not f:
            print(f"[error] task {a.for_task} not found", file=sys.stderr)
            return 1
        domain = a.domain or "all"
        if record_recall(f, domain, [x.get("id", "") for x in rules]):
            print(f"recall recorded in {f.relative_to(env.ROOT)}")
        else:
            print(f"domain '{domain}' already recorded in {f.name}")
    return 0
