"""The compose bench's pure half: median, band, hashes, record shape and the re-date rule.

No database, no argparse, no I/O beyond `write_record`: `scripts/probes/compose_bench.py`
owns the CLI and the throwaway database, this module owns every number it reports, so
`scripts/tests/test_compose_bench.py` proves them without Postgres.

`share_pct` is 100 x family median / compose median, one decimal -- the `compose-families`
report's own arithmetic (`reports_sql/families.py`), so the pin's share and the lake's share are
one number. `edition_items_sha256` is order-sensitive over the printed rows.
`normalize_page_plan` replaces the edition id and every edition-derived `cut_id` with content
digests, so two runs that print the same paper compare equal.

**What is deterministic and what is the machine.** Everything `summarize` and `build_record`
write is a function of the summary, the pool and the machine -- there is no clock-derived field
in the committed record (the run's wall time lives in the per-run JSON under
`harness-local/performance/bench/`). `profile`, `workers` and `cores` are the machine facts: the
capacity profile the run was on, the width the `auto` worker knob resolved to under that rung
(`resolve_workers`), and the cores it started from. Two runs on two machines therefore differ
in exactly those three keys and nowhere else in the pinned numbers.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

SCHEMA = "tdt.bench.v2"
POOL_MAGIC = "-- tdt-bench-pool v1"
SNAPSHOT_RE = re.compile(r"^-- snapshot_at:\s*(\S+)\s*$")
HEADER_RE = re.compile(r"^-- ([a-z_]+):\s*(.*?)\s*$")
DEFAULT_RECORD = ROOT / "harness" / "perf" / "bench.json"
MIN_N = 5
BAND = 0.05
#: The eight family stages of the perf-loop design §1a; missing ones record `measured: false`.
FAMILY_STAGES = (
    "compose.facts",
    "compose.editorial",
    "compose.templates",
    "compose.arrangements",
    "compose.crowns",
    "compose.axes_trials",
    "compose.settle_pinned",
    "compose.critic",
)


class Refusal(Exception):
    """A fact was not measured. The CLI prints it and exits 2; nothing is written."""


# ---------------------------------------------------------------------------- pure summariser


def median(values: Sequence[float]) -> float:
    """The median (the middle, or the mean of the two middles), never the mean."""
    if not values:
        raise Refusal("no values to take a median of")
    return float(statistics.median(float(v) for v in values))


def band(value: float, reference: float, tolerance: float = BAND) -> dict[str, Any]:
    """Whether `value` sits inside `reference`'s 5 % band, and by how much it moved."""
    delta = value - reference
    if reference == 0:
        delta_pct = 0.0 if value == 0 else float("inf")
        within = value == 0
    else:
        delta_pct = 100.0 * delta / reference
        within = abs(delta) <= abs(reference) * tolerance
    return {
        "value": value,
        "reference": reference,
        "delta_ms": delta,
        "delta_pct": round(delta_pct, 3),
        "band_pct": round(tolerance * 100.0, 3),
        "within": within,
    }


def _cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
        )
    return str(value)


