#!/usr/bin/env python3
"""Check the current change, report friction privately, or replay a regression."""

import argparse
import sys
from pathlib import Path

import env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="inspect changed engineering boundaries")
    check.add_argument("--base", metavar="COMMIT", help="compare against this Git revision")
    check.add_argument("--fail-on-seam", action="store_true", help="enforce seam checks")
    commands.add_parser("scrub", help="scan tracked files for personal identifiers")
    friction = commands.add_parser(
        "friction", help="send one private observation to the maintainer"
    )
    friction.add_argument("summary", help="obstacle → cost → smallest fix; no private data")
    corpus = commands.add_parser("corpus", help="inspect or replay regression scenarios")
    scenarios = corpus.add_subparsers(dest="corpus_cmd", required=True)
    scenarios.add_parser("list")
    scenarios.add_parser("show").add_argument("id")
    scenarios.add_parser("run")
    args = parser.parse_args()
    env.configure(Path(__file__).resolve().parents[2])
    try:
        if args.command == "check":
            from seams import cmd_check

            return cmd_check(args)
        if args.command == "scrub":
            from scrub import cmd_scrub

            return cmd_scrub(args)
        if args.command == "friction":
            from friction import cmd_friction

            return cmd_friction(args)
        from corpus import cmd_corpus

        return cmd_corpus(args)
    except (ValueError, OSError) as err:
        print(f"[error] {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
