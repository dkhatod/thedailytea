"""Task files: where they are, how an id is minted, and the front matter a status
change rewrites. The Definition gate lives here too, because it reads task files
and nothing else.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import clock
import env
import words
from gitutil import head_sha, identity

DEFAULT_TASK_TEMPLATE = """---
id: TASK-XXX
title: ""
owner: ""
branch: ""
status: NOT_STARTED
subproject: ""
depends_on: []
created: ""
updated: ""
---

## Goal

## Non-goals

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** (what you assumed, and the interpretations you
  saw; say why you chose this one)
- **Questions asked:** (the questions you put to the owner and the answers you
  got; write "none needed — one reasonable approach" when the ask was specific)
- **Beyond the ask:** (what a top professional in this field would do here that
  the requester is not asking for)
- **Raw material:** (the rawest sources to work from — spec sections, invariants,
  failing repro, real data — not a digest or summary of them)
- **Method and tools:** (the specific methods and tools to use)
- **Independent proof:** (what, other than the agent or the requester, would
  show the result is right)
- **Rewritten ask:** (the request restated to ask for exactly the above)

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan
1.
2.
3.

## Progress

## Artifacts

## Claims

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification
"""


# The five rules in AGENTS.md "Before you start" each own a field here, plus the
# two ambition fields that follow from `.agents/skills/be-ambitious/SKILL.md`.
# A field still holding its `<...>` hint is a frame nobody made: the task can obey
# the seam gate while the work itself is still a request.
DEFINITION_FIELDS = (
    "Assumptions and readings",
    "Questions asked",
    "Beyond the ask",
    "Raw material",
    "Method and tools",
    "Independent proof",
    "Rewritten ask",
)


# A status at which a task claims to have been framed. NOT_STARTED is exempt: a
# task is created before its owner answers, and the placeholders are honest then.
FRAMED_STATUSES = ("IN_PROGRESS", "READY_FOR_REVIEW", "BLOCKED")


# Tasks framed before 2026-11-08 were written before the framing fields existed.
# `check` warns about them; `task update` requires the full set, because claiming a
# status is an act taken today.
FRAMING_SINCE = "2026-11-08"


def definition_problems(text: str) -> list[str]:
    """Definition fields left unanswered, as short phrases."""
    return list(framing_of(text)[1])


def framing_of(text: str) -> tuple[str, tuple[str, ...]]:
    """(created date, unanswered fields) for one task file.

    A tuple, not a dataclass: `harness.py` is also loaded as a bare module by the
    tests, and `@dataclass(slots=True)` needs a real `sys.modules` entry.
    """
    created = re.search(r'^created:\s*"?([0-9-]+)', text, re.M)
    when = created.group(1) if created else ""
    section = re.search(r"^## Definition\s*$(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not section:
        return when, ("no ## Definition section",)
    body = section.group(1)
    problems: list[str] = []
    for field in DEFINITION_FIELDS:
        found = re.search(rf"^- \*\*{re.escape(field)}:\*\*(.*?)(?=^- \*\*|\Z)", body, re.S | re.M)
        if not found:
            problems.append(f"missing {field}")
            continue
        value = " ".join(found.group(1).split())
        # The template hints are angle-bracket prose or a parenthesised question.
        if not value or value.startswith(("<", "(")) or "<what " in value or "<the " in value:
            problems.append(f"unfilled {field}")
    return when, tuple(problems)


def task_status(text: str) -> str:
    found = re.search(r"^status:\s*(\S+)", text, re.M)
    return found.group(1) if found else ""


def set_status(text: str, status: str) -> str:
    """A task's front matter at a new status: the status line."""
    return re.sub(r"^status: .*$", f"status: {status}", text, flags=re.M)


def stamp_updated(text: str) -> str:
    """A task's front matter with today's date on the updated line."""
    return re.sub(r"^updated: .*$", f'updated: "{clock.today_utc()}"', text, flags=re.M)


def active_dir() -> Path:
    d = env.paths("tasks") / "active"
    d.mkdir(parents=True, exist_ok=True)
    return d


def done_dir() -> Path:
    return env.paths("tasks") / "done"


def task_dirs() -> list[Path]:
    return [active_dir(), done_dir()]


def task_files() -> list[Path]:
    """Every task file in active/ and done/.

    Done is included on purpose: a retired number must never be reused, or two
    branches can mint the same ID for two different tasks.
    """
    out: list[Path] = []
    for d in task_dirs():
        if d.is_dir():
            out.extend(d.glob("TASK-*.md"))
    return out


