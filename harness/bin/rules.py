"""The rule store: listing RULE files, and promoting a capture into one."""

from __future__ import annotations

import datetime
import json
import re
import sys
import uuid

import clock
import env
import words
from gitutil import identity
from inbox import (
    InboxSnapshot,
    candidate_line,
    candidates,
    issue_key,
    ranked_candidates,
    select_capture,
    view_window,
)

RULE_REQUIRED = {"id", "domain", "rule", "added", "added_by"}


RULE_ALLOWED_STATUS = {"active", "superseded", "deprecated"}


def validate_rule(r: dict) -> list[str]:
    errs = []
    for k in RULE_REQUIRED:
        if not r.get(k):
            errs.append(f"missing required field: {k}")
    status = r.get("status", "active")
    if status not in RULE_ALLOWED_STATUS:
        errs.append(f"invalid status: {status}")
    return errs


def active_rules() -> list[dict]:
    rules: list[dict] = []
    rdir = env.paths("rules")
    if rdir.exists():
        for f in sorted(rdir.glob("RULE-*.json")):
            try:
                r = json.loads(f.read_text())
            except Exception:
                continue
            if r.get("status", "active") == "active":
                rules.append(r)
    return rules


def next_rule_id() -> str:
    rdir = env.paths("rules")
    nums = []
    if rdir.exists():
        for f in rdir.glob("RULE-*.json"):
            m = re.match(r"RULE-(\d+)", f.stem)
            if m:
                nums.append(int(m.group(1)))
    return f"RULE-{max(nums or [0]) + 1:03d}"


def editorial(rule: dict, a) -> dict:
    result = dict(rule)
    if a.by is not None:
        result["added_by"] = a.by
    for field in ("rule", "rationale", "domain", "subproject"):
        value = getattr(a, field, None)
        if value is not None:
            result[field] = value
    if a.tags is not None:
        result["tags"] = words.csv(a.tags)
    if a.refs is not None:
        result["source_refs"] = words.csv(a.refs)
    domains = env.CFG.get("domains", {}).get("values", [])
    if domains and result.get("domain") not in domains:
        raise ValueError(f"invalid domain: {result.get('domain')}")
    if not result.get("source_refs"):
        raise ValueError("nonempty --refs required")
    for ref in result["source_refs"]:
        if ref.startswith(("https://", "http://")):
            continue
        path = (env.ROOT / ref.split("#", 1)[0]).resolve()
        if not path.is_relative_to(env.ROOT.resolve()) or not path.exists():
            raise ValueError(f"invalid local source ref: {ref}")
    if not result.get("rule", "").strip():
        raise ValueError("nonempty --rule required")
    return result


def promoter(a, action: str) -> str:
    """The person a promotion is attributed to, or a legible error.

    CI runners have no git identity, so falling back to it silently wrote an
    empty `added_by` and left validation to complain about a missing field. Say
    what to do instead.
    """

    who = a.by or identity()[0]
    if not who:
        raise ValueError(
            f"{action} needs an author: pass --by NAME, or set git config user.name. "
            "Promotion records who accepted the rule."
        )
    return who


def cmd_rules(a) -> int:
    rdir = env.paths("rules")
    if a.show:
        for f in rdir.glob(f"{a.show}*.json"):
            print(f.read_text())
            return 0
        print(f"[error] rule {a.show} not found", file=sys.stderr)
        return 1
    if not rdir.exists():
        print("no rules yet")
        return 0
    stale_days = env.CFG.get("digest", {}).get("stale_rule_days")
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


def cmd_promote(a) -> int:
    if a.promote_cmd == "list":
        snapshot = InboxSnapshot()
        for e in ranked_candidates(snapshot, view_window(a)):
            print(candidate_line(e, snapshot))
        return 0
    if a.promote_cmd == "amend":
        matches = []
        for path in env.paths("rules").glob("RULE-*.json"):
            rule = json.loads(path.read_text())
            if rule.get("id") == a.key:
                matches.append((path, rule))
        if len(matches) != 1:
            raise ValueError(f"expected one existing rule for {a.key}")
        out, old = matches[0]
        rule = editorial(old, a)
        rule["amended"] = clock.today_utc()
        rule["amended_by"] = promoter(a, "promote amend")
        if a.dry_run:
            print(json.dumps(rule, indent=2))
        else:
            out.write_text(json.dumps(rule, indent=2))
            print(f"amended {out.relative_to(env.ROOT)}")
        return 0
    snapshot = InboxSnapshot()
    match = select_capture(a.key, snapshot)
    if not match:
        return 1
    promoted = snapshot.promoted
    if match["id"] in promoted:
        print(f"already promoted {match['id']}")
        return 0
    if match["id"] not in {e["id"] for e in candidates(snapshot)}:
        raise ValueError("no unpromoted candidate")
    # Lifetime evidence includes resolved captures, but existing promotions belong
    # to their original rule. Do not manufacture a duplicate sibling rule.
    group = snapshot.groups[issue_key(match)]
    prior = promoted & {e["id"] for e in group}
    if prior:
        raise ValueError(
            "issue group already partly promoted; amend the existing rule instead "
            f"(promoted captures: {', '.join(sorted(prior))})"
        )
    sessions = sorted({e["task"] for e in group})
    rid = next_rule_id()
    rule = editorial(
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
                "first_seen": min((e["ts"] for e in group), key=clock.instant),
                "last_seen": max((e["ts"] for e in group), key=clock.instant),
                "independent_sources": len(sessions) >= 2,
                **snapshot.details[issue_key(match)]["usage"],
            },
            "evidence": [{k: v for k, v in e.items() if not k.startswith("_")} for e in group],
            "added": clock.today_utc(),
            "added_by": promoter(a, "promote accept"),
        },
        a,
    )
    errors = validate_rule(rule)
    if errors:
        raise ValueError("; ".join(errors))
    if a.dry_run:
        print(json.dumps(rule, indent=2))
        return 0
    data = snapshot.promoted_data
    data["promoted"].extend(
        {
            "id": e["id"],
            "task": e["task"],
            "ts": e["ts"],
            "rule": rid,
            "promoted_at": clock.now_iso(),
        }
        for e in group
        if e["id"] not in promoted
    )
    rdir = env.paths("rules")
    rdir.mkdir(parents=True, exist_ok=True)
    slug = words.slug(rule["rule"], 5, "rule")
    out = rdir / f"{rid}-{slug}.json"
    out.write_text(json.dumps(rule, indent=2))
    marker = env.paths("promoted")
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
    print(f"wrote {out.relative_to(env.ROOT)}")
    return 0
