"""Read-only scoped CLI routing for the verify-changed front door."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import reconcile as core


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
