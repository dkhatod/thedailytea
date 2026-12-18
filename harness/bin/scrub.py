"""The pre-public-branch scan: personal identifiers in the files git tracks."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import emails
import env
import gitutil

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:  # `harness.py` runs this and puts no `scripts` there
    sys.path.insert(0, str(SCRIPTS))

import scrub_floor  # noqa: E402 - after the path insert  # pyrefly: ignore[missing-import]

# Patterns that must never reach a public branch. Test fixtures with fake hosts
# (`u:p@h/dailytea`) and reserved names (RFC 2606/6761, emails.py) do not match.
SCRUB_PATTERNS = [
    ("home path", re.compile(r"/(Users|home)/[A-Za-z0-9_.-]+/")),
    ("machine hostname", re.compile(r"@[A-Za-z0-9-]+\.local\b")),
    ("github token", re.compile(r"\bghp_[A-Za-z0-9]{10,}\b")),
    ("aws access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("email", emails.EMAIL),
]  # A corpus day's own name reads as an address: `day-2026-12-02@9d0c627befb1.json` is a date,
# an `@`, a content hash and an extension. The engine writes it and the docs quote it, so the
# scan exempts the shape rather than the file: a real address never ends in a hex hash.
CORPUS_STEM = re.compile(r"@[0-9a-f]{6,}\.(?:json|md)\b")

# A test's own source can hold a decorator: a pytest marker written after an escaped newline
# inside a string reads as a local part joined to the marker. The scan wants addresses, not markers.
DECORATOR = re.compile(r"pytest\.mark\.")

# Two home-path exemptions: a web route segment, and a match inside a URL path
# (scheme://host or bare host.tld/ ahead of it, no whitespace; scheme:// with no host is a path).
POST_ROUTE = "/home" + "/post/"
URL_PREFIX = re.compile(r"(?:[A-Za-z][\w+.-]*://[\w.-]+|(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}/)")


def _in_url_path(line: str, start: int) -> bool:
    """Is the match at `start` part of a URL rather than a filesystem path?"""
    return any(
        not any(ch.isspace() for ch in line[prefix.end() : start])
        for prefix in URL_PREFIX.finditer(line, 0, start)
    )


# The scenario corpus plants defects on purpose: a case whose fixture is clean tests nothing, so
# its directory (this gate's sample set), not a pattern, is what stays out of the scan.
PLANTED = ("harness/scenarios/",)

#: This checkout, and the floor, per population: how many files git lists under the exclusions
#: above (`tracked`) and how many of them the sweep actually opened (`read`). Constants, not a
#: recount, so a path read as `./x` (or an empty index read) leaves every line unread and the count
#: falls here, not into `scrub clean`. Asked of this checkout, not a fixture.
#:
#: Measured 15 Dec: `{'tracked': 3231, 'read': 3119}`. Two floors because the two halves fail
#: apart: an index read that lists nothing empties `tracked`, an `is_file()` that refuses every
#: path empties `read` while `tracked` still counts the index. One sum would let a dead half hide
#: inside a live one. Slack 2 %, because the blindness each floor catches is *total* -- a broken
#: walk reads zero, not two -- so a share this size still reds on it while an ordinary commit's
#: added or deleted files stay green, which is the honest-edit cost `reader_floor.POLICY` refuses
#: to pay on a count floor whose blindness is one item.
TREE = Path(__file__).resolve().parents[2]
FLOOR_FILES = {"tracked": 3160, "read": 3050}


def cmd_scrub(a) -> int:
    files = gitutil.tracked_files()
    if files is None:
        return 0  # not a git checkout; nothing to scan
    findings = []
    tracked = sum(1 for rel in files if not rel.startswith(PLANTED))  # listed, before `is_file()`
    read = 0  # files opened, not paths listed: the floor counts what the pattern list saw
    for rel in files:
        if rel.startswith(PLANTED):
            continue  # a planted fixture, not prose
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
        read += 1
        for i, line in enumerate(text.splitlines(), 1):
            for label, rx in SCRUB_PATTERNS:
                m = rx.search(line)
                if m:
                    if label == "email" and emails.non_identifying(m.group()):
                        continue  # a reserved name or a synthetic fixture shape cannot identify
                    if label == "email" and "://" in line:
                        continue  # user:pass@host database URL
                    if label == "email" and CORPUS_STEM.search(line):
                        continue  # the corpus day's own stem
                    if label == "email" and DECORATOR.search(m.group()):
                        continue  # a pytest marker in a string, not an address
                    if label == "home path" and "/USER/" in line:
                        continue  # placeholder path
                    if label == "home path" and (
                        m.group() == POST_ROUTE or _in_url_path(line, m.start())
                    ):
                        continue
                    findings.append(f"{rel}:{i} [{label}] {line.strip()[:80]}")
    if refused_code := scrub_floor.refused({"tracked": tracked, "read": read}, FLOOR_FILES, TREE):
        return refused_code
    if findings:
        print("scrub: personal identifiers in tracked files:")
        for f in findings:
            print("  " + f)
        print(f"{len(findings)} finding(s); scrub before pushing public")
        return 1
    print("scrub clean")
    return 0
