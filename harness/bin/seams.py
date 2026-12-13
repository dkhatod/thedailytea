"""The seam check: which changed paths touch a critical seam, and -- in gate
mode -- whether the executable contract for that seam passes on this tree.

Task-independent by construction: no task file, recall record, or promoted
rule can satisfy the gate. A touched seam passes only when the command(s)
configured for it in harness.toml `[seam_checks]` pass. A touched seam with
no configured check, or no domain mapping, fails closed.

Gate mode requires an explicit `--base` commit: the diff is the merge-base
comparison `base...HEAD` plus staged/unstaged/untracked work. Locally that
is `--base HEAD` (uncommitted work); CI passes the PR base SHA or the
push's `before` SHA. A missing, empty, or unresolvable base fails closed
(exit 2), as does missing or disabled seam configuration. Advisory mode
(plain `check`) needs no base and never fails: without one it covers
uncommitted work only.

Exit codes: 0 = advisory (never fails) or gate passed; 1 = gate failure;
2 = missing/invalid `--base` or seam configuration in gate mode.
"""

from __future__ import annotations

import shlex
import subprocess
import sys

import env
from gitutil import paths_since, uncommitted_paths


def domain_for_path(path: str) -> str | None:
    mapping = env.CFG.get("domain_paths", {})
    for domain, prefixes in mapping.items():
        if any(path.startswith(prefix) for prefix in prefixes):
            return domain
    return None


def show_guidance(paths: list[str]) -> None:
    """Surface human decisions independently of executable coverage."""
    for rule in env.CFG.get("doc_triggers", {}).get("rule", []):
        if any(path.startswith(tuple(rule["paths"])) for path in paths):
            print(f"[{rule['tier']}] {rule['note']}", file=sys.stderr)


def seam_checks_for(path: str) -> list[str]:
    """Configured executable checks for a seam hit.

    The longest `[seam_checks]` key that prefixes the path wins; its value
    must be a list of command strings. Empty means no check is configured.
    """
    cfg = env.CFG.get("seam_checks", {})
    if not isinstance(cfg, dict):
        return []
    path_keys = [k for k in cfg if isinstance(k, str) and path.startswith(k)]
    if not path_keys:
        return []
    commands = cfg[max(path_keys, key=len)]
    if not isinstance(commands, list):
        return []
    return [c for c in commands if isinstance(c, str) and c.strip()]


def _run_check(command: str) -> tuple[bool, str]:
    try:
        argv = shlex.split(command)
    except ValueError as err:
        return False, f"unparsable check command: {err}"
    if not argv:
        return False, "empty check command"
    try:
        # No shell: the command is configuration data, never shell input.
        r = subprocess.run(argv, cwd=env.ROOT, capture_output=True)
    except OSError as err:
        return False, f"cannot run check: {err}"
    return r.returncode == 0, f"exit {r.returncode}"


def cmd_check(a) -> int:
    base = getattr(a, "base", None)
    gate = bool(getattr(a, "fail_on_seam", False))
    sw = env.CFG.get("seam_warn", {})
    warn_paths = sw.get("warn_paths", [])

    if gate and base is None:
        print(
            "[error] seam gate: --base is required in gate mode "
            "(locally: --base HEAD; CI: PR base SHA or push before SHA); "
            "run plain `check` for advisory mode",
            file=sys.stderr,
        )
        return 2

    try:
        paths = paths_since(base) if base is not None else uncommitted_paths()
    except ValueError as err:
        if gate:
            print(f"[error] seam gate: {err}", file=sys.stderr)
            return 2
        # Advisory mode never fails.
        print(f"[warn] seam check: {err}; using uncommitted changes only", file=sys.stderr)
        try:
            paths = uncommitted_paths()
        except ValueError as fallback_err:
            print(f"[warn] seam check: {fallback_err}", file=sys.stderr)
            paths = []

    show_guidance(paths)
    config_ok = (
        sw.get("enabled") is True
        and isinstance(warn_paths, list)
        and bool(warn_paths)
        and all(isinstance(w, str) and w for w in warn_paths)
    )
    if not config_ok:
        if gate:
            print(
                "[error] seam gate: [seam_warn] is missing, disabled, or has no "
                "warn_paths in harness/harness.toml "
                "(set enabled = true and list the seam prefixes)",
                file=sys.stderr,
            )
            return 2
        print(
            "[warn] seam_warn disabled or unconfigured; no seam touches detected", file=sys.stderr
        )
        print("no seam touches detected (seam_warn disabled)")
        return 0

    hits = [(p, domain_for_path(p)) for p in paths if any(p.startswith(w) for w in warn_paths)]
    if not hits:
        print("no seam touches detected")
        return 0

    print("seam touches detected:", file=sys.stderr)
    for path, domain in hits:
        suffix = f" [{domain}]" if domain else ""
        print(f"  - {path}{suffix}", file=sys.stderr)

    if not gate:
        # Advisory mode: never fail. Show each seam's executable check.
        print("", file=sys.stderr)
        for command in dict.fromkeys(c for path, _ in hits for c in seam_checks_for(path)):
            print(f"seam check: {command}", file=sys.stderr)
        return 0

    failures: list[str] = []
    executed: dict[str, tuple[bool, str]] = {}
    checked_domains: set[str] = set()
    for path, domain in hits:
        if domain is None:
            failures.append(
                f"[error] no domain mapping for touched seam path: {path} "
                "(add it to [domain_paths] in harness/harness.toml)"
            )
            continue
        commands = seam_checks_for(path)
        if not commands:
            failures.append(
                f"[error] no executable seam check configured for touched seam: "
                f"{path} [{domain}] (add [seam_checks] in harness/harness.toml)"
            )
            continue
        checked_domains.add(domain)
        for command in commands:
            if command not in executed:
                executed[command] = _run_check(command)
            ok, detail = executed[command]
            if not ok:
                failures.append(
                    f"[error] seam check failed for domain '{domain}': {command} ({detail})"
                )
    if failures:
        for line in dict.fromkeys(failures):
            print(line, file=sys.stderr)
        return 1
    print(
        f"seam gate passed: executed {len(executed)} seam check(s) "
        f"for touched seam domain(s): {', '.join(sorted(checked_domains))}"
    )
    return 0
