"""Query a worker-owned performance recorder without opening its DuckDB file."""

from __future__ import annotations

import argparse
import json
import socket
from pathlib import Path
from typing import Any


def query_report(path: Path, job_id: str) -> dict[str, Any]:
    """Return the fixed report for a job over the owner's local socket."""
    if not job_id.isascii() or not job_id.isdecimal() or len(job_id) > 20:
        raise ValueError("job ID must be a decimal integer")
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(3)
        client.connect(str(path))
        payload = {"command": "report", "job_id": job_id}
        client.sendall(json.dumps(payload, separators=(",", ":")).encode() + b"\n")
        response = bytearray()
        while not response.endswith(b"\n"):
            part = client.recv(65536)
            if not part:
                raise ConnectionError("recorder closed without a complete response")
            response.extend(part)
            if len(response) > 1024 * 1024:
                raise ValueError("recorder response exceeds limit")
    result = json.loads(response)
    if not isinstance(result, dict):
        raise ValueError("invalid recorder response")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", type=Path, help="path to the worker recorder socket")
    parser.add_argument("job_id", help="numeric compose job ID")
    args = parser.parse_args()
    print(json.dumps(query_report(args.socket, args.job_id), separators=(",", ":")))  # noqa: T201


if __name__ == "__main__":
    main()
