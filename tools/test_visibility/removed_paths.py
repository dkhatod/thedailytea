"""Deleted-path attribution: a removed test file is a leaf and needs no surviving import namer."""

from __future__ import annotations

from tools.test_visibility.selector_common import _is_test_file


def deletion_sentence(removed: list[str], limit: int) -> str:
    """The deletion fallback sentence, or `""` when only deleted test leaves remain.

    A test file is loaded by pytest by its path, not imported, so deleting one needs no surviving
    namer: no statement can break on a path nothing named. A deleted non-test module keeps the
    fallback, and a deleted test a survivor still names was already seeded by the namer rungs.
    """
    needing_namer = [path for path in removed if not _is_test_file(path)]
    if not needing_namer:
        return ""
    return (
        f"deletion: {', '.join(needing_namer[:limit])} is gone and no import statement names it,"
        " so nothing here reaches it"
    )
