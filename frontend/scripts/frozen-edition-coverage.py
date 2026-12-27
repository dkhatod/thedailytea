"""Measure plan/wire coverage of retained frozen editions without mutating them.

Reads a PostgreSQL database read-only (default: DATABASE_URL) or a directory of plan
JSON files, checks every retained edition has page plans, validates stored plan shape
and a bounded sample through the reader projection, and reports wire coverage when the
edition_plan_wire table exists. Exit 0 is full measured coverage, 1 a gap, 2 unmeasured.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

PRIMITIVE_TYPES = {"text", "line", "picture", "rule", "marks", "rows", "shape"}

STRUCTURAL_SQL = """
SELECT
 count(*) FILTER (WHERE jsonb_typeof(page_plan) <> 'object'),
 count(*) FILTER (WHERE jsonb_typeof(page_plan->'pages') IS DISTINCT FROM 'array'),
 count(*) FILTER (WHERE jsonb_typeof(page_plan->'pages') = 'array'
   AND jsonb_array_length(page_plan->'pages') = 0),
 count(*) FILTER (WHERE page_plan->>'frame_id' IS DISTINCT FROM frame_id),
 count(*) FILTER (WHERE jsonb_typeof(page_plan->'palette') IS DISTINCT FROM 'object'),
 count(*) FILTER (WHERE jsonb_typeof(page_plan->'print_palette') IS DISTINCT FROM 'object'),
 count(*) FILTER (WHERE page_plan ? 'page_count'
   AND jsonb_typeof(page_plan->'pages') = 'array'
   AND (page_plan->>'page_count')::int <> jsonb_array_length(page_plan->'pages'))
FROM edition_page_plans
"""

DUPLICATE_SQL = """
SELECT count(*) FROM (
 SELECT p.edition_id, p.frame_id, pg->>'n'
 FROM edition_page_plans p, jsonb_array_elements(p.page_plan->'pages') pg
 WHERE jsonb_typeof(p.page_plan->'pages') = 'array'
 GROUP BY 1, 2, 3 HAVING count(*) > 1) d
"""

BAD_PAGES_SQL = """
SELECT count(*) FROM edition_page_plans p,
 jsonb_array_elements(p.page_plan->'pages') pg
WHERE jsonb_typeof(p.page_plan->'pages') = 'array'
 AND ((pg->>'n') IS NULL OR (pg->>'n') !~ '^[0-9]+$' OR (pg->>'n')::int < 1)
"""

MISSING_WIRE_SQL = """
SELECT count(*) FROM edition_page_plans p,
 jsonb_array_elements(p.page_plan->'pages') pg
WHERE jsonb_typeof(p.page_plan->'pages') = 'array'
 AND NOT EXISTS (SELECT 1 FROM edition_plan_wire w
   WHERE w.edition_id = p.edition_id AND w.frame_id = p.frame_id
   AND w.page_n = (pg->>'n')::int)
"""

MISSING_FULL_WIRE_SQL = """
SELECT count(*) FROM edition_page_plans p
WHERE NOT EXISTS (SELECT 1 FROM edition_plan_wire w
 WHERE w.edition_id = p.edition_id AND w.frame_id = p.frame_id AND w.page_n = 0)
"""

EXTRA_WIRE_SQL = """
SELECT count(*) FROM edition_plan_wire w
WHERE w.page_n < 0 OR (w.page_n > 0 AND NOT EXISTS (
 SELECT 1 FROM edition_page_plans p,
 jsonb_array_elements(p.page_plan->'pages') pg
 WHERE p.edition_id = w.edition_id AND p.frame_id = w.frame_id
 AND jsonb_typeof(p.page_plan->'pages') = 'array'
 AND (pg->>'n')::int = w.page_n))