# A task id is TASK- followed by an author prefix and a 4-digit counter.
# Legacy ids (TASK-0007) have no prefix and stay valid -- six such files exist
# and rewriting them would invalidate every memory capture that references them.
TASK_ID_RE = re.compile(r"TASK-(?:[A-Z]{1,3})?\d{4}")

# Matches an id at the start of a task file name, before its optional slug.
NAMED_TASK_ID_RE = re.compile(r"(TASK-(?:[A-Z]{1,3})?\d{4})(?:-|$)")


AUTHOR_RE = re.compile(r"TASK-([A-Z]{1,3})\d{4}")


def _id_in_name(name: str) -> str | None:
    m = NAMED_TASK_ID_RE.match(name)
    return m.group(1) if m else None


def author_prefix() -> str:
    """Initials for this checkout's git identity, e.g. 'Dhruv Khatod' -> 'DK'.

    Empty string means "no usable identity". Callers decide whether that is
    fatal; `task new` treats it as fatal rather than silently minting into a
    shared namespace, which is the failure this prefix exists to prevent.
    """
    name, _ = identity()
    tokens = [t for t in re.split(r"[^A-Za-z]+", name) if t]
    if not tokens:
        return ""
    # First token plus last token, so a three-part name gives two letters and
    # a one-word name gives one.
    return (tokens[0][0] + (tokens[-1][0] if len(tokens) > 1 else "")).upper()


def used_task_ids() -> set[str]:
    """Every task id visible from here: this checkout, all worktrees, all branches.

    Untracked files in other worktrees count, and task files committed to a local
    branch count even when no worktree has that branch checked out. Git failures
    and missing worktrees contribute nothing rather than breaking `task new`.

    ponytail: this is a snapshot at the moment `task new` runs. Two worktrees
    minting an id in the same second can still race; closing that window needs a
    lock server, which the workflow deliberately does not have.
    """

    def git_lines(*args: str) -> list[str]:
        try:
            out = subprocess.check_output(
                ["git", *args], cwd=env.ROOT, text=True, stderr=subprocess.DEVNULL
            )
            return out.splitlines()
        except (OSError, subprocess.CalledProcessError):
            return []

    paths = list(task_files())
    for line in git_lines("worktree", "list", "--porcelain"):
        if line.startswith("worktree "):
            root = Path(line.removeprefix("worktree "))
            for d in ("active", "done"):
                paths.extend((root / "harness" / "tasks" / d).glob("TASK-*.md"))
    found: set[str] = set()
    for f in paths:
        if tid := _id_in_name(f.stem):
            found.add(tid)
    # `git ls-tree` reads ONE tree-ish; further refs would be taken as paths.
    for ref in git_lines("for-each-ref", "--format=%(refname)", "refs/heads"):
        for line in git_lines("ls-tree", "-r", "--name-only", ref, "--", "harness/tasks"):
            if tid := _id_in_name(Path(line).name):
                found.add(tid)
    return found


def legacy_ids() -> set[str]:
    """TASK-NNNN ids already in use (no author prefix).

    `task new` reuses this space when the author has no prefix to give, and
    `next_task_id` keeps counting above it so a retired number is not reused.
    """
    return {tid for tid in used_task_ids() if resolve_prefix(tid) is None}


def next_task_id(prefix: str | None = None) -> str:
    """Next free id for this author, e.g. TASK-DK0007.

    The counter is per-prefix, and the candidates come from every id in use in
    this checkout, any worktree, or any local branch. Legacy TASK-NNNN ids stay
    in their own space and are never shadowed.
    """
    if prefix is None:
        prefix = author_prefix()
    if prefix:
        used = used_task_ids()
        # Count only ids that carry this exact prefix. 'TASK-DK0007-x' and
        # 'TASK-DK0007' both match; 'TASK-DKX0007' does not.
        pat = re.compile(rf"TASK-{re.escape(prefix)}(\d+)(?:-.*)?$")
        nums = [int(m.group(1)) for tid in used if (m := pat.match(tid))]
        return f"TASK-{prefix}{max(nums or [0]) + 1:04d}"
    # No usable identity. The caller (cmd_task new) refuses this path; it is
    # kept behaviourally identical to the old global counter for callers that
    # legitimately have no identity, and never shadows a legacy id.
    nums = [int(tid.split("-")[1]) for tid in legacy_ids()]
    return f"TASK-{max(nums or [0]) + 1:04d}"


