"""The toy's one instrument: print a count, or refuse an input that is not one.

`harness/core/selftest.py` grades it: a valid input answers with a value, an invalid one refuses
by name. Nothing here imports the harness, which is the whole point — the toy is not this repo.
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", help="the count to print")
    args = parser.parse_args(argv)
    if args.n is None or not str(args.n).isdigit():
        print("NOT MEASURED (no count: pass --n <digits>)")
        return 1
    print(f"toy count: {args.n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
