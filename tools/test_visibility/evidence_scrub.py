"""Scrub digest-bound run evidence at finalize, before summary publish.

Federation step 3: verify.yml uploads the per-run files ``raw_digest``
binds (events, manifest, native JUnit, child logs) so a downloaded run
dir re-ingests to the published verdict instead of degrading to unknown.
Native JUnit failure text and child stdout/stderr can carry tokens,
absolute home paths and item body text, so they are scrubbed here --
once, before the summary digest is computed -- and the same scrubbed
bytes are the local evidence, the digest input and the uploaded
artifact. Scrubbing a copy at upload time instead would change
digest-bound bytes after publish and break that binding.

Scope mirrors ``raw_digest`` exactly: top-level files in ``native/`` and
``logs/``. Only ``native/pytest.xml`` gets XML-aware treatment; its
structural attributes and tags are the verdict authority and must not
change (counts, testcase keys and outcomes survive verbatim). Testcase
``classname``/``name`` are left alone: they are node identifiers already
carried by events nodeids, and rewriting them would break junit_key
matching against discovered tests.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from contextlib import suppress
from pathlib import Path

# Same bound as lake samples and plugin failure excerpts: only a short
# scrubbed prefix of any message body survives onto an uploaded surface.
_BODY_CAP = 120


# Path/secret patterns mirror lake_ingest's canonical helpers (the same
# copies pytest_plugin carries as its fallback). They are duplicated here
# rather than imported: lake_ingest pulls the vitest ingest chain, which
# a pytest observer run must not load before auto-ingest (test_cli_split
# pins that isolation). test_visibility_secrecy cross-checks these copies
# against the canonical patterns so the homes cannot drift apart silently.
_FILE_URL_RE = re.compile(r"file://+(?:[^\s/'\"()\[\]]+/)+([^\s/'\"()\[\]]+)")
_WIN_PATH_RE = re.compile(r"(?<![\w.:/])[A-Za-z]:\\(?:[^\s\\/'\"()\[\]]+\\)+([^\s\\/'\"()\[\]]+)")
_ABS_PATH_RE = re.compile(r"(?<![\w.:/])/(?:[^\s/'\"()\[\]]+/)+([^\s/'\"()\[\]]+)")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{2,}(?:\.[A-Za-z0-9_-]{2,}){1,2}\b")
_GH_TOKEN_RE = re.compile(
    r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{8,}\b|\bgithub_pat_[A-Za-z0-9_]{8,}\b"
)
_SK_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+\S+")
_SECRET_KV_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|"
    r"auth[_-]?token|credentials?|private[_-]?key)\s*[:=]\s*\S+"
)


def _scrub_paths(text: str) -> str:
    text = _FILE_URL_RE.sub(lambda match: match.group(1), text)
    text = _WIN_PATH_RE.sub(lambda match: match.group(1), text)
    return _ABS_PATH_RE.sub(lambda match: match.group(1), text)


def _redact_secrets(text: str) -> str:
    """Replace token-shaped strings (JWTs, gh*/sk-* keys, Bearer, key=value)."""
    text = _JWT_RE.sub("<redacted>", text)
    text = _GH_TOKEN_RE.sub("<redacted>", text)
    text = _SK_RE.sub("<redacted>", text)
    text = _BEARER_RE.sub("Bearer <redacted>", text)
    return _SECRET_KV_RE.sub(r"\1=<redacted>", text)


def _scrub_text(text: str) -> str:
    return _redact_secrets(_scrub_paths(text))


def _bounded(text: str) -> str:
    return _scrub_text(text)[:_BODY_CAP]


def _bounded_message(text: str) -> str:
    return re.sub(r"\s+", " ", _scrub_text(text)).strip()[:_BODY_CAP]


def _scrub_lines(content: str) -> str:
    return "\n".join(_bounded(line) for line in content.split("\n"))


def _scrub_native(path: Path) -> None:
    try:
        tree = ET.parse(path)  # noqa: S314 - locally generated JUnit
    except (OSError, ET.ParseError):
        # Already unreadable as JUnit (the summary will say so); still
        # bound/redact the bytes so a raw upload cannot leak either.
        with suppress(OSError):
            content = path.read_text(encoding="utf-8", errors="replace")
            path.write_text(_scrub_lines(content), encoding="utf-8")
        return
    root = tree.getroot()
    for element in root.iter():
        if element.tag in {"failure", "error"}:
            if "message" in element.attrib:
                element.attrib["message"] = _bounded_message(element.attrib["message"])
            if element.text:
                element.text = _bounded(element.text)
        elif element.tag in {"system-out", "system-err"}:
            if element.text:
                element.text = _bounded(element.text)
        elif element.tag == "testcase" and element.attrib.get("file"):
            element.attrib["file"] = Path(element.attrib["file"]).name
    payload = ET.tostring(root, encoding="unicode")
    path.write_text('<?xml version="1.0" encoding="utf-8"?>\n' + payload, encoding="utf-8")


def _scrub_log(path: Path) -> None:
    content = path.read_text(encoding="utf-8", errors="replace")
    path.write_text(_scrub_lines(content), encoding="utf-8")


def scrub_run_evidence(run_path: Path) -> None:
    """Scrub native/pytest.xml and top-level logs under ``run_path`` in place.

    Deterministic and idempotent (redaction, basename and the length cap
    are fixed points), so scrubbing twice changes no bytes and the
    digest published over the first scrub remains stable.
    """
    native = run_path / "native" / "pytest.xml"
    if native.is_file():
        with suppress(Exception):
            _scrub_native(native)
    logs = run_path / "logs"
    if logs.is_dir():
        for path in sorted(logs.iterdir()):
            if path.is_file():
                with suppress(Exception):
                    _scrub_log(path)