def edition_items_sha256(rows: Iterable[Sequence[Any]]) -> str:
    """The printed rows' identity: order matters, JSON key order does not."""
    blob = [[_cell(value) for value in row] for row in rows]
    canonical = json.dumps(blob, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


_CUT_TOKEN = re.compile(r"(?<=cut\.)[0-9a-f]{16}")


def normalize_page_plan(plan: Mapping[str, Any], swaps: Mapping[str, str] | None = None) -> Any:
    """The plan with its edition-derived identities replaced by stable ones.

    `body_cut.cut_id` hashes the `edition_id`, so two runs that print the same paper differ in
    the edition id and every cut id -- and cut ids also appear embedded in number keys
    (`item.<id>.cut.<cut_id>.total`, pages' primitive numbers, ledger dict keys). A printed
    body's cut id becomes a digest of that body without the volatile fields (`cut_id`,
    `edition_id`, `total_number`, `printed_number`); the edition id becomes `edition`. A cut id
    only the ledger mentions (a candidate the walk priced but never printed) has no body to
    digest, so it becomes a digest of the (key, value) pairs it appears in with the token
    masked. Everything else is kept, so a page that moved still changes the digest.
    """
    if swaps is None:
        swaps = _printed_swaps(plan)
    known = dict(swaps)
    masked = _rewrite(dict(plan), known)
    known.update(_ledger_swaps(masked))
    return _rewrite(dict(plan), known)


def _printed_swaps(plan: Mapping[str, Any]) -> dict[str, str]:
    swaps: dict[str, str] = {}
    edition = plan.get("edition_id")
    if edition is not None:
        swaps[str(edition)] = "edition"
    bodies = plan.get("printed_bodies")
    if isinstance(bodies, Mapping):
        for body in bodies.values():
            if not isinstance(body, Mapping):
                continue
            cut_id = body.get("cut_id")
            if not isinstance(cut_id, str):
                continue
            stable = {
                key: value
                for key, value in body.items()
                if key not in ("cut_id", "edition_id", "total_number", "printed_number")
            }
            payload = json.dumps(stable, sort_keys=True, separators=(",", ":"), default=str)
            swaps[cut_id] = f"cut:{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]}"
    return swaps


def _mask(value: Any, token: str, mask: str) -> Any:
    if isinstance(value, str):
        return value.replace(token, mask)
    if isinstance(value, Mapping):
        return {str(k).replace(token, mask): _mask(v, token, mask) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask(v, token, mask) for v in value]
    return value


def _ledger_swaps(normalized: Any) -> dict[str, str]:
    """Stable ids for cut tokens no printed body carried: digest their ledger context."""
    contexts: dict[str, list[str]] = {}
    stack: list[tuple[Any, str]] = [(normalized, "")]
    while stack:
        node, _path = stack.pop()
        if isinstance(node, Mapping):
            for key, value in node.items():
                text = str(key)
                for token in _CUT_TOKEN.findall(text):
                    masked_key = text.replace(token, "<CUT>")
                    masked_value = json.dumps(
                        _mask(value, token, "<CUT>"),
                        sort_keys=True,
                        separators=(",", ":"),
                        default=str,
                    )
                    contexts.setdefault(token, []).append(f"{masked_key}={masked_value}")
                stack.append((value, ""))
        elif isinstance(node, (list, tuple)):
            for value in node:
                stack.append((value, ""))
        elif isinstance(node, str):
            for token in _CUT_TOKEN.findall(node):
                contexts.setdefault(token, []).append("value:" + node.replace(token, "<CUT>"))
    return {
        token: "cut:"
        + hashlib.sha256(
            json.dumps(sorted(set(parts)), separators=(",", ":")).encode("utf-8")
        ).hexdigest()[:16]
        for token, parts in contexts.items()
    }


def _rewrite(node: Any, swaps: Mapping[str, str]) -> Any:
    tokens = sorted(swaps, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(token) for token in tokens)) if tokens else None

    def rewrite(text: str) -> str:
        if pattern is None:
            return text
        return pattern.sub(lambda match: swaps[match.group(0)], text)

    if isinstance(node, str):
        return rewrite(node)
    if isinstance(node, Mapping):
        return {rewrite(str(key)): _rewrite(value, swaps) for key, value in node.items()}
    if isinstance(node, (list, tuple)):
        return [_rewrite(value, swaps) for value in node]
    return node


