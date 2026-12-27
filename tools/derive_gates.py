"""Gate-step wrappers shared by manifest check/commit and rederive integration flows.

Kept out of derive_manifest so its ownership manifest stays within the 700-line ceiling; each
wrapper runs the owning tool gate and reports its line through `rederive._say`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import rederive  # noqa: E402  # pyrefly: ignore[missing-import] - canonical log line


def openapi_codegen(root: Path, *, write: bool) -> int:
    from tools import openapi_codegen as gate

    code, detail = gate.run(root, check=not write)
    rederive._say("openapi codegen", detail)
    return code


def schema_doc(root: Path, *, write: bool) -> int:
    from tools import schema_doc as gate

    code, detail = gate.run(root, check=not write, fresh=True)
    rederive._say("schema doc", detail)
    return code
