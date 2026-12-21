"""The row contract, as code: what a telemetry line must carry, and what a null must explain.

Four rules, each with a test named after the accident it prevents:

1. **A null is not a zero.** A field the harness cannot see is `null` *and* named in `missing`.
   A `0` where nothing was measured prices a free cache read or an untested path as real.
2. **`missing` may not lie.** Naming a field that has a value, or leaving a null unnamed, is a
   contract violation -- that is how a reader learns to distrust the whole file.
3. **Content is not a field.** The required keys are counts and identifiers; there is no room for
   a prompt, a response, a file body or a secret, so a row cannot leak one by accident.
4. **The pin travels with the row set.** `pin()` records `(bytes, sha256_prefix)` of the exact file
   the rows came from, so an aggregate can be committed while the log never is, and `--check` can
   reprocess the same cut and fail when a deterministic number moved.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import platform
from pathlib import Path
from typing import Any

#: Bumped only when a reader would misread an older file. A 2 is an error, not a guess.
SCHEMA_VERSION = 1

#: A harness name we know how to *label*. Anything else is `unknown` -- counted, never guessed.
HARNESSES = frozenset({"pi", "claude-code", "codex", "receipts", "other"})

#: Who spent the turn. `operator` is the receipts row: a human or a lane that ran a guarded
#: command, which is the only trace a contributor who never opens an agent leaves behind.
ROLES = frozenset({"user", "assistant", "system", "operator"})

#: The four token counts a harness may expose. `cache_write` is absent on several, which is the
#: field that proves `null` + `missing` works rather than being decoration.
TOKEN_KEYS = ("input", "output", "cache_read", "cache_write")

#: Present in every row even when the value is null.
REQUIRED = ("schema", "source", "ts", "role", "missing")

#: Keys whose null must be explained in `missing`. `turn` is here because a rows-per-turn harness
#: and a rows-per-session one disagree about it, and that difference must be visible. `seconds` is
#: the one optional measure: a guarded run has a duration and no turn number, a turn has neither.
NULLABLE = ("tokens", "tool", "tool_ok", "lane", "turn", "seconds", "exit", "kit")

#: A token count a harness exposes but this file does not carry is named `tokens.<key>`: that is
#: how `cache_write` absent on one harness stays visible instead of becoming a 0.
TOKEN_MISSING = tuple(f"tokens.{k}" for k in TOKEN_KEYS)

#: Everything `missing` is allowed to name.
EXPLAINABLE = NULLABLE + TOKEN_MISSING

#: What identifies the producer of the rows. `host` and `user_hash` are hashes, never names.
SOURCE_KEYS = ("harness", "host", "user_hash", "session", "bytes", "sha256")

#: The pin format. 16 hex is enough to catch an edited file and too short to be a fingerprint of
#: anything else.
SHA_PREFIX = 16


def pin(path: Path) -> dict[str, Any]:
    """The exact cut the rows were read from: byte count and a sha256 prefix, nothing more."""
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()[:SHA_PREFIX]}


def digest(obj: Any) -> str:
    """A stable sha256 of a JSON value, so an aggregate can name its own shape."""
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()[:SHA_PREFIX]


def host_hash() -> str:
    """This machine, hashed. A second developer is a namespace, not a name."""
    return hashlib.sha256(platform.node().encode()).hexdigest()[:12]


def user_hash() -> str:
    """This account, hashed, so `--scope=me` and `--scope=repo` can be different reports."""
    return hashlib.sha256(getpass.getuser().encode()).hexdigest()[:12]


def _contradiction(row: dict[str, Any]) -> list[str]:
    """The row's `lane` against the branch spellings it carries; one row, one owner.

    `lane` outranks `branch` everywhere a report joins on it, and `MEMGUARD_LANE` lets a lane name
    itself anything, so a row claiming `lane: a` on `branch: lane/b` was attributed to whichever
    field the reader happened to trust. Neither field can be preferred here: the row says two
    things.
    """
    lane = row.get("lane")
    if not isinstance(lane, str) or not lane:
        return []
    rev = row.get("rev")
    branch = rev.get("branch") if isinstance(rev, dict) else None
    if not isinstance(branch, str) or not branch.startswith("lane/"):
        return []
    spelled = branch.removeprefix("lane/").split("/")[0].strip()
    return [] if not spelled or spelled == lane else [f"lane {lane!r} contradicts {branch!r}"]


def _label(row: dict[str, Any]) -> list[str]:
    """A `kit` the command it guarded does not name would be counted as adoption by any reader.

    The row cannot re-derive the witness (that needs `cmd`, and a command line carries paths), so
    it carries the boolean and this rule refuses to let a false one pass unremarked.
    """
    if row.get("kit") is None or row.get("kit_corroborated") is not False:
        return []
    return [f"kit {row.get('kit')!r} is a label: no command in the row invokes that verb"]


def fake_zeroes(row: dict[str, Any]) -> list[str]:
    """Token keys written as `0` while the row admits it could not measure them."""
    missing = set(row.get("missing") or ())
    tokens = row.get("tokens")
    if not isinstance(tokens, dict):
        return []
    return [k for k in TOKEN_KEYS if f"tokens.{k}" in missing and tokens.get(k) == 0]


def problems(row: dict[str, Any]) -> list[str]:
    """Every way this row breaks the contract, as short phrases. Empty means conforming."""
    if not isinstance(row, dict):
        return ["row is not an object"]
    out: list[str] = []
    absent = [k for k in REQUIRED if k not in row]
    out += [f"missing required key {k!r}" for k in absent]
    if row.get("schema") != SCHEMA_VERSION:
        out.append(f"schema is {row.get('schema')!r}, expected {SCHEMA_VERSION}")
    if row.get("role") not in ROLES:
        out.append(f"role {row.get('role')!r} is not one of {sorted(ROLES)}")
    out += _contradiction(row)
    out += _label(row)
    source = row.get("source")
    if not isinstance(source, dict):
        out.append("source is not an object")
    else:
        out += [f"source.{k!r} absent" for k in SOURCE_KEYS if k not in source]
        harness = source.get("harness")
        if harness is not None and harness not in HARNESSES:
            out.append(f"source.harness {harness!r} is not one of {sorted(HARNESSES)}")
    missing = row.get("missing")
    if not isinstance(missing, list):
        out.append("missing is not a list")
        missing = []
    # Rule 2, both directions: an unexplained null, and an explanation for a value.
    for key in NULLABLE:
        if key in row and row[key] is None and key not in missing:
            out.append(f"{key!r} is null but not named in missing")
        if key in row and row[key] is not None and key in missing:
            out.append(f"{key!r} is named in missing but has a value")
    tokens = row.get("tokens")
    if isinstance(tokens, dict):
        for key in TOKEN_KEYS:
            if key in tokens and tokens[key] is None and f"tokens.{key}" not in missing:
                out.append(f"tokens.{key} is null but not named in missing")
            named = f"tokens.{key}" in missing
            # A `0` named in `missing` is the zero rule's case, not this one: reporting both would
            # let a test pass on the wrong message, which is how a rule survives being deleted.
            if (
                tokens.get(key) is not None
                and named
                and not (tokens[key] == 0 and isinstance(tokens[key], int))
            ):
                out.append(f"tokens.{key} is named in missing but has a value")
    out += [
        f"missing names {k!r}, which is not a nullable field"
        for k in missing
        if k not in EXPLAINABLE
    ]
    # Rule 1: a zero where the row itself says it could not measure.
    out += [f"tokens.{k} is 0 while missing names it" for k in fake_zeroes(row)]
    return out
