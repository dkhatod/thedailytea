"""List the questions a delegated agent has asked and the manager has not answered.

A subagent cannot reach the UI, so it asks by appending a block to
`harness-local/questions.md`; the manager answers in `harness-local/answers.md` with the
same id. This prints what is still waiting, newest last, so a question never waits for a
report that arrives after the work is done.

    python scripts/questions.py            # open questions
    python scripts/questions.py --all      # every question and whether it is answered
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "harness-local" / "questions.md"
ANSWERS = ROOT / "harness-local" / "answers.md"
IDENT = re.compile(r"^##\s+(Q\d[A-Za-z0-9-]*)")


def blocks(path: Path) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    chunks = re.split(r"\n(?=##\s)", text)
    return [chunk.strip() for chunk in chunks if chunk.strip().startswith("##")]


def ident(block: str) -> str | None:
    match = IDENT.match(block.split("\n", 1)[0])
    return match.group(1) if match else None


def main(argv: list[str]) -> int:
    show_all = "--all" in argv
    answered = {ident(block) for block in blocks(ANSWERS)}
    rows = [(ident(block), block) for block in blocks(QUESTIONS)]
    rows = [(key, block) for key, block in rows if key]
    open_rows = [(key, block) for key, block in rows if key not in answered]
    shown = rows if show_all else open_rows
    if not shown:
        print("questions: none open")
        return 0
    for key, block in shown:
        state = "answered" if key in answered else "OPEN"
        print(f"[{state}] {block.split(chr(10), 1)[0].lstrip('# ').strip()}")
        for line in block.splitlines()[1:]:
            if line.strip().startswith("-"):
                print("   " + line.strip())
        print()
    print(f"questions: {len(open_rows)} open, {len(rows) - len(open_rows)} answered")
    return 1 if open_rows else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
