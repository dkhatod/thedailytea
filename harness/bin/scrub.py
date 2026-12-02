"""The pre-public-branch scan: personal identifiers in the files git tracks."""

from __future__ import annotations

import re

import env
import gitutil

# Patterns that must never reach a public branch. Test fixtures with fake
# hosts (`u:p@h/dailytea`) and placeholder domains (example.*) do not match.
SCRUB_PATTERNS = [
    ("home path", re.compile(r"/(Users|home)/[A-Za-z0-9_.-]+/")),
    ("machine hostname", re.compile(r"@[A-Za-z0-9-]+\.local\b")),
    ("github token", re.compile(r"\bghp_[A-Za-z0-9]{10,}\b")),
    ("aws access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
]


PLACEHOLDER_EMAIL = re.compile(r"example\.")

# Two home-path exemptions: a web route segment, and a match inside a URL path
# (scheme:// or bare host.tld/ ahead of it, with no whitespace in between).
POST_ROUTE = "/home" + "/post/"
URL_PREFIX = re.compile(r"(?:[A-Za-z][A-Za-z0-9+.-]*://|(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}/)")


def _in_url_path(line: str, start: int) -> bool:
    """Is the match at `start` part of a URL rather than a filesystem path?"""
    return any(
        not any(ch.isspace() for ch in line[prefix.end() : start])
        for prefix in URL_PREFIX.finditer(line, 0, start)
    )


def cmd_scrub(a) -> int:
    files = gitutil.tracked_files()
    if files is None:
        return 0  # not a git checkout; nothing to scan
    findings = []
    for rel in files:
        path = env.ROOT / rel
        if not path.is_file():
            continue
        try:
            with path.open("rb") as fh:
                head = fh.read(8000)
            if b"\x00" in head:
                continue  # binary artifact (a screenshot, a fixture): bytes are not prose
            text = path.read_text(errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for label, rx in SCRUB_PATTERNS:
                m = rx.search(line)
                if m:
                    if label == "email" and PLACEHOLDER_EMAIL.search(line):
                        continue  # placeholder domain
                    if label == "email" and "://" in line:
                        continue  # user:pass@host database URL
                    if label == "home path" and "/USER/" in line:
                        continue  # placeholder path
                    if label == "home path" and (
                        m.group() == POST_ROUTE or _in_url_path(line, m.start())
                    ):
                        continue
                    findings.append(f"{rel}:{i} [{label}] {line.strip()[:80]}")
    if findings:
        print("scrub: personal identifiers in tracked files:")
        for f in findings:
            print("  " + f)
        print(f"{len(findings)} finding(s); scrub before pushing public")
        return 1
    print("scrub clean")
    return 0
