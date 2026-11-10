"""The seam check: which changed paths touch a critical seam, which domain owns them,
and the recall gate a diff that touches one has to pass.
"""

from __future__ import annotations

import shlex
import subprocess
import sys

import env
from gitutil import changed_paths, diff_paths
from rules import active_rules
from tasks import (
    FRAMED_STATUSES,
    FRAMING_SINCE,
    active_task_files,
    find_task,
    framing_of,
    section_domains,
    task_base,
    task_status,
)


def domain_for_path(path: str) -> str | None:
    mapping = env.CFG.get("domain_paths", {})
    for domain, prefixes in mapping.items():
        if any(path.startswith(prefix) for prefix in prefixes):
            return domain
    return None


def seam_hits() -> list[tuple[str, str | None]]:
    sw = env.CFG.get("seam_warn", {})
    if not sw.get("enabled"):
        return []
    warn_paths = sw.get("warn_paths", [])
    hits = []
    for p in changed_paths():
        if any(p.startswith(w) for w in warn_paths):
            hits.append((p, domain_for_path(p)))
    return hits


def warn_if_seam_touched() -> None:
    for path, domain in seam_hits():
        suffix = f" (domain: {domain})" if domain else ""
        print(f"[warn] touches critical seam: {path}{suffix}", file=sys.stderr)


def dead_prefixes() -> list[str]:
    dead = []
    for prefixes in env.CFG.get("domain_paths", {}).values():
        for p in prefixes:
            if not (env.ROOT / p).exists():
                dead.append(p)
    return dead


def cmd_check(a) -> int:
    sw = env.CFG.get("seam_warn", {})
    warn_paths = sw.get("warn_paths", [])

    if a.task:
        f = find_task(a.task)
        if not f:
            print(f"[error] task {a.task} not found", file=sys.stderr)
            return 2
        paths = diff_paths(task_base(f))
        record_scope = [f]
    else:
        paths = changed_paths()
        record_scope = active_task_files()

    # The Definition gate is a whole-repo question, the one `make verify-docs`
    # asks. A per-task check stays a seam question, so a probe can ask "does this
    # diff touch a seam" without first writing an essay. A NOT_STARTED task is
    # exempt: it exists before its owner has answered anything.
    if not a.task:
        stale: list[tuple[str, list[str]]] = []
        unframed: list[tuple[str, list[str]]] = []
        for tf in record_scope:
            text = tf.read_text()
            if task_status(text) not in FRAMED_STATUSES:
                continue
            created, problems = framing_of(text)
            if not problems:
                continue
            bucket = stale if created and created < FRAMING_SINCE else unframed
            bucket.append((tf.name, list(problems)))
        if stale:
            # A rule that ratchets does not re-judge the work written before it.
            for name, problems in stale:
                print(
                    f"[warn] {name}: Definition predates the rule — " + ", ".join(problems),
                    file=sys.stderr,
                )
        if unframed:
            for name, problems in unframed:
                print(
                    f"[error] {name}: Definition not answered — " + ", ".join(problems),
                    file=sys.stderr,
                )
            print(
                "[error] read .agents/skills/be-ambitious/SKILL.md and answer every field",
                file=sys.stderr,
            )
            return 1

    dead = dead_prefixes()
    if dead:
        print(
            "[warn] domain_paths prefixes match no existing path: " + ", ".join(dead),
            file=sys.stderr,
        )

    if not sw.get("enabled", True):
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

    if not a.fail_on_seam:
        domains = sorted({d for _, d in hits if d})
        if domains:
            print("", file=sys.stderr)
            print("recall rules before committing:", file=sys.stderr)
            for d in domains:
                print(f"  harness recall --domain {d}", file=sys.stderr)
        # Advisory mode: never fail pre-commit.
        return 0

    # Gate mode: each touched domain needs a passing sensor or a recall record.
    missing, sensor_failed = [], []
    for d in sorted({d for _, d in hits if d}):
        sensor = next(
            (r.get("sensor") for r in active_rules() if r.get("domain") == d and r.get("sensor")),
            None,
        )
        if sensor:
            # shlex.split, no shell: the command comes from a rule file, not a
            # shell, so config text can never reach a shell.
            r = subprocess.run(
                shlex.split(sensor["command"]),
                cwd=env.ROOT,
                capture_output=True,
            )
            if r.returncode != sensor.get("expect", 0):
                sensor_failed.append((d, sensor["command"]))
            continue
        have = set()
        for tf in record_scope:
            have |= section_domains(tf.read_text())
        if d not in have:
            missing.append(d)
    if sensor_failed:
        for d, cmd in sensor_failed:
            print(f"[error] sensor failed for domain '{d}': {cmd}", file=sys.stderr)
        return 1
    if missing:
        for d in missing:
            hint = f" --for {a.task}" if a.task else ""
            print(f"[error] no recall record for domain: {d}", file=sys.stderr)
            print(f"        run: harness recall --domain {d}{hint}", file=sys.stderr)
        return 1
    print("seam gate passed: domains recorded or sensor-verified")
    return 0
