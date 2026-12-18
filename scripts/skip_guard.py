"""Which skipped tests make a gate NOT MEASURED, and which are honest private-material guards.

Measured 18 Dec (SELF-IMPROVE rot #9, review-edition-api-leak-1): `make verify-changed` without
`TEST_DATABASE_URL` exited 0 and printed green — 44 passed, 20 skipped — while the 19 selected
`test_edition_api.py` DB tests skipped invisibly. A gate that treats a skipped owning test as a
pass is a false-green oracle, the same failure class as a blind gate.

The rule is narrow and data-only; the readers (`verify_changed.py` over the observed run's
`test_results` rows, `land_check.py` over junit `<skipped>` elements) pass rows here:

1. **xfail is skipped by design** — `reason_code == "xfail"` never refuses and is not counted in
   `skipped`.
2. **A required environment is not optional.** A skip reason naming an environment variable (an
   upper-case `NAME_WITH_UNDERSCORES` token such as `TEST_DATABASE_URL` or `DATABASE_URL`) is
   a skip of tests the gate was supposed to own and cannot run here: refuse — exit 2 NOT MEASURED
   naming the file(s), the skip reason and the variable(s) to set. This holds whether one test or
   every test in the file skipped.
3. **A selected file whose tests all skipped measured nothing.** That is allowed only when every
   skip reason names absent private material (`PRIVATE_MATERIAL_MARKERS`: the
   `harness-local/` corpus/showcase/reel/label/model assets and the measured live day — the
   `requires_private_material` guards a fresh clone carries, from `fresh-clone-corpus-red-1`).
   Any other whole-file skip — a missing model runtime, an unknown dependency — refuses.
4. **A selected file with no test result rows** was not measured and refuses.
5. **A partial skip for a non-env, non-private reason** (a dirty-wall baseline, a corpus-day
   state inside a file whose other tests ran) is reported in the counts and does not refuse.

Both readers share the sentence builder so the refusal reads the same in `verify-changed` and
`land-suite`.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: An environment variable named in a skip reason: at least one underscore, all upper case, so
#: `TEST_DATABASE_URL` and `DATABASE_URL` match while `harness-local/` and `ADR-0141` do not.
ENV_NAME_RE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")

#: Skip reasons whose absence is untracked private material: a fresh clone legitimately skips
#: these whole files, and the brief keeps them green-allowed. An explicit allowlist, not a guess:
#: the `requires_private_material` reasons from `fresh-clone-corpus-red-1` plus the existing
#: `pytest.skip` corpus guards phrased in the tree.
PRIVATE_MATERIAL_MARKERS = (
    "private material",
    "private corpus",
    "private capture",
    "private nights",
    "private real",
    "private eye study",
    "captured corpus",
    "captured live corpus",
    "measured corpus",
    "nightly corpus",
    "open corpus",
    "corpus day",
    "corpus night",
    "corpus has no day",
    "corpus is not local",
    "showcase definition",
    "showcase corpus day",
    "the reel is not here",
    "anilist label file",
    "the live day",
    "harness-local/",
)

#: How many files/reasons a single refusal sentence names before it counts the rest.
NAMED = 4


@dataclass(frozen=True)
class Audit:
    """What one run's rows say: the counts and the refusal sentence ("" when allowed)."""

    measured: bool
    passed: int
    failed: int
    skipped: int
    refusal: str


@dataclass(frozen=True)
class Skip:
    """One skipped test, from the lake row or a junit `<skipped>` element."""

    file: str
    reason: str
    reason_code: str = "skip"


def env_names(reason: str | None) -> tuple[str, ...]:
    """The environment variables a skip reason names, in order and deduped."""
    if not reason:
        return ()
    found: list[str] = []
    for name in ENV_NAME_RE.findall(reason):
        if name not in found:
            found.append(name)
    return tuple(found)


def is_private_material(reason: str | None) -> bool:
    """Whether the reason names absent private material (a legitimate whole-file guard)."""
    text = (reason or "").lower()
    return any(marker in text for marker in PRIVATE_MATERIAL_MARKERS)


def _norm(path: str) -> str:
    return str(path).replace("\\", "/").removeprefix("./")


def _said(parts: Sequence[str]) -> str:
    shown = "; ".join(parts[:NAMED])
    if len(parts) > NAMED:
        shown += f"; and {len(parts) - NAMED} more"
    return shown


