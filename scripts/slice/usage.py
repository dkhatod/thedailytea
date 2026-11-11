"""A flag that means "tell me what you do" must never do the thing (TASK-DK0352).

`build.py --help` ran the default synthetic build and rewrote ignored output, costing a reviewer a
rewrite. A script's help is a question about the program; it is answered before the program starts,
and an argument the program does not know stops it before it writes anything.
"""

from __future__ import annotations

import sys


def asked_for_help(argv: list[str]) -> bool:
    return any(one in {"-h", "--help"} for one in argv)


def say_help(name: str, usage: str) -> int:
    """Print the usage line(s) and exit 0. The caller returns this immediately."""
    print(f"usage: {name} {usage}".rstrip())
    return 0


def unknown(argv: list[str], known: set[str], *, name: str) -> int | None:
    """Exit 2 naming an argument this script does not know, having written nothing."""
    for one in argv:
        if one.startswith("-") and one not in known:
            print(f"{name}: unknown argument {one!r}", file=sys.stderr)
            return 2
    return None
