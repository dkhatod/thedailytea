"""The argument parser, and only that. The entry point wires the handlers in."""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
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

    u = sub.add_parser("use")
    u.add_argument(
        "key",
        metavar="CAPTURE_ID",
        help="stable capture ID; TASK@timestamp is accepted only when unique in the whole inbox",
    )
    rs = sub.add_parser(
        "resolve",
        help="mark an inbox entry as handled (leaves recall and promotion pools)",
    )
    rs.add_argument("key", help="stable capture ID, or an unambiguous TASK@timestamp alias")

    d = sub.add_parser("digest")
    d.add_argument("--week", action="store_true")
    d.add_argument("--out")
    dw = d.add_mutually_exclusive_group()
    dw.add_argument("--days", type=int)
    dw.add_argument("--all", action="store_true")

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

    ru = sub.add_parser("rules")
    ru.add_argument("--show")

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

    sub.add_parser(
        "scrub",
        help="scan tracked files for personal identifiers; default gate before a public branch",
    )

    t = sub.add_parser("task")
    tsp = t.add_subparsers(dest="task_cmd", required=True)
    tn = tsp.add_parser("new")
    tn.add_argument("--id", help="override the derived TASK-<initials><NNNN> id")
    tn.add_argument("--title")
    tn.add_argument("--subproject")
    tn.add_argument(
        "--base", help="pin the task base to this commit instead of the checkout HEAD"
    )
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

    co = sub.add_parser("corpus")
    cosp = co.add_subparsers(dest="corpus_cmd", required=True)
    cosp.add_parser("list")
    cos = cosp.add_parser("show")
    cos.add_argument("id")
    cosp.add_parser("run")
    return ap