def env_refusal(skips: Sequence[Skip]) -> str:
    """The sentence for skips that name a missing required environment, or ""."""
    grouped: dict[tuple[str, str], int] = {}
    for one in skips:
        if not env_names(one.reason):
            continue
        key = (_norm(one.file), one.reason)
        grouped[key] = grouped.get(key, 0) + 1
    if not grouped:
        return ""
    parts = []
    for (file_name, reason), count in grouped.items():
        many = f" ({count} tests)" if count > 1 else ""
        parts.append(f'{file_name}{many} — "{reason}" — set {" or ".join(env_names(reason))}')
    return "skipped tests name a missing required environment: " + _said(parts)


def _skip_of(row: Mapping[str, Any], file: str = "") -> Skip | None:
    if row.get("outcome") != "skipped":
        return None
    code = str(row.get("reason_code") or "")
    if code == "xfail":
        return None
    return Skip(
        file=str(row.get("file") or file),
        reason=str(row.get("skip_reason") or ""),
        reason_code=code or "skip",
    )


def _match(
    rows_by_file: Mapping[str, Sequence[Mapping[str, Any]]], expected: str
) -> list[Mapping[str, Any]]:
    """The rows for one selected file: exact path, else the one suffix the two sides share."""
    if expected in rows_by_file:
        return list(rows_by_file[expected])
    for key, rows in rows_by_file.items():
        if key and (key.endswith("/" + expected) or expected.endswith("/" + key)):
            return list(rows)
    return []


def audit_rows(
    rows_by_file: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    expected: Sequence[str] = (),
) -> Audit:
    """The audit of one observed run's per-file rows (rule 1-5 in the module docstring)."""
    files: dict[str, list[Mapping[str, Any]]] = {}
    for raw_key, rows in rows_by_file.items():
        files.setdefault(_norm(raw_key), []).extend(rows)
    wanted = [_norm(one) for one in expected]
    matched: dict[str, list[Mapping[str, Any]]] = {one: _match(files, one) for one in wanted}

    passed = failed = skipped = 0
    skips: list[Skip] = []
    for file_name, rows in files.items():
        for row in rows:
            outcome = str(row.get("outcome") or "")
            if outcome == "passed":
                passed += 1
            elif outcome == "failed":
                failed += 1
            one = _skip_of(row, file_name)
            if one is not None:
                skipped += 1
                skips.append(one)
    refusal = env_refusal(skips)
    if refusal:
        return Audit(True, passed, failed, skipped, refusal)

    empty = [one for one in wanted if not matched[one]]
    if empty:
        sentence = "selected test file(s) produced no test result: " + _said(empty)
        return Audit(True, passed, failed, skipped, sentence)

    unexplained: list[str] = []
    for one in wanted:
        rows = matched[one]
        effective = 0
        reasons: list[str] = []
        for row in rows:
            outcome = str(row.get("outcome") or "")
            skip = _skip_of(row, one)
            if outcome in ("passed", "failed"):
                effective += 1
            elif skip is not None:
                effective += 1
                reasons.append(skip.reason)
        if effective and len(reasons) == effective and not all(map(is_private_material, reasons)):
            bad = [reason for reason in reasons if not is_private_material(reason)] or reasons
            unexplained.append(f'{one} — "{bad[0]}"')
    if unexplained:
        sentence = (
            "selected test file(s) measured nothing — every test skipped and no private-material"
            " guard explains it: " + _said(unexplained)
        )
        return Audit(True, passed, failed, skipped, sentence)
    return Audit(True, passed, failed, skipped, "")


def junit_refusal(root: ET.Element) -> str:
    """The env-required refusal for junit `<skipped>` messages, or "" (land-suite's reader).

    Only the env rule applies here: a whole-suite run legitimately carries whole-file private
    guards and its skipped count is reported in the receipt; a skip naming a required env var is
    the false-green shape and refuses.
    """
    skips: list[Skip] = []
    for case in root.iter("testcase"):
        child = case.find("skipped")
        if child is None:
            continue
        if "xfail" in str(child.get("type") or "").lower():
            continue
        reason = child.get("message") or (child.text or "")
        where = case.get("file") or case.get("classname") or case.get("name") or "(unknown)"
        skips.append(Skip(file=str(where), reason=str(reason).strip()))
    return env_refusal(skips)