def canonical_plan(plan: Mapping[str, Any]) -> bytes:
    return json.dumps(
        normalize_page_plan(plan), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def page_plan_digest(plan: Mapping[str, Any]) -> tuple[int, str]:
    """`(normalized_bytes, sha256)` of one frame's normalised page plan."""
    blob = canonical_plan(plan)
    return len(blob), hashlib.sha256(blob).hexdigest()


def frames_plan_digest(plans: Mapping[str, Mapping[str, Any]]) -> tuple[int, str]:
    """The same for every frame of one issue, keyed by `frame_id`.

    The swap table is built across all frames first: a cut printed in one frame is named in the
    shared ledger, and it must normalise to the same id in both.
    """
    swaps: dict[str, str] = {}
    for plan in plans.values():
        swaps.update(_printed_swaps(plan))
    blob = json.dumps(
        {frame: normalize_page_plan(plan, swaps) for frame, plan in sorted(plans.items())},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return len(blob), hashlib.sha256(blob).hexdigest()


def summarize(issues: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The bench's numbers from per-issue measurements.

    Each issue carries `compose_ms`, `stage_ms` (stage -> ms for that job), and the page-side
    identity (`edition_items_sha256`, `edition_items_rows`, `page_plan_bytes`,
    `page_plan_sha256`). Median compose, family medians and `share_pct` of the compose median
    (100 x family median / compose median, one decimal -- the report's arithmetic), and the
    last issue's page-side identity (`rows` and `normalized_bytes` are that issue's, never a
    sum or a mean; `per_issue_sha256` carries every issue's digest beside them).
    """
    if not issues:
        raise Refusal("no issues to summarise")
    n = len(issues)
    compose = [float(issue["compose_ms"]) for issue in issues]
    p50 = median(compose)
    families: dict[str, dict[str, Any]] = {}
    for stage in FAMILY_STAGES:
        seen = [
            float(issue["stage_ms"][stage])
            for issue in issues
            if stage in (issue.get("stage_ms") or {})
        ]
        if len(seen) == n:
            fam = median(seen)
            families[stage] = {
                "measured": True,
                "n": n,
                "median_ms": fam,
                "share_pct": round(100.0 * fam / p50, 1) if p50 else None,
            }
        elif seen:
            families[stage] = {
                "measured": False,
                "why": (
                    f"`{stage}` recorded in {len(seen)} of {n} issues — a share needs every issue"
                ),
            }
        else:
            families[stage] = {
                "measured": False,
                "why": (
                    f"no `{stage}` span in any of {n} issues — this tree records no family stage"
                ),
            }
    last = issues[-1]
    return {
        "n": n,
        "compose_ms": compose,
        "compose_p50_ms": p50,
        "families": families,
        "edition_items": {
            "sha256": last["edition_items_sha256"],
            "rows": last["edition_items_rows"],
            "per_issue_sha256": [issue["edition_items_sha256"] for issue in issues],
        },
        "page_plan": {
            "normalized_bytes": last["page_plan_bytes"],
            "sha256": last["page_plan_sha256"],
            "per_issue_sha256": [issue["page_plan_sha256"] for issue in issues],
        },
    }


def pool_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pool_snapshot_at(text: str) -> datetime:
    """The pool's `snapshot_at` header; no snapshot means no base to re-date from."""
    for line in text.splitlines():
        match = SNAPSHOT_RE.match(line)
        if match:
            try:
                parsed = datetime.fromisoformat(match.group(1))
            except ValueError as exc:
                raise Refusal(
                    f"pool snapshot_at is not an ISO timestamp: {match.group(1)!r}"
                ) from exc
            if parsed.tzinfo is None:
                raise Refusal("pool snapshot_at has no timezone; a naive stamp cannot be re-dated")
            return parsed
    raise Refusal(
        "pool has no `-- snapshot_at: <ISO UTC>` header — a raw snapshot ages and shrinks the "
        "pool; refusing rather than measuring less"
    )


def pool_header(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if line.startswith("BEGIN;"):
            break
        match = HEADER_RE.match(line)
        if match:
            out[match.group(1)] = match.group(2)
    return out


def redate_delta(snapshot_at: datetime, run_now: datetime) -> timedelta:
    """Shift every snapshot timestamp by this so relative ages to `now` are unchanged.

    **Measured deviation, kept as the *other* mechanism:** the bench pins the worker tick's clock
    to the pool's `snapshot_at`, so `run_now == snapshot_at` and this delta is zero — `redate_sql`
    is a no-op in a pinned run and is exercised pure here and in the tests. Re-dating to the wall
    clock instead was measured flaky (two runs 15 minutes apart moved every `page_plan` digest and
    issue 1's `edition_items` hash, because a shift across a local-midnight boundary moves
    `age_days`). It stays because `_seed_pool` takes the delta as its one rule, and a future
    unpinned mode must re-date rather than silently serve a stale snapshot.
    """
    return run_now - snapshot_at


def redate_sql(delta: timedelta) -> list[str]:
    """The three statements that re-date a loaded pool; empty when the shift is a no-op."""
    micros = int(delta.total_seconds() * 1_000_000)
    if abs(micros) < 1_000:
        return []
    interval = f"interval '{micros} microseconds'"
    return [
        f"UPDATE items SET created_at = created_at + {interval}",  # noqa: S608
        f"UPDATE item_versions SET fetched_at = fetched_at + {interval},"  # noqa: S608
        f" published_at = published_at + {interval}",
        "UPDATE item_versions SET payload = jsonb_set(payload, '{starts_at}',"  # noqa: S608
        f" to_jsonb((payload->>'starts_at')::timestamptz + {interval}))"
        " WHERE type = 'event' AND jsonb_typeof(payload->'starts_at') = 'string'"
        " AND pg_input_is_valid(payload->>'starts_at', 'timestamptz')",
    ]


def _pool_meta(snapshot_at: str, profile: str, sources: int, items: int) -> dict[str, Any]:
    return {
        "snapshot_at": snapshot_at,
        "profile": profile,
        "sources": sources,
        "items": items,
    }


def resolve_workers(cores: int, width: int | None) -> int:
    """The width the `auto` worker knob resolves to on this machine's capacity rung.

    `auto` asks for every core (`cores`); a profile that names a width (`laptop-shared` -> 2,
    `laptop-solo` -> 4) caps it, and a rung that names none (`ci`) caps nothing. This is the same
    resolution xdist's auto hook makes for `pytest -n auto` (`harness/core/capacity_profile.py`),
    so the record's `workers` and a receipt's clamped width are one number. The record carries
    this resolved width, never the word `auto`.
    """
    if cores < 1:
        raise Refusal(f"refusing: {cores!r} cores — a worker width needs at least one core")
    return cores if width is None else min(cores, max(1, int(width)))


def validate_record(record: Mapping[str, Any]) -> None:
    """A record without `n` (>= 5), a pool digest or the machine is refused, never written.

    The pin reads `profile` and `workers` to know whose band it compares against, so a hole there
    is a record C would compare across machines; refusing here is what keeps that from happening.
    """
    n = record.get("n")
    if not isinstance(n, int) or isinstance(n, bool) or n < MIN_N:
        raise Refusal(f"refusing to record: n={n!r} — the median needs at least {MIN_N} issues")
    sha = record.get("pool_sha")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise Refusal("refusing to record: no pool digest (`pool_sha`, 64 hex) to compare against")
    profile = record.get("profile")
    if not isinstance(profile, str) or not profile.strip():
        raise Refusal("refusing to record: no capacity `profile` — the band is calibrated per rung")
    workers = record.get("workers")
    if not isinstance(workers, int) or isinstance(workers, bool) or workers < 1:
        raise Refusal(f"refusing to record: workers={workers!r} — the resolved width is a count")


def build_record(
    summary: Mapping[str, Any],
    *,
    label: str,
    commit: str,
    pool_sha: str,
    pool: Mapping[str, Any],
    warmup: int,
    profile: str,
    workers: int,
    cores: int,
) -> dict[str, Any]:
    """The committed `harness/perf/bench.json` shape: no clock-derived field, the machine named.

    Deterministic for one summary, one pool and one machine: the pinned numbers are a function of
    those three, and the run's wall time is deliberately absent (it lives in the per-run JSON).
    `profile`, `workers` and `cores` are what the machine was, so a later band can say which rung
    it was calibrated on.
    """
    record: dict[str, Any] = {
        "schema": SCHEMA,
        "label": label,
        "commit": commit,
        "n": summary.get("n"),
        "warmup": warmup,
        "pool_sha": pool_sha,
        "pool": dict(pool),
        "profile": profile,
        "workers": workers,
        "cores": cores,
        "compose_ms": list(summary.get("compose_ms", [])),
        "compose_p50_ms": summary.get("compose_p50_ms"),
        "families": dict(summary.get("families", {})),
        "edition_items": dict(summary.get("edition_items", {})),
        "page_plan": dict(summary.get("page_plan", {})),
    }
    validate_record(record)
    return record


def record_text(record: Mapping[str, Any]) -> str:
    return json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_record(record: Mapping[str, Any], path: Path | None = None) -> Path:
    validate_record(record)
    target = path or DEFAULT_RECORD
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(record_text(record), encoding="utf-8")
    return target
