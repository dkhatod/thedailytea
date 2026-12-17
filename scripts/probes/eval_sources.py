"""The measurement readers behind `make eval`: bench JSON and lake spans become scorecard rows.

Rows come from `harness/perf/journeys.toml` (data); this module owns only the *sources*: how a
`bench`, `bench_family`, `span_job`, `span_job_first`, `span_stage`, `span_source`, `source_rows`
or `product_span` reading is taken and turned into raw samples, n, median, p95, the 95 % median
interval and outliers. A row whose source has no measurement is `measured: False` with the
registry's reason — never a measured zero. The table is derived from the raw samples, so the
`--json` snapshot can be re-graded without re-measuring (ecosystem-scout §E/§(b)).

What it cannot see: it reads the telemetry dir's DuckDB segments and a bench run JSON only; it
never opens the API database, the browser or the lake's synced tables, and a journey no kind
covers (a future pictures stage, a per-desk table) is NOT MEASURED until a row and a source kind
are added here.
"""

from __future__ import annotations

import json
import math
import platform
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
JOURNEYS = ROOT / "harness" / "perf" / "journeys.toml"
BENCH_RECORD = ROOT / "harness" / "perf" / "bench.json"
EVAL_JSON = ROOT / "harness" / "perf" / "eval.json"
PIN_JSON = ROOT / "scripts" / "perf_baseline.json"
DEFAULT_PERF_DIR = ROOT / "harness-local" / "performance"
PROBE_SAMPLES = (
    ROOT
    / "harness-local"
    / "agent-workflow"
    / "records"
    / "studies"
    / "data"
    / "open-edition-eval-1"
    / "samples.json"
)

SOURCE_STAGES = ("source", "fetch", "store")


def load_registry(path: Path = JOURNEYS) -> dict[str, Any]:
    """The data file: rows plus the profile-aware tolerance table."""
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def quantile(values: Sequence[float], q: float) -> float | None:
    """Linear-interpolation quantile (DuckDB's `quantile_cont`), None on no values."""
    if not values:
        return None
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * q
    low, high = math.floor(pos), math.ceil(pos)
    return xs[low] + (xs[high] - xs[low]) * (pos - low)


def _median(values: Sequence[float]) -> float | None:
    return quantile(values, 0.5)


def _median_ci95(values: Sequence[float]) -> list[float] | None:
    """Nonparametric 95 % interval for the median (binomial order statistics), None when n < 3.

    With n = 5 the interval is [min, max] — honest about how little five issues say; a claimed
    speedup wants n >= 10 (benchstat), and two intervals that overlap are "not significant".
    """
    xs = sorted(float(v) for v in values)
    n = len(xs)
    if n < 3:
        return None
    cum = 0
    lower = 0
    for k in range(n):
        cum += math.comb(n, k)
        if cum / (2**n) <= 0.025 + 1e-12:
            lower = k + 1
        else:
            break
    lower = min(lower, n // 2)
    upper = n - 1 - lower
    return [round(xs[lower], 1), round(xs[upper], 1)]


def _outliers(values: Sequence[float]) -> list[float]:
    """Tukey fences (Q1 - 1.5 IQR, Q3 + 1.5 IQR), sorted; empty when no spread."""
    xs = sorted(float(v) for v in values)
    if len(xs) < 4:
        return []
    q1 = quantile(xs, 0.25) or 0.0
    q3 = quantile(xs, 0.75) or 0.0
    iqr = q3 - q1
    if iqr <= 0:
        return []
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return [round(v, 1) for v in xs if v < low or v > high]


def row_unit(row: Mapping[str, Any]) -> str:
    """The row's statistic unit: explicit, or bytes for a metric named *_bytes, else ms."""
    explicit = row.get("unit")
    if explicit:
        return str(explicit)
    return "bytes" if str(row.get("metric", "")).endswith("_bytes") else "ms"


def _sample_facts(values: Sequence[float], unit: str = "ms") -> dict[str, Any]:
    xs = [float(v) for v in values]
    mid = _median(xs)
    p95 = quantile(xs, 0.95)
    return {
        "n": len(xs),
        f"p50_{unit}": round(mid, 1) if mid is not None else None,
        f"p95_{unit}": round(p95, 1) if p95 is not None else None,
        f"median_ci95_{unit}": _median_ci95(xs),
        f"outliers_{unit}": _outliers(xs),
        f"samples_{unit}": [round(v, 1) for v in xs],
    }


def read_spans(perf_dir: Path) -> list[dict[str, Any]]:
    """Every `spans` row in every `*.duckdb` segment under `perf_dir` (a missing dir is empty)."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return []
    try:
        import duckdb
    except Exception:  # an absent reader is NOT MEASURED, never a crash
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.duckdb")):
        try:
            con = duckdb.connect(str(path), read_only=True)
        except Exception:  # noqa: S112 - a locked/foreign segment is skipped like the lake
            continue
        try:
            cur = con.execute(
                "select job_id, stage, duration_ms, outcome, source_id, ended_unix_ms from spans"
            )
            for job, stage, ms, outcome, source, ended in cur.fetchall():
                rows.append(
                    {
                        "job_id": str(job),
                        "segment": path.name,
                        "stage": str(stage),
                        "duration_ms": float(ms or 0.0),
                        "outcome": str(outcome or ""),
                        "source_id": str(source) if source is not None else None,
                        "ended_unix_ms": int(ended or 0),
                    }
                )
        except Exception:  # noqa: S110 - an old/foreign schema yields no spans
            pass
        finally:
            con.close()
    return rows


def read_product_spans(perf_dir: Path) -> list[dict[str, Any]]:
    """Every `product_spans` row under `perf_dir`; missing table/dir is empty."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return []
    try:
        import duckdb
    except Exception:
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.duckdb")):
        try:
            con = duckdb.connect(str(path), read_only=True)
        except Exception:  # noqa: S112 - a locked/foreign segment is skipped
            continue
        try:
            cur = con.execute("select method, route, status, duration_ms from product_spans")
            for method, route, status, ms in cur.fetchall():
                rows.append(
                    {
                        "method": str(method or ""),
                        "route": str(route or ""),
                        "status": int(status or 0),
                        "duration_ms": float(ms or 0.0),
                    }
                )
        except Exception:  # noqa: S110 - an old/foreign schema yields no spans
            pass
        finally:
            con.close()
    return rows


def read_browser_journeys(path: Path) -> list[dict[str, Any]]:
    """The probe JSON's raw samples; a missing or malformed probe file is empty."""
    doc = load_json(path)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("samples"), list):
        return []
    return [dict(sample) for sample in doc["samples"] if isinstance(sample, Mapping)]


