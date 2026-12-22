"""The picture pipeline probe: what a worker issue pays for its pictures, stage by stage.

`make pictures-probe` drives one issue through the tree's own worker path (`work_tick` ->
`_run_compose` / `_run_ingest`), instruments the picture pipeline in this process only (no tracked
edit decides anything here) and prints a **worst-first leaderboard**: where the picture stage's
milliseconds go, which model ran how often, how many pictures were decoded, and how many the
composed page actually placed.

Why a probe and not a test: the numbers only exist against a real pool, a real network and the
real ONNX models. The protocol is the measurement:

- **`--mode first-edition`** (default): a brand-new paper's first edition on an empty scratch DB —
  a manual `onboarding` compose through the worker: refresh + the pictures stage + compose.
- **`--mode first-pool`**: the same first-edition compose on a frozen pool (a scheduled compose
  with `first_edition=True`, no refresh) — the deterministic pool for base-vs-tip identity.
- **`--mode ingest`**: the scheduled ingest's background picture pass (`OWED_PER_INGEST`).
- **`--mode repeat`**: a second scheduled compose on the same pool — pictures measured once cost 0.

`--client` hands `work_tick` an `httpx` client (the shape that made the pipeline run before the
worker built its own — the baseline that measures the pipeline's own cost). Without it the probe
drives the worker exactly as `worker_cli` does (`http=None`), which is what production ships.

`--compare BASE.json` reads an earlier run's raw JSON and prints the base -> tip table (stage ms,
speedup, per-model ms, pictures decoded/needed) plus the identity result: `edition_items` equal
and the normalised page plan equal (`composer_plan` with ids and measured-at stamps dropped).

The scratch DB is seeded from the dev pool by
`harness-local/agent-workflow/records/studies/data/visuals-10x-2026-12-17/seed.py`; this probe
refuses to run against the dev `dailytea` database.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import os
import sys
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

WT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WT / "backend"))

#: The database names this probe may write to: a scratch pool, never the dev reader's paper.
SCRATCH_MARKERS = ("_vis_", "dailytea_pic_probe")

# ---- counters (module state: one run per process) ---------------------------
ms: dict[str, float] = defaultdict(float)
calls: dict[str, int] = defaultdict(int)
model_ms: dict[str, float] = defaultdict(float)
model_calls: dict[str, int] = defaultdict(int)
sessions: dict[str, int] = defaultdict(int)
pictures: list[dict[str, Any]] = []


def _wrap(fn_name: str, mod: Any, label: str) -> None:
    """Time every call of `mod.fn_name` (sync or async) into the probe's counters."""
    orig = getattr(mod, fn_name, None)
    if orig is None:
        # A tree before the probe's own commit may not carry a newer function; the leaderboard
        # simply has no row for it.
        return
    if asyncio.iscoroutinefunction(orig):

        async def timed(*a: Any, **k: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return await orig(*a, **k)
            finally:
                ms[label] += (time.perf_counter() - t0) * 1000.0
                calls[label] += 1

    else:

        def timed(*a: Any, **k: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return orig(*a, **k)
            finally:
                ms[label] += (time.perf_counter() - t0) * 1000.0
                calls[label] += 1

    setattr(mod, fn_name, timed)


def _instrument_onnx() -> None:
    """Attribute every ONNX session load and `run` to its model file."""
    import onnxruntime

    orig_init = onnxruntime.InferenceSession.__init__
    orig_run = onnxruntime.InferenceSession.run
    sess_model: dict[int, str] = {}

    def init(self: Any, path_or_bytes: Any, *a: Any, **k: Any) -> Any:
        t0 = time.perf_counter()
        try:
            return orig_init(self, path_or_bytes, *a, **k)
        finally:
            name = (
                Path(str(path_or_bytes)).name
                if isinstance(path_or_bytes, (str, os.PathLike))
                else "<bytes>"
            )
            sess_model[id(self)] = name
            sessions[name] += 1
            ms["session_create"] += (time.perf_counter() - t0) * 1000.0
            calls["session_create"] += 1

    def run(self: Any, *a: Any, **k: Any) -> Any:
        t0 = time.perf_counter()
        try:
            return orig_run(self, *a, **k)
        finally:
            name = sess_model.get(id(self), "?")
            model_ms[name] += (time.perf_counter() - t0) * 1000.0
            model_calls[name] += 1

    onnxruntime.InferenceSession.__init__ = init  # type: ignore[method-assign]
    onnxruntime.InferenceSession.run = run  # type: ignore[method-assign]


def install() -> None:
    """Wrap the picture pipeline's own functions before the worker imports them."""
    _instrument_onnx()
    import app.core.matte as matte
    import app.core.picture_quality as pq
    import app.core.picture_text as pt
    import app.core.subject_mask as sm
    import app.core.text_detect as td
    import app.core.upscale as up
    import app.services.compose as cs
    import app.services.picture_decode as pd
    import app.services.picture_owed as po
    import app.services.picture_passes as pp
    import app.services.picture_sizes as ps
    import app.services.picture_slice as psl
    import app.services.refresh as rf

    _wrap("measure", pq, "core.measure")
    _wrap("subject_of", sm, "subject_mask")
    _wrap("enlarge", up, "upscale.enlarge")
    _wrap("crop_of", up, "upscale.crop_of")
    _wrap("matte_of", matte, "matte.matte_of")
    _wrap("boxes_of", td, "text_detect")
    _wrap("boxes_in", pt, "picture_text.boxes_in")
    _wrap("record_quality", ps, "record_quality")
    _wrap("measure_body", pd, "measure_body")
    # Modules that imported `measure_body` by name before this wrap: rebind so the leaderboard
    # sees the CPU half of the slice.
    if hasattr(pd, "measure_body"):
        ps.measure_body = pd.measure_body
        psl.measure_body = pd.measure_body
    _wrap("pay_owed_for_paper", po, "pay_owed_for_paper")
    # `measure_owed` is owned by `picture_slice` and re-exported by `picture_owed`; wrapping the
    # owner and rebinding every by-name importer counts BOTH passes' slices (measured 2026-12-18:
    # wrapping only `picture_owed` missed the page-need pass, so its 18 pictures were paid but not
    # timed in the `pictures` stage).
    _wrap("measure_owed", psl, "measure_owed")
    po.measure_owed = psl.measure_owed
    try:
        import app.services.picture_page_need as ppn
    except ImportError:  # a tree before the page-need join point has no such module
        ppn = None
    if ppn is not None:
        ppn.measure_owed = psl.measure_owed
    _wrap("state_poster_facts", pp, "state_poster_facts")
    _wrap("compose", cs.ComposeService, "ComposeService.compose")
    _wrap("refresh_profile_sources", rf, "refresh_profile_sources")

    # Time the whole-file decode fetch: bytes, latency, outcome per address.
    orig_whole = ps._whole_from

    def whole_from(http: Any) -> Any:
        fetch = orig_whole(http)

        async def timed_fetch(url: str) -> Any:
            t0 = time.perf_counter()
            out = await fetch(url)
            pictures.append(
                {
                    "url": url,
                    "fetch_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                    "bytes": len(out.body) if out.body else 0,
                    "refused": out.refused,
                    "skipped": out.skipped,
                    "empty": out.empty,
                }
            )
            return out

        return timed_fetch

    ps._whole_from = whole_from
    # Modules that imported `_whole_from` by name before this wrap: rebind so the probe counts
    # every picture the pass reads (measured 2026-12-18: the wrap missed `picture_owed`, so a
    # tree that had just decoded 8 pictures reported `decoded=0`).
    for module in (po, psl, ppn):
        if module is not None and hasattr(module, "_whole_from"):
            setattr(module, "_whole_from", whole_from)  # noqa: B010


def _collect_urls(node: Any, out: set[str]) -> None:
    if isinstance(node, dict):
        if isinstance(node.get("url"), str) and node.get("url"):
            out.add(node["url"])
        for value in node.values():
            _collect_urls(value, out)
    elif isinstance(node, list):
        for value in node:
            _collect_urls(value, out)


def _plan_facts(plan: Any) -> tuple[set[str], set[str]]:
    """The distinct picture URLs the page placed, and how many it states as decoded."""
    places: set[str] = set()
    measured: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            pic = node.get("picture")
            if isinstance(pic, dict) and isinstance(pic.get("url"), str):
                places.add(pic["url"])
                facts = pic.get("facts")
                cap = facts.get("capacity") if isinstance(facts, dict) else None
                if isinstance(cap, dict) and cap.get("px_source") == "decoded":
                    measured.add(pic["url"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(plan)
    return places, measured


def prepare_out(path: str) -> Path:
    """The probe's output directory, made before the event loop starts."""
    out_dir = Path(path).expanduser()
    (out_dir / "perf").mkdir(parents=True, exist_ok=True)
    return out_dir


def normalise_plan(plan: Any) -> Any:
    """The page plan with run-local stamps dropped, so two runs of one pool are comparable.

    Ids (edition/item ids) legitimately differ between scratch databases; the page's own choices
    (order, cuts, blocks, reasons, pictures, facts) are what identity means, so only the keys that
    name a run-local row are blanked, never the measured facts.
    """
    if isinstance(plan, dict):
        return {
            key: ("<id>" if key in {"edition_id", "composed_at"} else normalise_plan(value))
            for key, value in sorted(plan.items())
        }
    if isinstance(plan, list):
        return [normalise_plan(value) for value in plan]
    return plan


def plan_digest(plan: Any) -> str:
    payload = json.dumps(normalise_plan(plan), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def part_digest(plan: Any, key: str) -> str | None:
    """One section of the plan as a digest: `editorial` is the paper, `critic` its proofing."""
    if not isinstance(plan, dict) or key not in plan:
        return None
    payload = json.dumps(normalise_plan(plan[key]), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _guard_db(url: str) -> str:
    name = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not any(marker in name for marker in SCRATCH_MARKERS):
        raise SystemExit(
            f"refusing to run the probe against database {name!r}: it writes editions and jobs. "
            "Point DATABASE_URL at a scratch pool (a name carrying '_vis_' or"
            " 'dailytea_pic_probe')."
        )
    return name


async def run(args: argparse.Namespace) -> dict[str, Any]:
    from sqlalchemy import text as sql
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app import db
    from app.config import load_settings
    from app.core.scheduler_policy import SchedulerPolicy
    from app.fetch import build_client
    from app.fetch.render import RenderService
    from app.services.instance_app import load_provider_apps
    from app.services.jobs import enqueue, enqueue_compose
    from app.telemetry import PerformanceRecorder
    from app.worker import register_plugins, work_tick

    _guard_db(os.environ.get("DATABASE_URL", ""))
    install()
    settings = load_settings()
    loaded, _failed = register_plugins(WT / "plugins", settings.plugins_dir)
    plugins = {p.manifest.id: p for p in loaded}
    engine = db.create_async_engine_from_settings(settings)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    wid = f"pic-probe-{os.getpid()}"
    out_dir = args.out_dir
    perf_dir = out_dir / "perf"

    async with sf() as session:
        shelf = (await session.execute(sql("select id, user_id from profiles limit 1"))).one()
        profile_id, user_id = shelf[0], shelf[1]
        await session.execute(sql("update profiles set next_compose_at = null"))
        await session.execute(
            sql("delete from profile_item_seen where profile_id=:p"), {"p": profile_id}
        )
        if args.mode == "first-edition":
            job_id = await enqueue_compose(
                session,
                user_id=user_id,
                profile_id=profile_id,
                slot="onboarding",
                now=datetime.now(UTC),
            )
            kind = "compose"
        elif args.mode == "first-pool":
            job_id = await enqueue(
                session,
                kind="compose",
                user_id=user_id,
                profile_id=profile_id,
                slot=f"picture-probe-{uuid.uuid4().hex[:8]}",
                run_at=datetime.now(UTC),
                payload={"trigger": "schedule", "first_edition": True},
            )
            kind = "compose"
        elif args.mode == "repeat":
            job_id = await enqueue(
                session,
                kind="compose",
                user_id=user_id,
                profile_id=profile_id,
                slot=f"picture-probe-{uuid.uuid4().hex[:8]}",
                run_at=datetime.now(UTC),
                payload={"trigger": "schedule"},
            )
            kind = "compose"
        else:  # ingest
            job_id = await enqueue(
                session,
                kind="ingest",
                user_id=user_id,
                profile_id=profile_id,
                slot=f"picture-probe-{uuid.uuid4().hex[:8]}",
                run_at=datetime.now(UTC),
                payload={"trigger": "schedule"},
            )
            kind = "ingest"
        await session.commit()

    telemetry = None
    try:
        telemetry = PerformanceRecorder(perf_dir, worker_id=wid)
        telemetry.start()
    except Exception:  # telemetry is optional for the probe: own timers already state the stages
        telemetry = None

    started = datetime.now(UTC)
    error: str | None = None
    holder: dict[str, Any] = {}

    @contextlib.asynccontextmanager
    async def _client():
        if args.client:
            async with build_client() as client:
                holder["http"] = client
                yield
        else:
            yield

    try:
        async with _client():
            await work_tick(
                sf,
                wid,
                plugins=plugins,
                policy=SchedulerPolicy.from_settings(settings),
                secrets_key=settings.secrets_key.get_secret_value(),
                render=RenderService(),
                provider_apps=await load_provider_apps(sf, settings),
                telemetry=telemetry,
                http=holder.get("http"),
            )
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        if telemetry is not None:
            telemetry.close()
        wall_ms = (datetime.now(UTC) - started).total_seconds() * 1000.0
        async with sf() as session:
            job = (
                await session.execute(
                    sql("select state, last_error, result from jobs where id=:i"), {"i": job_id}
                )
            ).one()
            pool_items = (
                await session.execute(
                    sql(
                        "select count(*) from item_versions v join items i on i.id=v.item_id"
                        " where i.user_id=:u"
                    ),
                    {"u": user_id},
                )
            ).scalar()
            edition_id = None
            try:
                raw = job[2] if isinstance(job[2], dict) else json.loads(job[2] or "{}")
                edition_id = raw.get("edition_id")
            except (TypeError, ValueError):
                edition_id = None
            if edition_id is None and kind == "compose":
                row = (
                    await session.execute(
                        sql(
                            "select id from editions where profile_id=:p"
                            " order by created_at desc limit 1"
                        ),
                        {"p": profile_id},
                    )
                ).first()
                edition_id = row[0] if row else None
            edition_items: list[str] = []
            plan: Any = None
            page_count = None
            if edition_id:
                edition_items = sorted(
                    str(r[0])
                    for r in (
                        await session.execute(
                            sql("select item_version_id from edition_items where edition_id=:e"),
                            {"e": edition_id},
                        )
                    ).all()
                )
                plan_row = (
                    await session.execute(
                        sql("select composer_plan, page_count from editions where id=:e"),
                        {"e": edition_id},
                    )
                ).one()
                plan, page_count = plan_row[0], plan_row[1]
            material_urls: set[str] = set()
            if edition_items:
                rows = (
                    await session.execute(
                        sql("select payload from item_versions where id = any(:ids)"),
                        {"ids": [uuid.UUID(one) for one in edition_items]},
                    )
                ).all()
                for (payload,) in rows:
                    if isinstance(payload, str):
                        payload = json.loads(payload)
                    _collect_urls(payload, material_urls)
        await engine.dispose()

    placed, measured = _plan_facts(plan) if plan is not None else (set(), set())
    decoded_urls = sorted({p["url"] for p in pictures})
    result: dict[str, Any] = {
        "mode": args.mode,
        "client": bool(args.client),
        "job_id": job_id,
        "error": error,
        "job_state": job[0],
        "job_error": job[1],
        "wall_ms": round(wall_ms, 1),
        "pool_items": pool_items,
        "edition_items": len(edition_items),
        "edition_material_urls": len(material_urls),
        "plan_picture_urls": len(placed),
        "plan_pictures_measured": len(measured),
        "pictures_decoded": len(pictures),
        "distinct_decoded": len(decoded_urls),
        "decoded_placed": len(set(decoded_urls) & placed),
        "decoded_material": len(set(decoded_urls) & material_urls),
        "plan_page_count": page_count,
        "ms": {k: round(v, 1) for k, v in sorted(ms.items())},
        "calls": dict(sorted(calls.items())),
        "model_ms": {k: round(v, 1) for k, v in sorted(model_ms.items())},
        "model_calls": dict(sorted(model_calls.items())),
        "sessions": dict(sorted(sessions.items())),
        "per_picture": pictures,
        "decoded_urls": decoded_urls,
        "plan_digest": plan_digest(plan) if plan is not None else None,
        "editorial_digest": part_digest(plan, "editorial") if plan is not None else None,
        "critic_digest": part_digest(plan, "critic") if plan is not None else None,
        "plan_picture_digests": sorted(
            hashlib.sha256(json.dumps(pic, sort_keys=True).encode()).hexdigest()[:12]
            for pic in _plan_pictures(plan)
        )
        if plan is not None
        else [],
        "edition_item_digests": _edition_item_digests(edition_items),
    }
    if args.json:
        (out_dir / f"{args.mode}{'-client' if args.client else ''}.json").write_text(
            json.dumps(result, indent=1)
        )
        if plan is not None:
            (out_dir / f"{args.mode}{'-client' if args.client else ''}.plan.json").write_text(
                json.dumps(normalise_plan(plan), sort_keys=True, indent=1)
            )
    return result


def _plan_pictures(plan: Any) -> list[Any]:
    found: list[Any] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            pic = node.get("picture")
            if isinstance(pic, dict) and isinstance(pic.get("url"), str):
                found.append(pic)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(plan)
    return found


def _edition_item_digests(edition_items: list[str]) -> list[str]:
    """`edition_items` is a list of item_version ids (run-local); its shape is order plus count."""
    return [hashlib.sha256(one.encode()).hexdigest()[:8] for one in edition_items]


def leaderboard(result: dict[str, Any]) -> str:
    """The worst-first leaderboard: each measured function by ms, then the models, then counts."""
    lines: list[str] = []
    stage = result["ms"].get("ComposeService.compose", 0.0) + result["ms"].get(
        "refresh_profile_sources", 0.0
    )
    picture_stage = result["ms"].get("measure_owed", 0.0)
    wall = result["wall_ms"]
    lines.append(f"mode={result['mode']} client={result['client']} wall={wall} ms")
    lines.append(
        f"  stages: refresh={result['ms'].get('refresh_profile_sources', 0.0)}"
        f" pictures={picture_stage} compose={result['ms'].get('ComposeService.compose', 0.0)}"
        f" other={round(max(0.0, wall - stage - picture_stage), 1)}"
    )
    lines.append(
        f"  pictures: decoded={result['pictures_decoded']}"
        f" distinct={result['distinct_decoded']} placed_needed={result['plan_picture_urls']}"
        f" placed_measured={result['plan_pictures_measured']}"
        f" decoded_placed={result['decoded_placed']}"
        f" edition_items={result['edition_items']} pool={result['pool_items']}"
    )
    lines.append("  WORST FIRST (ms, calls):")
    rows = sorted(result["ms"].items(), key=lambda kv: kv[1], reverse=True)
    for name, value in rows:
        if value <= 0:
            continue
        lines.append(f"    {value:9.1f}  {result['calls'].get(name, 0):4d}x  {name}")
    if result["model_ms"]:
        lines.append("  models (inference ms, runs, sessions):")
        for name, value in sorted(result["model_ms"].items(), key=lambda kv: kv[1], reverse=True):
            lines.append(
                f"    {value:9.1f}  {result['model_calls'].get(name, 0):4d} runs"
                f"  {result['sessions'].get(name, 0)} sess  {name}"
            )
    return "\n".join(lines)


def compare(base: dict[str, Any], tip: dict[str, Any]) -> str:
    """The base -> tip table: each stage's ms, speedup, the model floor, and identity."""
    keys = [
        ("wall", base["wall_ms"], tip["wall_ms"]),
        (
            "refresh",
            base["ms"].get("refresh_profile_sources", 0.0),
            tip["ms"].get("refresh_profile_sources", 0.0),
        ),
        ("pictures", base["ms"].get("measure_owed", 0.0), tip["ms"].get("measure_owed", 0.0)),
        (
            "compose",
            base["ms"].get("ComposeService.compose", 0.0),
            tip["ms"].get("ComposeService.compose", 0.0),
        ),
    ]
    lines = ["stage            base ms     tip ms    x faster"]
    for name, b, t in keys:
        x = f"{b / t:.1f}x" if t > 0 and b > 0 else "n/a"
        lines.append(f"{name:12s} {b:11.1f} {t:10.1f}   {x:>8s}")
    lines.append("")
    lines.append("models (base ms -> tip ms):")
    for model in sorted(set(base["model_ms"]) | set(tip["model_ms"])):
        b = base["model_ms"].get(model, 0.0)
        t = tip["model_ms"].get(model, 0.0)
        lines.append(
            f"  {model:32s} {b:9.1f} -> {t:8.1f}"
            f"  runs {base['model_calls'].get(model, 0)} -> {tip['model_calls'].get(model, 0)}"
        )
    lines.append("")
    lines.append("pictures processed vs needed:")
    for prefix, row in (("base", base), ("tip ", tip)):
        lines.append(
            f"  {prefix}: decoded={row['pictures_decoded']} distinct={row['distinct_decoded']}"
            f" placed_needed={row['plan_picture_urls']}"
            f" placed_measured={row['plan_pictures_measured']}"
            f" decoded_placed={row['decoded_placed']}"
        )
    identity = []
    plan_same = base["plan_digest"] == tip["plan_digest"]
    identity.append("plan_digest " + ("EQUAL" if plan_same else "DIFFERS"))
    if base.get("editorial_digest") or tip.get("editorial_digest"):
        same = base.get("editorial_digest") == tip.get("editorial_digest")
        identity.append("editorial (the paper) " + ("EQUAL" if same else "DIFFERS"))
        same = base.get("critic_digest") == tip.get("critic_digest")
        identity.append("critic (proofing) " + ("EQUAL" if same else "DIFFERS"))
    identity.append(
        "plan_picture_digests "
        + ("EQUAL" if base["plan_picture_digests"] == tip["plan_picture_digests"] else "DIFFERS")
    )
    identity.append(
        "edition_items "
        + ("EQUAL" if base["edition_item_digests"] == tip["edition_item_digests"] else "DIFFERS")
    )
    lines.append("")
    lines.append("identity: " + " · ".join(identity))
    lines.append(
        "  plan_digest base=" + str(base["plan_digest"]) + " tip=" + str(tip["plan_digest"])
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--mode",
        choices=("first-edition", "first-pool", "ingest", "repeat"),
        default="first-edition",
    )
    parser.add_argument("--client", action="store_true", help="hand work_tick an httpx client")
    parser.add_argument("--out", default="harness-local/cache/pictures-probe")
    parser.add_argument("--json", action="store_true", help="write the raw result beside the dir")
    parser.add_argument("--compare", default=None, help="a base run's raw JSON to compare against")
    args = parser.parse_args(argv)
    args.out_dir = prepare_out(args.out)
    result = asyncio.run(run(args))
    print(leaderboard(result))
    if args.compare:
        base = json.loads(Path(args.compare).read_text())
        print()
        print(compare(base, result))
    return 0 if result["error"] is None else 1


if __name__ == "__main__":
    sys.exit(main())