"""


def _read_env_url() -> str | None:
    value = os.environ.get("DATABASE_URL")
    if value:
        return value
    env = Path(".env")
    if env.is_file():
        for line in env.read_text().splitlines():
            if line.startswith("DATABASE_URL="):
                raw = line.split("=", 1)[1].strip()
                return raw.strip(chr(34)).strip(chr(39))
    return None


def _connect_url(raw: str) -> str:
    parts = urlsplit(raw)
    if parts.scheme.startswith("postgresql"):
        return urlunsplit(("postgresql", parts.netloc, parts.path, parts.query, parts.fragment))
    return raw


def _safe_corpus(raw: str) -> str:
    parts = urlsplit(_connect_url(raw))
    port = f":{parts.port}" if parts.port else ""
    return f"postgresql://{parts.hostname or 'socket'}{port}{parts.path}"


def validate_plan(plan: Any, *, sliced: bool = False) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["plan is not an object"]
    for key in ("schema_version", "edition_id", "frame_id"):
        if not isinstance(plan.get(key), str) or not plan.get(key):
            errors.append(f"missing {key}")
    pages = plan.get("pages")
    if not isinstance(pages, list) or not pages:
        return [*errors, "pages is not a non-empty list"]
    if not isinstance(plan.get("palette"), dict):
        errors.append("missing palette")
    if not sliced and "page_count" in plan and plan["page_count"] != len(pages):
        errors.append("page_count mismatch")
    seen: set[int] = set()
    for index, page in enumerate(pages):
        if not isinstance(page, dict):
            errors.append(f"page {index} is not an object")
            continue
        number = page.get("n")
        if not isinstance(number, int) or isinstance(number, bool) or number < 1:
            errors.append(f"page {index} has invalid n")
        elif number in seen:
            errors.append(f"duplicate page n={number}")
        else:
            seen.add(number)
        primitives = page.get("primitives")
        if not isinstance(primitives, list):
            errors.append(f"page {number} primitives is not a list")
            continue
        for primitive in primitives:
            if not isinstance(primitive, dict):
                errors.append(f"page {number} primitive is not an object")
                continue
            if primitive.get("type") not in PRIMITIVE_TYPES:
                errors.append(f"page {number} primitive type {primitive.get('type')!r}")
            for field in ("x_px", "y_px", "w_px", "h_px"):
                value = primitive.get(field)
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    errors.append(f"page {number} primitive {field} not numeric")
                    break
    order = plan.get("reading_order") or []
    if not isinstance(order, list):
        errors.append("reading_order is not a list")
    else:
        for ref in order:
            if isinstance(ref, dict) and ref.get("page_n") not in seen:
                errors.append(f"reading_order page_n {ref.get('page_n')!r} not in pages")
    return errors


def _database_gaps(report: dict[str, Any]) -> list[str]:
    gaps: list[str] = []
    coverage = report["coverage"]
    editions = coverage["editions"]
    if editions["total"] == 0:
        gaps.append("no retained editions; coverage not measured")
    missing_edition_plans = editions["missing_any_plan"]
    if missing_edition_plans:
        gaps.append(f"{missing_edition_plans} editions have no page plan")
    missing_frames = {
        frame: row["missing"] for frame, row in coverage["frames"].items() if row["missing"]
    }
    if missing_frames:
        gaps.append(f"missing frame plans: {missing_frames}")
    structural = report.get("structural", {})
    critical = {key: value for key, value in structural.items() if key != "missing_print_palette"}
    if any(critical.values()):
        gaps.append("stored plan structural checks failed")
    if report["sample"]["errors"]:
        gaps.append("sampled plan validation failed")
    wire_status = coverage["wire"]["status"]
    if wire_status == "UNMEASURED":
        gaps.append("wire coverage not measured")
    elif wire_status != "MEASURED":
        gaps.append("wire coverage incomplete")
    return gaps


def _reader_projection_errors(plan: dict[str, Any]) -> list[str]:
    root = Path(__file__).resolve().parent.parent
    backend = str(root / "backend")
    if backend not in sys.path:
        sys.path.insert(0, backend)
    try:
        from app.services.reader_plan import reader_plan
    except Exception as exc:
        return [f"reader_plan unavailable: {type(exc).__name__}"]
    try:
        projected = reader_plan(plan)
    except Exception as exc:
        return [f"reader_plan failed: {type(exc).__name__}: {exc}"]
    errors: list[str] = []
    if len(projected.get("pages", [])) != len(plan.get("pages", [])):
        errors.append("reader projection changed page count")
    if projected.get("schema_version") != plan.get("schema_version"):
        errors.append("reader projection changed schema_version")
    return errors


def _database_report(url: str, sample: int) -> tuple[dict[str, Any], list[str], bool]:
    import psycopg  # pyrefly: ignore[missing-import]

    gaps: list[str] = []
    wire_measured = False
    report: dict[str, Any] = {"corpus": _safe_corpus(url)}
    with psycopg.connect(_connect_url(url), options="-c default_transaction_read_only=on") as conn:

        def scalar(sql: str, params: tuple[Any, ...] = ()) -> Any:
            return conn.execute(sql, params).fetchone()[0]

        def rows(sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
            return conn.execute(sql, params).fetchall()

        editions = int(scalar("SELECT count(*) FROM editions"))
        plan_rows = int(scalar("SELECT count(*) FROM edition_page_plans"))
        with_any = int(
            scalar(
                "SELECT count(DISTINCT e.id) FROM editions e"
                " JOIN edition_page_plans p ON p.edition_id = e.id"
            )
        )
        frame_rows = rows(
            "SELECT frame_id, count(DISTINCT edition_id) FROM edition_page_plans"
            " GROUP BY frame_id ORDER BY frame_id"
        )
        frames = {str(frame): int(count) for frame, count in frame_rows}
        missing_edition_plans = int(
            scalar(
                "SELECT count(*) FROM editions e WHERE NOT EXISTS"
                " (SELECT 1 FROM edition_page_plans p WHERE p.edition_id = e.id)"
            )
        )
        missing_by_frame: dict[str, int] = {}
        for frame in sorted(set(frames) | {"a4"}):
            missing_by_frame[frame] = int(
                scalar(
                    "SELECT count(*) FROM editions e WHERE NOT EXISTS"
                    " (SELECT 1 FROM edition_page_plans p"
                    " WHERE p.edition_id = e.id AND p.frame_id = %s)",
                    (frame,),
                )
            )
        version_rows = rows(
            "SELECT page_plan->>'schema_version', count(*) FROM edition_page_plans"
            " GROUP BY 1 ORDER BY 1"
        )
        schema_versions = {str(version): int(count) for version, count in version_rows}
        pages_total = int(
            scalar(
                "SELECT coalesce(sum(jsonb_array_length(page_plan->'pages')), 0)"
                " FROM edition_page_plans"
                " WHERE jsonb_typeof(page_plan->'pages') = 'array'"
            )
        )
        structural_keys = (
            "non_object",
            "non_array_pages",
            "empty_pages",
            "frame_mismatch",
            "missing_palette",
            "missing_print_palette",
            "page_count_mismatch",
        )
        structural = dict(
            zip(structural_keys, [int(v) for v in rows(STRUCTURAL_SQL)[0]], strict=True)
        )
        structural["duplicate_page_numbers"] = int(scalar(DUPLICATE_SQL))
        structural["invalid_page_numbers"] = int(scalar(BAD_PAGES_SQL))

        wire_status: dict[str, Any] = {
            "status": "UNMEASURED",
            "reason": "edition_plan_wire table absent",
        }
        wire_table = conn.execute(
            "SELECT to_regclass('public.edition_plan_wire') IS NOT NULL"
        ).fetchone()[0]
        if wire_table:
            wire_rows = int(scalar("SELECT count(*) FROM edition_plan_wire"))
            wire_editions = int(scalar("SELECT count(DISTINCT edition_id) FROM edition_plan_wire"))
            missing_wire = int(scalar(MISSING_WIRE_SQL))
            missing_full_wire = int(scalar(MISSING_FULL_WIRE_SQL))
            extra_wire = int(scalar(EXTRA_WIRE_SQL))
            expected_wire_rows = pages_total + plan_rows
            compressed = rows(
                "SELECT page_n, gzip FROM edition_plan_wire"
                " ORDER BY edition_id, frame_id, page_n LIMIT %s",
                (sample,),
            )
            decode_errors: list[str] = []
            import gzip

            for page_n, blob in compressed:
                try:
                    document = json.loads(gzip.decompress(bytes(blob)).decode("utf-8"))
                    if not isinstance(document, dict):
                        raise ValueError("wire slice is not an object")
                    if page_n > 0 and not any(
                        isinstance(page, dict) and page.get("n") == page_n
                        for page in document.get("pages", [])
                    ):
                        raise ValueError("wire slice does not carry its page")
                except Exception as exc:
                    decode_errors.append(f"{page_n}: {type(exc).__name__}: {exc}")
            if editions == 0:
                wire_measured = False
                wire_status = {
                    "status": "UNMEASURED",
                    "reason": "no retained editions",
                    "rows": wire_rows,
                    "expected_rows": 0,
                    "editions": wire_editions,
                    "missing_rows": missing_wire,
                    "missing_full_rows": missing_full_wire,
                    "extra_rows": extra_wire,
                    "decode_checked": len(compressed),
                    "sample_decode_error": decode_errors[0] if decode_errors else None,
                }
            else:
                wire_measured = (
                    missing_wire == 0
                    and missing_full_wire == 0
                    and extra_wire == 0
                    and expected_wire_rows == wire_rows
                    and not decode_errors
                )
                wire_status = {
                    "status": "MEASURED" if wire_measured else "GAP",
                    "rows": wire_rows,
                    "expected_rows": expected_wire_rows,
                    "editions": wire_editions,
                    "missing_rows": missing_wire,
                    "missing_full_rows": missing_full_wire,
                    "extra_rows": extra_wire,
                    "decode_checked": len(compressed),
                    "sample_decode_error": decode_errors[0] if decode_errors else None,
                }
        report["coverage"] = {
            "editions": {
                "total": editions,
                "with_any_plan": with_any,
                "missing_any_plan": missing_edition_plans,
            },
            "frames": {
                key: {"editions": value, "missing": missing_by_frame.get(key, 0)}
                for key, value in frames.items()
            },
            "plans": {
                "rows": plan_rows,
                "pages": pages_total,
                "schema_versions": schema_versions,
            },
            "wire": wire_status,
        }
        report["structural"] = structural
        sample_errors: list[str] = []
        sampled = rows(
            "SELECT edition_id::text, frame_id, page_plan::text FROM edition_page_plans"
            " ORDER BY edition_id, frame_id LIMIT %s",
            (sample,),
        )
        for edition_id, frame_id, text in sampled:
            plan = json.loads(text)
            errors = validate_plan(plan)
            if not errors:
                errors = _reader_projection_errors(plan)
            if errors:
                sample_errors.append(f"{edition_id}/{frame_id}: {errors[:3]}")
        report["sample"] = {
            "requested": sample,
            "checked": len(sampled),
            "errors": sample_errors,
        }
        gaps = _database_gaps(report)
    return report, gaps, wire_measured


def _directory_report(path: Path) -> tuple[dict[str, Any], list[str], bool]:
    errors: list[str] = []
    plans = 0
    pages = 0
    skipped: list[str] = []
    for file in sorted(path.rglob("*.json")):
        try:
            data = json.loads(file.read_text())
        except Exception as exc:
            errors.append(f"{file}: {type(exc).__name__}")
            continue
        candidates: list[tuple[dict[str, Any], bool]] = []
        if isinstance(data, dict) and isinstance(data.get("full"), dict):
            candidates.append((data["full"], False))
            slices = data.get("pages")
            if isinstance(slices, list):
                candidates.extend(
                    (slice_plan, True) for slice_plan in slices if isinstance(slice_plan, dict)
                )
        elif isinstance(data, dict) and isinstance(data.get("pages"), list):
            candidates.append((data, False))
        if not candidates:
            skipped.append(str(file))
            continue
        for plan, sliced in candidates:
            plans += 1
            pages += len(plan.get("pages", []))
            for problem in validate_plan(plan, sliced=sliced):
                errors.append(f"{file}: {problem}")
    if plans == 0:
        errors.append("no plans in corpus; coverage not measured")
    report = {
        "corpus": str(path),
        "coverage": {"plans": {"files": plans, "pages": pages}},
        "sample": {"requested": plans, "checked": plans, "errors": []},
        "skipped_non_plan": skipped,
    }
    gaps = errors[:]
    return report, gaps, False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--plans-dir", type=Path, default=None)
    parser.add_argument("--sample", type=int, default=6)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.plans_dir:
        report, gaps, _ = _directory_report(args.plans_dir)
    else:
        url = args.database_url or _read_env_url()
        if not url:
            parser.error("no DATABASE_URL and no --plans-dir")
        report, gaps, _ = _database_report(url, args.sample)
    report["gaps"] = gaps
    measured_gaps = [gap for gap in gaps if "not measured" not in gap]
    report["receipt_status"] = "PASS" if not gaps else ("FAIL" if measured_gaps else "PARTIAL")
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["receipt_status"] == "PASS":
        return 0
    if report["receipt_status"] == "PARTIAL":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
