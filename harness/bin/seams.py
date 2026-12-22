"""The seam check: which changed paths touch a critical seam, and -- in gate
mode -- whether the executable contract for that seam passes on this tree.

Task-independent by construction: no task file, recall record, or promoted
rule can satisfy the gate. A touched seam passes only when the command(s)
configured for it in pyproject.toml `[tool.tdt.seam_checks]` pass. A touched seam with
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

`touched_seams()` is the typed classification API other tools consume (e.g.
`scripts/seam_impact.py`): one `SeamTouch` per input path, built on the
`env.CFG` tables above -- never a re-parse of `harness.toml` by the caller.
`check` prints one compact receipt line per touched seam from the same
records, without changing any verdict.
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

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

    The longest `[tool.tdt.seam_checks]` key that prefixes the path wins; its value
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


# Binding strength of the doc-trigger tiers: when several `doc_triggers`
# rules match one path, `spec` (stop for ADR + human review) binds over
# `gated` (ADR/human review), which binds over `auto` (regenerates alone).
_TIER_RANK = {"auto": 0, "gated": 1, "spec": 2}


@dataclass(frozen=True)
class SeamTouch:
    """How one path lands in the configured seam tables.

    `domain` is `None` when no `[domain_paths]` prefix matches; `tier` is
    the strongest matching `doc_triggers` tier (or `None`), with every
    matching tier kept in `tiers`; `seam_warn` marks a `[seam_warn]` hit;
    `checks` are the configured `[tool.tdt.seam_checks]` commands for the path.
    Unknown paths are represented, not dropped: all-empty fields.
    """

    path: str
    domain: str | None
    tier: str | None
    seam_warn: bool
    checks: list[str]
    # All matching tiers behind `tier`; derived detail, excluded from
    # equality/repr so the five public fields above are the record's identity.
    _tiers: tuple[str, ...] = field(default=(), compare=False, repr=False)

    @property
    def tiers(self) -> tuple[str, ...]:
        """Every matching doc tier, sorted; `tier` is the strongest of these."""
        return self._tiers

    def receipt(self) -> str:
        """Compact one-line receipt: path, domain, tier, checks."""
        checks = "; ".join(self.checks) or "none"
        return (
            f"{self.path} — domain: {self.domain or 'unmapped'}, "
            f"tier: {self.tier or 'none'}, checks: {checks}"
        )


def _warn_paths() -> list[str]:
    warn = env.CFG.get("seam_warn", {})
    # A disabled [seam_warn] warns about nothing (the gate in `cmd_check`
    # additionally refuses to run at all on such a config).
    if not isinstance(warn, dict) or warn.get("enabled") is not True:
        return []
    warn_paths = warn.get("warn_paths", [])
    if not isinstance(warn_paths, list):
        return []
    return [w for w in warn_paths if isinstance(w, str) and w]


def _doc_tiers_for_path(path: str) -> tuple[str, ...]:
    triggers = env.CFG.get("doc_triggers", {})
    rules = triggers.get("rule", []) if isinstance(triggers, dict) else []
    if not isinstance(rules, list):
        return ()
    tiers: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        tier = rule.get("tier")
        prefixes = rule.get("paths", [])
        if not isinstance(tier, str) or not isinstance(prefixes, list):
            continue
        if any(isinstance(p, str) and path.startswith(p) for p in prefixes):
            tiers.add(tier)
    return tuple(sorted(tiers))


def _classify(paths: list[str]) -> list[SeamTouch]:
    warn_paths = _warn_paths()
    touches: list[SeamTouch] = []
    for path in paths:
        tiers = _doc_tiers_for_path(path)
        touches.append(
            SeamTouch(
                path=path,
                domain=domain_for_path(path),
                tier=(max(tiers, key=lambda t: (_TIER_RANK.get(t, -1), t)) if tiers else None),
                seam_warn=any(path.startswith(w) for w in warn_paths),
                checks=seam_checks_for(path),
                _tiers=tiers,
            )
        )
    return touches


def touched_seams(paths, root: str | Path | None = None) -> list[SeamTouch]:
    """Classify `paths` against the seam tables: one `SeamTouch` per path.

    Input order is preserved and no path is dropped -- callers filter on
    `seam_warn`/`tier` for the notion of "seam" they enforce. With `root`,
    that checkout's `harness.toml` is loaded through `env.configure` (the
    one config loader) for the call and the caller's `env.ROOT`/`env.CFG`
    are restored afterwards; without it, the currently configured `env.CFG`
    is used as-is.
    """
    path_list = list(paths)
    if root is None:
        return _classify(path_list)
    root_path = Path(root).resolve()
    if root_path == env.ROOT:
        return _classify(path_list)
    prev_root, prev_cfg = env.ROOT, env.CFG
    try:
        env.configure(root_path)
        return _classify(path_list)
    finally:
        env.ROOT, env.CFG = prev_root, prev_cfg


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

    touches = [t for t in touched_seams(paths) if t.seam_warn]
    if not touches:
        print("no seam touches detected")
        return 0

    # Receipt only: the lines below extend the old `- path [domain]` listing
    # with tier and checks; verdicts, exit codes and error texts are unchanged.
    print("seam touches detected:", file=sys.stderr)
    for touch in touches:
        print(f"  - {touch.receipt()}", file=sys.stderr)

    if not gate:
        # Advisory mode: never fail. Show each seam's executable check.
        print("", file=sys.stderr)
        for command in dict.fromkeys(c for touch in touches for c in touch.checks):
            print(f"seam check: {command}", file=sys.stderr)
        return 0

    failures: list[str] = []
    executed: dict[str, tuple[bool, str]] = {}
    checked_domains: set[str] = set()
    for touch in touches:
        domain = touch.domain
        if domain is None:
            failures.append(
                f"[error] no domain mapping for touched seam path: {touch.path} "
                "(add it to [domain_paths] in harness/harness.toml)"
            )
            continue
        commands = touch.checks
        if not commands:
            failures.append(
                f"[error] no executable seam check configured for touched seam: "
                f"{touch.path} [{domain}] (add [tool.tdt.seam_checks] in pyproject.toml)"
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