def resolve_prefix(tid: str) -> str | None:
    """Author prefix embedded in an id, or None for a legacy TASK-NNNN id."""
    m = AUTHOR_RE.fullmatch(tid)
    return m.group(1) if m else None


def find_task(tid: str) -> Path | None:
    matches = []
    for d in task_dirs():
        if d.is_dir():
            matches.extend(d.glob(f"{tid}-*.md"))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(
            f"[error] ambiguous task id {tid}: " + ", ".join(m.name for m in matches),
            file=sys.stderr,
        )
    return None


def task_base(f: Path) -> str | None:
    m = re.search(r'^base: "([0-9a-f]{7,40})"', f.read_text(), flags=re.M)
    return m.group(1) if m else None


def active_task_files() -> list[Path]:
    d = active_dir()
    return sorted(d.glob("TASK-*.md"))


def section_domains(text: str) -> set[str]:
    """Domains recorded in a task file's `## Recall` section.

    Record lines start with `### ` (distinct from the template's HTML comments).
    Format: `### <ts> <domain1, domain2>: <rule ids>.
    """
    out: set[str] = set()
    in_sec = False
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("## "):
            in_sec = s == "## Recall"
            continue
        if in_sec and s.startswith("### "):
            body = s[4:].split(" ", 1)[1] if " " in s[4:] else ""
            left = body.split(":", 1)[0].strip()
            for d in left.split(","):
                d = d.strip()
                if d:
                    out.add(d)
    return out


def record_recall(f: Path, domain: str, ids: list[str]) -> bool:
    """Append a recall record line. Returns False if already recorded."""
    text = f.read_text()
    if domain in section_domains(text):
        return False
    line = f"### {clock.now_iso()} {domain}: {', '.join(ids) if ids else 'none'}"
    lines = text.splitlines()
    if "## Recall" in lines:
        i = lines.index("## Recall")
        j = i
        k = i + 1
        while k < len(lines) and not lines[k].startswith("## "):
            if lines[k].strip().startswith("### "):
                j = k
            k += 1
        lines.insert(j + 1, line)
    else:
        lines += ["", "## Recall", line]
    f.write_text("\n".join(lines) + "\n")
    return True


