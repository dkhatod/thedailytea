"""Regenerate `openapi.json` from the FastAPI app (docs/auth-and-api.md §10).

`make docs-openapi` runs this, then regenerates the TS client from the spec.
CI runs `make docs-drift` and fails on any diff, so a contributor who changes
an endpoint without regenerating gets a failure instead of a silent client
drift.

The app is built with a dead database URL: OpenAPI generation needs the
routes, not a connection, and nothing here may touch the network.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]

# Port 1: connection refused. Nothing in this script may connect.
DEAD_URL = "postgresql://user:pass@localhost:1/nodb"


def main() -> None:
    # Untyped dict, the same shape `tests/test_main.py` uses: pyrefly checks
    # the field values in the Settings validators, not here.
    base: dict = {"database_url": DEAD_URL, "secrets_key": "k" * 32}
    settings = Settings(**base)
    app = create_app(settings)
    spec = app.openapi()
    out = ROOT / "openapi.json"
    out.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
