"""Every docs/ path named by production code or tests resolves to a real file."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROOTS = ("backend/app", "backend/tests", "plugins", "frontend/src")
SUFFIXES = {".py", ".ts", ".svelte", ".toml", ".md"}
DOC = re.compile(r"(?<![\w/])docs/(?:adr/[\w.-]+|[A-Za-z0-9_./-]+\.md)")
SKIP = {"generated"}


def test_code_doc_paths_resolve() -> None:
    missing = []
    for root in ROOTS:
        for path in (ROOT / root).rglob("*"):
            if not path.is_file() or path.suffix not in SUFFIXES or SKIP & set(path.parts):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for number, line in enumerate(text.splitlines(), 1):
                for match in DOC.finditer(line):
                    cited = match.group(0).rstrip(".,;:)")
                    if not (ROOT / cited).exists():
                        missing.append(f"{path.relative_to(ROOT)}:{number}  {cited}")
    assert not missing, "\n".join(missing)
