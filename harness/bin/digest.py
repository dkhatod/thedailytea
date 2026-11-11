"""`digest`: the inbox summarised over a window."""

from __future__ import annotations

import datetime

import clock
import env
from inbox import (
    InboxSnapshot,
    candidate_line,
    candidates,
    issue_key,
    ranked_candidates,
    view_window,
)


def date_of(ts) -> str:
    return (ts or "")[:10]


def cmd_digest(a) -> int:
    window = view_window(a)
    snapshot = InboxSnapshot()
    ranked = ranked_candidates(snapshot, window)
    stats = snapshot.stats
    unique: dict[str, dict] = {}
    for e in ranked:
        unique.setdefault(issue_key(e), e)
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
        f"{len(ranked)} lesson/failure/success captures; {len(unique)} issues",
        "",
        "## Volume by domain",
        "",
        "| domain | captures |",
        "|---|---:|",
    ]
    domains = sorted({e.get("domain", "general") for e in ranked})
    for domain in domains:
        lines.append(f"| {domain} | {sum(e.get('domain', 'general') == domain for e in ranked)} |")
    lines += ["", "## Recurring (\u00d7N > 1)", ""]
    lines += [candidate_line(e, snapshot) for e in recurring] or ["(none this window)"]
    recall_window = env.recall_window_days()
    cutoff = clock.days_ago(recall_window - 7).isoformat()
    expiring = [e for e in candidates(snapshot, recall_window) if date_of(e.get("ts")) <= cutoff]
    lines += [
        "",
        "## Expiring soon",
        "",
        f"Aging out of the {recall_window}-day recall window within 7 days.",
    ]
    # Keep the main candidate pool window-exact; expiry is a separate advisory.
    lines += [candidate_line(e, snapshot) for e in expiring if issue_key(e) not in unique] or [
        "(none this window)"
    ]
    lines += ["", "## Unpromoted candidates by domain", ""]
    for domain, entries in sorted(by_domain.items()):
        lines += [f"### {domain} ({len(entries)} captures)", ""]
        lines += [candidate_line(e, snapshot) for e in entries]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    dest = None
    if a.out:
        dest = env.path(a.out)
    elif a.week:
        now = datetime.datetime.now(datetime.UTC).isocalendar()
        dest = env.paths("digests") / f"{now.year}-W{now.week:02d}.md"
    if dest:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
    return 0
