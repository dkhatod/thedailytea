"""`harness scrub` and names that cannot identify a person.

RFC 2606 §2-3 (1999) reserves the top-level names `.test`, `.example` and `.invalid`
plus `example.com/.net/.org`; RFC 6761 §6 keeps them for tests and documentation.
Nothing under such a name can resolve, so an address there is not an identifier --
which is exactly why fixtures use one. The exemption is the *domain*, so a real
address that merely spells or contains a reserved name still fails.
"""

import contextlib
import re
from collections.abc import Iterator
from pathlib import Path

from harness.core.proc import Ran  # pyrefly: ignore[missing-import]
from harness.core.proc import run as proc_run  # pyrefly: ignore[missing-import]
from harness.tests.scrub_support import run  # pyrefly: ignore[missing-import]

# The dirty addresses below are built by `+` concatenation for the same reason
# DIRTY_FILE is: scrub scans this file too. The reserved ones are literal, so a
# `make verify-docs` on this tree also proves the exemption on real files.
RESERVED_ADDRESSES = (
    "impact@test.invalid",
    "x@example.com",
    "y@example.org",
    "z@example.net",
    "a@docs.example",
    "b@fixture.test",
    "c@host.invalid",
    "d@host.localhost",
    "impact@not-test.invalid",
)
# One reserved *label* inside a real domain, or a domain that merely looks like
# one, is not reserved: the whole final label has to be one of the reserved names.
NEAR_MISS_ADDRESSES = (
    "someone@" + "real-domain.com",
    "impact@" + "test.invalid.evil.com",
    "impact@" + "notexample.com",
    "impact@" + "example.com.evil.org",
)


@contextlib.contextmanager
def scanned(git_repo: Path, name: str, text: str) -> Iterator[Ran]:
    """Scan a tracked note, then put the shared fixture repo back as it was."""
    note = git_repo / "notes" / name
    note.parent.mkdir(parents=True, exist_ok=True)
    try:
        note.write_text(text)
        rel = f"notes/{name}"
        added = proc_run(("git", "add", rel), cwd=git_repo)
        assert added.code == 0, added.stderr
        yield run(git_repo, "scrub")
    finally:
        # Not asserted: the note may never have been added, and the scan's own result is the
        # evidence this fixture owes its caller.
        proc_run(("git", "rm", "-q", "-f", f"notes/{name}"), cwd=git_repo)
        note.unlink(missing_ok=True)


def _flagged_lines(r: Ran) -> set[int]:
    """The line numbers scrub reported as `[email]` findings."""
    return {int(m.group(1)) for m in re.finditer(r"^  \S+?:(\d+) \[email\]", r.stdout, re.M)}


def test_reserved_domains_are_not_identifiers(git_repo: Path) -> None:
    """A name under a reserved domain can never resolve, so it is not personal."""
    with scanned(git_repo, "reserved.md", "\n".join(RESERVED_ADDRESSES) + "\n") as r:
        assert r.code == 0, r.stdout + r.stderr
        assert _flagged_lines(r) == set(), r.stdout


def test_near_miss_domains_still_flag(git_repo: Path) -> None:
    """A reserved label inside a real domain is not a reserved domain."""
    lines = "\n".join(NEAR_MISS_ADDRESSES) + "\n"
    with scanned(git_repo, "near-miss.md", lines) as r:
        assert r.code == 1, r.stdout + r.stderr
        assert _flagged_lines(r) == set(range(1, len(NEAR_MISS_ADDRESSES) + 1)), r.stdout
