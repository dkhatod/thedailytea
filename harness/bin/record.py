"""Writing to the ledger: a capture, a use, a resolve."""

from __future__ import annotations

import json
import re
import sys
import uuid

import clock
import env
import words
from inbox import InboxSnapshot, record_usage, select_capture
from seams import warn_if_seam_touched


def cmd_capture(a) -> int:
    if not a.summary.strip():
        print("[error] summary must not be blank", file=sys.stderr)
        return 2
    inbox = env.paths("inbox")
    inbox.mkdir(parents=True, exist_ok=True)
    entry = {
        "id": str(uuid.uuid4()),
        "ts": clock.now_iso(),
        "task": a.task,
        "type": a.type,
        "domain": a.domain,
        "subproject": a.subproject or "",
        "tags": words.csv(a.tags),
        "summary": a.summary,
        "resolution": a.resolution or "",
    }
    message = env.domain_error(a.domain)
    if message:
        print(message, file=sys.stderr)
        return 2
    if not re.match(r"^TASK-[A-Z]{2}\d{4}$", a.task) and not re.match(r"^TASK-\d{4}$", a.task):
        print(
            f"warning: task '{a.task}' does not look like a task id "
            "(TASK-DK0001 or legacy TASK-0001); recording anyway",
            file=sys.stderr,
        )
    path = inbox / f"{clock.today_utc()}.jsonl"
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError as err:
        print(f"[error] cannot write {path.relative_to(env.ROOT)}: {err}", file=sys.stderr)
        return 1
    print(f"captured {entry['id']} -> {path.relative_to(env.ROOT)}")
    warn_if_seam_touched()
    return 0


def cmd_use(a) -> int:
    snapshot = InboxSnapshot()
    match = select_capture(a.key, snapshot)
    if not match:
        return 1
    key = match["id"]
    record_usage({"ts": clock.now_iso(), "kind": "use", "key": key})
    total = snapshot.usage.get(key, {}).get("uses", 0)
    print(f"usage recorded for {key} ({total} uses total)")
    return 0


def cmd_resolve(a) -> int:
    snapshot = InboxSnapshot()
    match = select_capture(a.key, snapshot)
    if not match:
        return 1
    key = match["id"]
    path = env.paths("stats") / "resolved.jsonl"
    if key not in snapshot.resolved:
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("a") as f:
                f.write(json.dumps({"ts": clock.now_iso(), "key": key}) + "\n")
        except OSError as err:
            print(f"[error] {err}", file=sys.stderr)
            return 1
    print(f"resolved {key} — excluded from recall and promotion")
    return 0
