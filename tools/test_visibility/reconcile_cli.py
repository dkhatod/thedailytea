"""Read-only scoped CLI routing for the verify-changed front door."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import reconcile as core


def add_arguments(parser: Any) -> None:
    parser.add_argument(
        "--scope",
        choices=core.SCOPES,
        default=None,
        help="read-only reconciliation scope: edit|domain|prepush|candidate|audit",
    )
    parser.add_argument(
        "--explain",
        default=None,
        metavar="CLAIM",
        help="with --scope, explain one claim from the same plan and evidence",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="with --scope, print the same reconciliation facts as JSON",
    )


def is_scoped(args: Any) -> bool:
    return bool(args.scope or args.explain or args.json)


def run_scoped(args: Any, root: Path, base: str) -> int:
    if not args.scope:
        print(
            "verify-changed: exit 2 — NOT MEASURED: --explain/--json need"
            " --scope edit|domain|prepush|candidate|audit"
        )
        return 2
    if args.plan:
        plan_data = core.plan_root(root, base, args.scope)
        for line in core.render_plan_lines(plan_data):
            print(line)
        return core.plan_exit_code(plan_data)
    plan_data = core.plan_root(root, base, args.scope)
    result = core.reconcile(plan_data, core.load_observations(root, plan_data))
    if args.explain:
        explained = core.explain(result, args.explain)
        if explained is None:
            print(
                f"verify-changed: exit 2 — NOT MEASURED: no claim {args.explain!r}"
                f" in scope {args.scope}"
            )
            return 2
        result = explained
        disposition = result["claims"][0]["disposition"]
        code = 1 if disposition == "fail" else (2 if disposition == "unknown" else 0)
    else:
        code = result["exit_code"]
    print(core.render_json(result) if args.json else core.render_terminal(result))
    return code
