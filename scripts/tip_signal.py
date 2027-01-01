"""Wall reading output: the cheap pre-push signal and the bounded failure log helpers.

Split out of `scripts/tip_stamps.py` for the 700-line ceiling; `signal` reads the certificate and
the tree, while `failure_report`, `verdict_line` and `last_line` turn a failed wall's output into
a bounded, redacted log block with the output digest and safe failing-row identifiers, so a guard
or nodeid is nameable without a rerun and secrets or item content stay out of the log.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]


def reachable(sha: str, root: Path = ROOT) -> bool:
    """Whether `sha` is a commit reachable from `HEAD` -- an ancestor, not a dangling object."""
    return (
        bool(sha)
        and proc.run(["git", "merge-base", "--is-ancestor", sha, "HEAD"], cwd=root, timeout=60).code
        == 0
    )


def signal(root: Path | None = None) -> int:
    """The cheap pre-push signal: name a stale wall stamp, the moved input and the file to commit.

    Wired first in `make verify-changed`, so a lane meets it before a push instead of in
    `land-check`/CI after one -- and *not* in `verify-static-changed`, whose own gates the sabotage
    wall runs (`make verify-static-changed BASE=HEAD`): a HEAD-stale red there fails their baseline
    before the mutation, and `walls-refresh` could never re-read the wall that breaks.

    It reads the certificate **at `HEAD`**, not the working-tree copy: `rederive.py` refreshes
    `scripts/tip_stamps.json` in the checkout, and a lane that pushes without adding it leaves
    `HEAD`'s certificate stale -- passing `make tip-audit` here and failing `test_tip_audit` and
    the land-check pins on the pushed tip. When the worktree copy is already current, the red says
    to commit it instead of re-reading the wall again. A working-tree edit is not the pushed tip and
    does not red: HEAD is what a push carries, and the sabotage wall mutates a wall input in the
    worktree before running its gate. It never writes: signing is `refresh`'s job, and only a
    wall's own read signs one.

    A shallow checkout (`git rev-parse --is-shallow-repository`) keeps `HEAD`'s tree but not
    every stamped ancestor commit: when the recorded inputs match `HEAD`'s tree and only the
    stamp's `sha` is unresolvable, it is *unverifiable*, not stale. The signal refuses
    `NOT MEASURED` (exit 2) naming those walls and the deepen remedy (`git fetch --unshallow`,
    CI `fetch-depth: 0`) rather than call a true stamp stale or silently pass it; inputs that
    differ from the recorded digest remain a red at any depth.
    """
    import tip_audit
    import tip_stamps  # pyrefly: ignore[missing-import] - a sibling script

    if root is None:
        root = tip_stamps.ROOT
    at_ref = tip_stamps.at_ref
    stamps = tip_stamps.stamps
    current = tip_stamps.current
    clause = tip_stamps.clause

    head = tip_audit.git("rev-parse", "--short=9", "HEAD", root=root) or "?"
    shallow = tip_audit.git("rev-parse", "--is-shallow-repository", root=root) == "true"
    committed = at_ref(root)
    working = stamps()
    redo = "run `uv run python scripts/rederive.py` (`make walls-refresh`), then commit"
    red: list[str] = []
    unverified: list[str] = []
    for wall in tip_audit.WALLS:
        name = wall.name
        paths = tip_audit.wall_paths(wall, root)
        stamp = committed.get(name, {})
        if current(stamp, paths, root):
            continue
        sha = str(stamp.get("sha") or "")
        recorded = str(stamp.get("inputs") or "")
        # `and sha`: a stamp that names no commit is malformed, not unverifiable — `rev-parse`
        # fails for an empty sha too, so without this the shallow excuse coerced it to NOT MEASURED
        # (exit 2) where a full clone reds it (review wall-signal-followups-1, followup 1).
        if (
            shallow
            and sha
            and recorded
            and tip_audit.inputs_digest(paths, root) == recorded
            and not tip_audit.git(
                "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", root=root
            )
        ):
            unverified.append(
                f"{name}: its sha {sha or '(none)'} is not in this shallow checkout, so its "
                f"recorded inputs ({len(paths)} input(s)) cannot be verified at it"
            )
            continue
        where = (
            clause(stamp, sha, paths, root)
            if stamp
            else f"no certificate is recorded at HEAD for its {len(paths)} input(s)"
        )
        remedy = (
            "the working tree already has the refreshed certificate — commit"
            if current(working.get(name, {}), paths, root)
            else redo
        )
        red.append(f"{name}: HEAD's stamp is stale — {where}; {remedy} scripts/tip_stamps.json")
    if red:
        print(f"wall-signal: RED at {head} — {len(red)} wall(s) need a fresh certificate")
        for line in red:
            print(f"wall-signal: {line}")
        for line in unverified:
            print(f"wall-signal: NOT MEASURED — {line}")
        return 1
    if unverified:
        print(
            f"wall-signal: NOT MEASURED at {head} — shallow checkout cannot verify "
            f"{len(unverified)} wall(s)' recorded sha; deepen with `git fetch --unshallow` "
            "(CI: `fetch-depth: 0`)"
        )
        for line in unverified:
            print(f"wall-signal: {line}")
        return 2
    print(
        f"wall-signal: {len(tip_audit.WALLS)} wall(s) current at {head} — "
        "scripts/tip_stamps.json matches every wall's input digest"
    )
    return 0


_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_SECRET = re.compile(
    r"(?i)\b(?:authorization|bearer|basic|token|password|passwd|secret|api[_-]?key|credential)"
    r"\b(?:\s*[:=]\s*|\s+)(?:(?:bearer|basic|digest|negotiate)\s+)?\S+"
)
_LONG = re.compile(
    r"\b(?:[0-9a-fA-F]{24,}|sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{16,}|eyJ[A-Za-z0-9_.-]{16,})\b"
)
_KEY_VALUE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_.-]*=\S+")
_QUOTED = re.compile(r"(['\"]).*?\1")
_CONTENT = re.compile(r"(?i)\b(?:item|body|content|text|title|summary|article)\b\s*[:=].*$")
_STATUSES = (
    "RESTORE FAILED",
    "BASELINE RED",
    "SILENT GUARD",
    "WRONG REASON",
    "INEFFECTIVE",
    "UNCOVERED",
    "UNPROVABLE",
    "TIMEOUT",
)
ROW_LIMIT = 12
ROW_WIDTH = 200
TAIL_LINES = 3


def clean(text: str) -> str:
    """One line of terminal output without ANSI escapes or control characters."""
    return " ".join(_CONTROL.sub(" ", _ANSI.sub("", text)).split())


def redact(text: str) -> str:
    """Mask token-shaped, key=value, quoted and item-content fragments before logging."""
    for pattern, replacement in (
        (_CONTENT, "[redacted]"),
        (_SECRET, "[redacted]"),
        (_LONG, "[redacted]"),
        (_KEY_VALUE, "[redacted]"),
        (_QUOTED, "'[redacted]'"),
    ):
        text = pattern.sub(replacement, text)
    return text


def verdict_line(out: str, pattern: str) -> str:
    """The wall's own verdict sentence, bounded and redacted for the refresh log."""
    said = [one for one in out.splitlines() if one.strip() and re.search(pattern, one)]
    text = " ".join(said[-1].split())[:160] if said else " ".join(out.split())[-160:]
    return redact(clean(text))