def _resolve_base(value: str | None) -> str:
    """A full commit sha for an explicit base, or the checkout HEAD when none was given."""
    if not value:
        return head_sha()
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{value}^{{commit}}"],
        cwd=env.ROOT,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def cmd_task(a) -> int:
    if a.task_cmd == "new":
        tpl_path = env.paths("tasks") / "TEMPLATE.md"
        tpl = tpl_path.read_text() if tpl_path.exists() else DEFAULT_TASK_TEMPLATE
        prefix = author_prefix()
        if a.id:
            tid = a.id
        else:
            if not prefix:
                print(
                    "[error] cannot derive a task id: git user.name is unset.\n"
                    "        Task ids are namespaced per author (TASK-<initials><NNNN>)\n"
                    "        so that two branches cannot mint the same id. Set it with\n"
                    '        `git config user.name "Your Name"`, or pass --id.',
                    file=sys.stderr,
                )
                return 2
            tid = next_task_id(prefix)
        if not TASK_ID_RE.fullmatch(tid):
            print(
                f"[error] task id must match TASK-NNNN or TASK-XXNNNN, got {tid}", file=sys.stderr
            )
            return 2
        if find_task(tid) or tid in used_task_ids():
            print(f"[error] {tid} already exists", file=sys.stderr)
            return 1
        slug = words.slug(a.title or "task", 4, "")
        dest = active_dir() / f"{tid}-{slug}.md"
        today = clock.today_utc()
        name, _email = identity()
        text = (
            tpl.replace("TASK-XXX", tid)
            .replace('title: ""', f'title: "{a.title or ""}"')
            .replace('owner: ""', f'owner: "{name}"')
            .replace('created: ""', f'created: "{today}"')
            .replace('updated: ""', f'updated: "{today}"')
        )
        sha = _resolve_base(getattr(a, "base", None))
        if getattr(a, "base", None) and not sha:
            print(f"[error] --base {a.base!r} is not a commit in this repository", file=sys.stderr)
            return 2
        if sha:
            if 'base: ""' in text:
                text = text.replace('base: ""', f'base: "{sha}"')
            else:
                text = text.replace('branch: ""', 'branch: ""\nbase: ""', 1)
                text = text.replace('base: ""', f'base: "{sha}"', 1)
        if a.subproject:
            text = text.replace('subproject: ""', f'subproject: "{a.subproject}"')
        dest.write_text(text)
        print(f"created {dest.relative_to(env.ROOT)}")
        # The rule lives in AGENTS.md, the task template and here. The template is
        # the one that travels with the work; this line is the nudge at the moment
        # the frame is made, and it names the order so nothing is guessed.
        print(
            "next:\n"
            "  1. read .agents/skills/be-ambitious/SKILL.md, then fill ## Definition\n"
            f"  2. harness recall --domain <d> --for {tid}\n"
            f"  3. harness task update {tid} --status IN_PROGRESS"
        )
        return 0

    if a.task_cmd == "update":
        f = find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        text = f.read_text()

        if a.status:
            gate_statuses = env.CFG.get("verify", {}).get("gate_statuses", ["READY_FOR_REVIEW"])
            if a.status in gate_statuses:
                # Refuse before the gate command runs: a task that claims review
                # with an unanswered Definition is a request wearing a status.
                problems = definition_problems(text)
                if problems:
                    print(
                        "[error] Definition not answered — " + ", ".join(problems),
                        file=sys.stderr,
                    )
                    print(
                        "        read .agents/skills/be-ambitious/SKILL.md and answer every"
                        " field; status NOT changed",
                        file=sys.stderr,
                    )
                    return 1
            if a.status in gate_statuses and not a.skip_verify:
                key = "docs" if a.docs_only else "full" if a.full else "fast"
                cmd = env.CFG.get("verify", {}).get(key, "" if a.docs_only else "make verify-fast")
                if not isinstance(cmd, str) or not cmd.strip():
                    print(
                        f"[gate] verify.{key} is missing or empty; status NOT changed",
                        file=sys.stderr,
                    )
                    return 1
                print(
                    f"[gate] {key}: running {cmd} before setting status={a.status}...",
                    file=sys.stderr,
                )
                # shlex.split, no shell: cmd comes from harness.toml, a config
                # value, and must never reach a shell.
                r = subprocess.run(shlex.split(cmd), cwd=env.ROOT, text=True, capture_output=True)
                if r.returncode != 0:
                    print(f"[gate] verification failed (exit {r.returncode})", file=sys.stderr)
                    print(r.stdout[-2000:], file=sys.stderr)
                    print(r.stderr[-2000:], file=sys.stderr)
                    print(
                        "[gate] status NOT changed. Fix and retry, or pass "
                        "--skip-verify to override (not recommended).",
                        file=sys.stderr,
                    )
                    return 1
                print("[gate] verification passed", file=sys.stderr)
            text = set_status(text, a.status)

        text = stamp_updated(text)
        # Reopen: a task that was closed via `task done` lives in done/.
        # Any return to a working status moves it back to active/.
        if f.parent == done_dir():
            active_dir().mkdir(parents=True, exist_ok=True)
            reopened = active_dir() / f.name
            f.replace(reopened)
            f = reopened
        f.write_text(text)
        print(f"updated {f.name}" + (f" -> status={a.status}" if a.status else ""))
        return 0

    if a.task_cmd == "done":
        f = find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        text = f.read_text()
        current = task_status(text)
        if f.parent != done_dir() and current != "READY_FOR_REVIEW":
            print(
                f"[error] task {a.id} is {current or 'unstatused'}, not READY_FOR_REVIEW.\n"
                "        Run `harness task update " + a.id + " --status READY_FOR_REVIEW` first",
                file=sys.stderr,
            )
            return 1
        if a.pr:
            text = re.sub(r"^- \*\*PR:\*\*.*$", f"- **PR:** {a.pr}", text, flags=re.M)
        text = set_status(text, "DONE")
        text = stamp_updated(text)
        if f.parent != done_dir():
            done_dir().mkdir(parents=True, exist_ok=True)
            dest = done_dir() / f.name
            f.write_text(text)
            f.replace(dest)
            print(f"done {a.id} -> moved {dest.relative_to(env.ROOT)}")
        else:
            f.write_text(text)
            print(f"done {a.id} (already in done/)")
        return 0

    if a.task_cmd == "list":
        for f in sorted(active_dir().glob("TASK-*.md")):
            print(f.name)
        return 0

    if a.task_cmd == "show":
        f = find_task(a.id)
        if not f:
            print(f"[error] task {a.id} not found", file=sys.stderr)
            return 1
        print(f.read_text())
        return 0
    return 0
