#!/usr/bin/env python3
"""The Daily Tea agentic harness CLI. Local-first, model/editor agnostic.

Commands:
  capture   Append a failure/lesson/success/note to the inbox.
  recall    Surface relevant rules and unpromoted captures for a domain.
  use       Record that a recalled capture was actually applied.
  digest    Summarise the inbox over a time window.
  promote   List candidates, or accept one by key.
  rules     List or show promoted rules.
  check     Scan for seam touches; intended for pre-commit.
            --task/--fail-on-seam enforce the recall gate (see README).
  scrub     Scan tracked files for personal identifiers (home paths,
            hostnames, tokens, emails). Default pre-public-branch gate.
  task      Manage tasks (new, update, list, show).
  corpus    Manage the failure corpus (list, show, run).

One responsibility per module; this one is the entry point. It resolves the
harness's root from its own location, hands it to `env`, and dispatches the
parsed command to the module that owns it.
"""

# ruff: noqa: E402  -- the bootstrap below has to run before the imports, so every
# import in this file necessarily follows a statement.
from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

# Siblings live beside this file. Running it as a script puts this directory on
# sys.path already; loading the file by path (as the reliability tests do) does not.
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import cli
import env
import inbox
from corpus import cmd_corpus
from digest import cmd_digest
from recall import cmd_recall
from record import cmd_capture, cmd_resolve, cmd_use
from rules import cmd_promote, cmd_rules
from scrub import cmd_scrub
from seams import cmd_check
from tasks import cmd_task

# A command runs against the checkout it was started from: one root, resolved once.
env.configure(Path(__file__).resolve().parents[2])

HANDLERS: dict[str, Callable[[Any], int]] = {
    "capture": cmd_capture,
    "recall": cmd_recall,
    "use": cmd_use,
    "resolve": cmd_resolve,
    "digest": cmd_digest,
    "promote": cmd_promote,
    "rules": cmd_rules,
    "check": cmd_check,
    "scrub": cmd_scrub,
    "task": cmd_task,
    "corpus": cmd_corpus,
}

# `harness/tests/test_reliability.py` loads this file by path and patches these
# five names to count inbox reads, so they stay reachable from this namespace.
_iter_inbox = inbox.iter_inbox
_load_promoted = inbox.load_promoted
_occurrence_stats = inbox.occurrence_stats
_resolved_keys = inbox.resolved_keys
_usage_stats = inbox.usage_stats


def main() -> int:
    a = cli.build_parser().parse_args()
    try:
        return HANDLERS[a.cmd](a) or 0
    except (ValueError, OSError) as err:
        print(f"[error] {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