_SAFE_HEAD = re.compile(
    r"^(?:Traceback \(most recent call last\):|File\b|"
    r"[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning|Exit|Interrupt)\b)"
)


def _mask_message(text: str) -> str:
    """Keep an allowlisted diagnostic head; every other message line becomes [redacted]."""
    if text.startswith("Traceback (most recent call last):"):
        return "Traceback (most recent call last):"
    match = _SAFE_HEAD.match(text)
    if match:
        return f"{match.group(0).rstrip(':')}: [redacted]"
    return "[redacted]"


def last_line(out: str, limit: int = 120) -> str:
    """The last non-empty output line, bounded and redacted for a no-verdict refusal."""
    lines = [one for one in out.splitlines() if one.strip()]
    text = " ".join(lines[-1].split())[:limit] if lines else ""
    return _mask_message(redact(clean(text)))[:limit]


def _failure_row(line: str) -> str:
    """A structured failing row's safe identity, or `""` when the line is not one."""
    text = clean(line)
    if not text:
        return ""
    for status in _STATUSES:
        if text == status or text.startswith(status + " "):
            rest = text[len(status) :].strip()
            name = rest.split()[0] if rest else ""
            return redact(f"{status} {name}".strip())
    if text[0] in "✗—":
        rest = text[1:].strip()
        name = rest.split()[0] if rest else ""
        return redact(f"{text[0]} {name}".strip())
    failed = re.match(r"^(FAILED|ERROR)\s+(\S+)", text)
    if failed:
        return redact(f"{failed.group(1)} {failed.group(2)}")
    scenario = re.match(r"^(RED|FLOOR)\s+([^\s:]+)", text)
    if scenario:
        return redact(f"{scenario.group(1)} {scenario.group(2)}")
    return ""


def failure_report(
    name: str,
    out: str,
    *,
    limit: int = ROW_LIMIT,
    width: int = ROW_WIDTH,
    tail_lines: int = TAIL_LINES,
) -> list[str]:
    """The bounded log block for one failed wall: digest, failing rows, or a redacted tail."""
    raw = out.encode("utf-8", "replace")
    rows: list[str] = []
    for line in out.splitlines():
        row = _failure_row(line)
        if row and row not in rows:
            rows.append(row)
    digest = hashlib.sha256(raw).hexdigest()[:16]
    lines = [f"  {name} failure sha256:{digest} ({len(raw)} bytes, {len(rows)} row(s))"]
    for row in rows[:limit]:
        lines.append(f"    row: {row[:width]}")
    if len(rows) > limit:
        lines.append(f"    row: +{len(rows) - limit} more failing row(s)")
    if not rows:
        tails = [_mask_message(redact(clean(line))) for line in out.splitlines() if line.strip()]
        for tail in tails[-tail_lines:]:
            lines.append(f"    tail: {tail[:width]}")
    return lines