def read_web_spans(perf_dir: Path) -> list[dict[str, Any]]:
    """Every SvelteKit web span line under perf_dir; a missing dir is empty."""
    directory = Path(perf_dir)
    if not directory.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(directory.glob("web_spans*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                raw = json.loads(line)
            except ValueError:
                continue
            if not isinstance(raw, Mapping):
                continue
            rows.append(
                {
                    "route": str(raw.get("route", "")),
                    "duration_ms": float(raw.get("duration_ms") or 0.0),
                    "outcome": str(raw.get("outcome", "")),
                }
            )
    return rows


def _ok(span: Mapping[str, Any]) -> bool:
    return span["outcome"] in ("ok", "")


class Spans:
    """The derived view over one telemetry dir: journey walls, stage medians, per-source rows."""

    def __init__(
        self,
        spans: Sequence[Mapping[str, Any]],
        product: Sequence[Mapping[str, Any]],
        journeys: Sequence[Mapping[str, Any]] = (),
        web: Sequence[Mapping[str, Any]] = (),
    ):
        self.spans = list(spans)
        self.product = list(product)
        self.journeys = list(journeys)
        self.web = list(web)
        # A worker segment is one lake; two scratch DBs can both hold job_id 1, so a job key
        # carries its segment when the spans came from disk (synthetic fixtures carry none).
        by_job: dict[tuple[str, str], dict[str, list[Mapping[str, Any]]]] = {}
        for span in self.spans:
            if not _ok(span):
                continue
            key = (str(span.get("segment") or ""), span["job_id"])
            by_job.setdefault(key, {}).setdefault(span["stage"], []).append(span)
        first_editions = {job for job, stages in by_job.items() if "pictures" in stages}
        self.first_edition_jobs = first_editions
        self.warm_jobs = sorted(
            job
            for job, stages in by_job.items()
            if "job" in stages and "compose" in stages and job not in first_editions
        )
        self.by_job = by_job

    def job_values(self, ids: Sequence[tuple[str, str]]) -> list[float]:
        return [
            max(s["duration_ms"] for s in self.by_job[job]["job"])
            for job in ids
            if "job" in self.by_job.get(job, {})
        ]

    def stage_values(self, stage: str) -> list[float]:
        return [
            s["duration_ms"]
            for s in self.spans
            if _ok(s) and s["stage"] == stage and s.get("source_id") is None
        ]

    def source_stage_values(self, stage: str) -> list[float]:
        return [
            s["duration_ms"]
            for s in self.spans
            if _ok(s) and s["stage"] == stage and s.get("source_id") is not None
        ]

    def source_rows(self) -> list[dict[str, Any]]:
        """One row per source_id: raw samples, median `source` total and fetch/store medians."""
        seen: dict[str, dict[str, list[float]]] = {}
        for span in self.spans:
            if not _ok(span) or span.get("source_id") is None:
                continue
            if span["stage"] not in SOURCE_STAGES:
                continue
            seen.setdefault(span["source_id"], {stage: [] for stage in SOURCE_STAGES})[
                span["stage"]
            ].append(span["duration_ms"])
        rows: list[dict[str, Any]] = []
        for source_id in sorted(seen):
            stages = seen[source_id]
            total = stages["source"] or [
                a + b for a, b in zip(stages["fetch"], stages["store"], strict=False)
            ]
            facts = _sample_facts(total)
            rows.append(
                {
                    "source_id": source_id,
                    **facts,
                    "fetch_ms": _median(stages["fetch"]),
                    "store_ms": _median(stages["store"]),
                    "fetch_samples_ms": [round(v, 1) for v in stages["fetch"]],
                    "store_samples_ms": [round(v, 1) for v in stages["store"]],
                }
            )
        return rows

    def product_route_values(self, method: str, route: str) -> list[float]:
        return [
            row["duration_ms"]
            for row in self.product
            if row["method"] == method
            and row["route"].endswith(route)
            and 200 <= row["status"] < 300
        ]

    def browser_journey_values(self, metric: str, mode: str = "") -> list[float]:
        values: list[float] = []
        for sample in self.journeys:
            if mode and str(sample.get("kind", "")) != mode:
                continue
            if sample.get("status") not in (None, 200):
                continue
            raw = sample.get(metric)
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                values.append(float(raw))
        return values

    def web_route_values(self, route: str) -> list[float]:
        return [
            row["duration_ms"]
            for row in self.web
            if row["route"] == route and row["outcome"] in ("ok", "")
        ]


def _measured_issues(bench: Mapping[str, Any]) -> list[Any]:
    """Drop the warm-up issues (hyperfine's rule): the bench's `issues` carries warm-up first."""
    issues = list(bench.get("issues") or [])
    warmup = bench.get("warmup")
    if isinstance(warmup, int) and 0 < warmup < len(issues):
        return issues[warmup:]
    return issues


def _family_samples(bench: Mapping[str, Any], stage: str) -> list[float]:
    values: list[float] = []
    for issue in _measured_issues(bench):
        stage_ms = issue.get("stage_ms") if isinstance(issue, Mapping) else None
        if isinstance(stage_ms, Mapping) and stage in stage_ms:
            values.append(float(stage_ms[stage]))
    return values


def measure(
    rows: Sequence[Mapping[str, Any]], bench: Mapping[str, Any], spans: Spans
) -> list[dict[str, Any]]:
    """One measured row per registry row (a `source_rows` row expands per source_id)."""
    out: list[dict[str, Any]] = []

    def add(
        row: Mapping[str, Any],
        *,
        facts: Mapping[str, Any],
        why: str = "",
        extra: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        unit = row_unit(row)
        measured = facts.get(f"p50_{unit}") is not None
        record: dict[str, Any] = {
            "id": row["id"],
            "label": row["label"],
            "kind": row["kind"],
            "parent": row.get("parent", ""),
            "pin": row.get("pin", ""),
            "stage": row.get("stage", ""),
            "unit": unit,
            "metric": row.get("metric", ""),
            "target": row.get("target"),
            "n": int(facts.get("n") or 0),
            f"p50_{unit}": facts.get(f"p50_{unit}"),
            f"p95_{unit}": facts.get(f"p95_{unit}"),
            f"median_ci95_{unit}": facts.get(f"median_ci95_{unit}"),
            f"outliers_{unit}": list(facts.get(f"outliers_{unit}") or []),
            f"samples_{unit}": list(facts.get(f"samples_{unit}") or []),
            "measured": measured,
            "why": "" if measured else (why or row.get("why", "no measurement")),
        }
        if extra:
            record.update(extra)
        out.append(record)
        return record

    empty = _sample_facts([])
    for row in rows:
        source = row["source"]
        stage = row.get("stage", "")
        if source == "bench":
            values = [float(v) for v in (bench.get("compose_ms") or [])]
            facts = _sample_facts(values)
            if facts["p50_ms"] is None and bench.get("compose_p50_ms") is not None:
                facts = {**facts, "p50_ms": float(bench["compose_p50_ms"])}
            facts = {**facts, "n": int(bench.get("n") or facts["n"])}
            add(row, facts=facts)
        elif source == "bench_family":
            fam = (bench.get("families") or {}).get(stage)
            if isinstance(fam, Mapping) and fam.get("measured"):
                facts = _sample_facts(_family_samples(bench, stage))
                facts = {
                    **facts,
                    "n": int(fam.get("n") or facts["n"]),
                    "p50_ms": float(fam["median_ms"]),
                }
                add(row, facts=facts, extra={"share_pct": fam.get("share_pct")})
            else:
                why = str(fam.get("why")) if isinstance(fam, Mapping) else row.get("why", "")
                add(row, facts=empty, why=why)
        elif source == "span_job":
            add(row, facts=_sample_facts(spans.job_values(spans.warm_jobs)))
        elif source == "span_job_first":
            add(row, facts=_sample_facts(spans.job_values(sorted(spans.first_edition_jobs))))
        elif source == "span_stage":
            add(row, facts=_sample_facts(spans.stage_values(stage)))
        elif source == "span_source":
            add(row, facts=_sample_facts(spans.source_stage_values(stage)))
        elif source == "browser_journey":
            values = spans.browser_journey_values(
                str(row.get("metric", "")), str(row.get("mode", ""))
            )
            add(row, facts=_sample_facts(values, row_unit(row)))
        elif source == "web_span":
            values = spans.web_route_values(str(row.get("route", "")))
            add(row, facts=_sample_facts(values))
        elif source == "product_span":
            values = spans.product_route_values(row.get("method", "GET"), row.get("route", ""))
            add(row, facts=_sample_facts(values))
        elif source == "source_rows":
            expanded = spans.source_rows()
            if not expanded:
                add(row, facts=empty)
            for src in expanded:
                child = dict(row)
                child["id"] = f"source.{src['source_id'][:8]}"
                child["label"] = f"grab · source {src['source_id'][:8]}"
                add(
                    child,
                    facts=src,
                    extra={
                        "source_id": src["source_id"],
                        "fetch_ms": src["fetch_ms"],
                        "store_ms": src["store_ms"],
                        "fetch_samples_ms": src["fetch_samples_ms"],
                        "store_samples_ms": src["store_samples_ms"],
                    },
                )
        else:
            add(row, facts=empty, why=f"unknown measurement source {source!r}")
    return out


def share_and_status(
    measured: Sequence[Mapping[str, Any]],
    pin: Mapping[str, Any] | None,
    tolerance: float,
) -> list[dict[str, Any]]:
    """Fill share %, baseline ms, x baseline, x 10x and status on every row."""
    by_id = {row["id"]: row for row in measured}
    journeys = (pin or {}).get("journeys") or {}
    byte_pins = (pin or {}).get("bytes") or {}
    shares = (pin or {}).get("family_share_pct") or {}
    compose_base = journeys.get("compose_p50_ms")
    out: list[dict[str, Any]] = []
    for row in measured:
        row = dict(row)
        unit = str(row.get("unit", "ms"))
        p50 = row.get(f"p50_{unit}")
        parent = by_id.get(row["parent"]) if row["parent"] else None
        parent_unit = str(parent.get("unit", "ms")) if parent is not None else ""
        if parent is None:
            share = 100.0 if p50 is not None else None
        elif p50 is not None and parent_unit == unit and parent.get(f"p50_{unit}"):
            share = round(100.0 * p50 / parent[f"p50_{unit}"], 1)
        else:
            share = None
        row["share_pct"] = share
        baseline: float | None = None
        pin_key = row["pin"]
        if pin_key and row["kind"] == "journey":
            source_pins = byte_pins if unit == "bytes" else journeys
            value = source_pins.get(pin_key)
            baseline = float(value) if isinstance(value, (int, float)) else None
        elif pin_key and row["kind"] == "family":
            base_share = shares.get(pin_key)
            if isinstance(base_share, (int, float)) and isinstance(compose_base, (int, float)):
                baseline = round(float(base_share) * float(compose_base) / 100.0, 1)
        row[f"baseline_{unit}"] = baseline
        if p50 is not None and baseline:
            row["x_baseline"] = round(p50 / baseline, 2)
            row["x_10x"] = round(p50 / (baseline / 10.0), 2)
        else:
            row["x_baseline"] = None
            row["x_10x"] = None
        ci = row.get(f"median_ci95_{unit}")
        if p50 is None:
            status = "NOT MEASURED"
        elif baseline is None:
            status = "measured"
        elif p50 <= baseline / 10.0:
            status = "at 10x"
        elif abs(p50 - baseline) <= 0.02 * baseline:
            status = "baseline"
        elif p50 < baseline:
            status = "faster"
        elif p50 <= baseline * tolerance:
            status = "baseline"
        else:
            status = "slower"
        if (
            status in ("faster", "slower")
            and baseline is not None
            and isinstance(ci, list)
            and len(ci) == 2
            and ci[0] <= baseline <= ci[1]
        ):
            status = "not significant"
        row["status"] = status
        out.append(row)
    return out


def _tools_and_machine(
    bench: Mapping[str, Any], profile: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    tools = {
        "python": platform.python_version(),
        "compose_bench_schema": bench.get("schema"),
        "eval_schema": "tdt.eval.v1",
        "regrade": "eval.py --json (the snapshot carries every raw sample)",
    }
    machine = {
        "profile": profile,
        "workers": bench.get("workers"),
        "cores": bench.get("cores"),
        "platform": platform.platform(),
        "machine": platform.machine(),
    }
    return tools, machine


def snapshot(
    *,
    rows: Sequence[Mapping[str, Any]],
    bench: Mapping[str, Any],
    registry: Mapping[str, Any],
    pin: Mapping[str, Any] | None,
    commit: str,
    command: str,
) -> dict[str, Any]:
    """The eval.json document: raw samples, pin keys, scorecard rows, bench facts, metadata."""
    profile = str(bench.get("profile") or "")
    tolerance_table = registry.get("tolerance") or {}
    profiles = tolerance_table.get("profiles") or {}
    tolerance = float(profiles.get(profile, tolerance_table.get("default", 1.5)))
    bases = tolerance_table.get("basis") or {}
    basis = str(bases.get(profile, ""))
    scored = share_and_status(rows, pin, tolerance)
    journeys = {
        row["pin"]: row.get(f"p50_{row.get('unit', 'ms')}")
        for row in scored
        if row["kind"] == "journey" and row["pin"] and row.get("unit", "ms") == "ms"
    }
    byte_pins = {
        row["pin"]: row.get(f"p50_{row.get('unit', 'ms')}")
        for row in scored
        if row["kind"] == "journey" and row["pin"] and row.get("unit", "ms") == "bytes"
    }
    family_share = {
        row["pin"]: row.get("share_pct")
        for row in scored
        if row["kind"] == "family" and row["pin"] and row["measured"]
    }
    families = {
        stage: dict(value)
        for stage, value in (bench.get("families") or {}).items()
        if isinstance(value, Mapping)
    }
    pin_meta = registry.get("pin") or {}
    tools, machine = _tools_and_machine(bench, profile)
    return {
        "schema": "tdt.eval.v1",
        "commit": commit,
        "command": command,
        "owner": pin_meta.get("owner", "owner"),
        "why": pin_meta.get("why", ""),
        "profile": profile,
        "workers": bench.get("workers"),
        "cores": bench.get("cores"),
        "n": bench.get("n"),
        "pool_sha": bench.get("pool_sha"),
        "tolerance": tolerance,
        "tolerance_basis": basis,
        "tools": tools,
        "machine": machine,
        "journeys": journeys,
        "bytes": byte_pins,
        "family_share_pct": family_share,
        "families": families,
        "rows": scored,
        "bench": {
            "schema": bench.get("schema"),
            "label": bench.get("label"),
            "commit": bench.get("commit"),
            "n": bench.get("n"),
            "compose_p50_ms": bench.get("compose_p50_ms"),
            "compose_ms": list(bench.get("compose_ms") or []),
        },
    }


def baseline_pin(snapshot_doc: Mapping[str, Any]) -> dict[str, Any]:
    """The scripts/perf_baseline.json shape from an eval snapshot."""
    return {
        "schema": "tdt.perf.baseline.v1",
        "owner": snapshot_doc.get("owner", "owner"),
        "why": snapshot_doc.get("why", ""),
        "command": snapshot_doc.get("command", ""),
        "commit": snapshot_doc.get("commit", ""),
        "profile": snapshot_doc.get("profile", ""),
        "workers": snapshot_doc.get("workers"),
        "n": snapshot_doc.get("n"),
        "pool_sha": snapshot_doc.get("pool_sha", ""),
        "tolerance": snapshot_doc.get("tolerance"),
        "tolerance_basis": snapshot_doc.get("tolerance_basis", ""),
        "tools": dict(snapshot_doc.get("tools") or {}),
        "machine": dict(snapshot_doc.get("machine") or {}),
        "journeys": dict(snapshot_doc.get("journeys") or {}),
        "bytes": dict(snapshot_doc.get("bytes") or {}),
        "family_share_pct": dict(snapshot_doc.get("family_share_pct") or {}),
    }


def load_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
