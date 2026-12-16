#!/usr/bin/env python3
"""Fault-injection drills for The Daily Tea (prototype, phase-4 task #16 first half).

Each drill injects an *environment/process-level* fault only (no app code changes),
runs the smallest proving check, asserts the *stated fallback* (not merely
"doesn't crash"), and restores (subprocess-local env; scratch DB dropped).

    D1  absent corpus   TDT_CORPUS_DIR/TDT_REFETCHED_CORPUS/TDT_MEASURED_CORPUS
                        -> clean SKIPs with corpus reasons, exit 0
    D2  absent models   MATTE_MODEL_DIR=<empty dir>
                        -> matte states model_absent (not over_budget), exit 0
    D3  shrunk ceiling  EDITION_PAGES_MAX=2
                        -> resolver probe live; in-pytest trio passes by fixture
                           pin (FINDING: env parameter inert under conftest strip)
    D4  drifted DB      scratch DB stamped at head's parent revision
                        -> TestDatabaseDriftError fast, remedy names upgrade head
    D5  hung check      deliberately spinning python child
                        -> watchdog SIGUSR1s the process group; the child's
                           faulthandler self-dump is captured with no macOS
                           crash report (the sampler itself is drilled)

Watchdog: every check child runs with PYTHONFAULTHANDLER=1 armed (clean_env)
plus a SIGUSR1 self-dump sitecustomize shim on PYTHONPATH. At the check's
timeout_s the runner SIGUSR1s the child's process group: the shim dumps all
thread stacks to the real stderr and the child exits 124 itself — no SIGABRT,
so macOS ReportCrash writes no Python-*.ips dialog. A child that survives the
SIGUSR1 grace (shim blocked/deferred) escalates to the old SIGABRT path
(faulthandler fatal dump, crash report and all), then SIGKILL; a shape that
ignores PYTHONPATH (isolated/-S interpreters — none of the shapes here) dies
on SIGUSR1's default action with no dump, degrading to the bounded tail.
A bounded sample (~60 lines, app frames first) lands in summary.json and an
unexpected timeout FAILs with reason "timeout + stack sample". Normal
completion is unchanged. SIGABRT-first was the old design; its stack evidence
was identical, but every firing cost a user-visible crash dialog.
py-spy was rejected for this (macOS attach needs root); faulthandler is in-band.

Run:  uv run python scripts/run_drills.py [--only D1,D4] [--no-memguard] [--keep]  (or: make drills)
Logs: /tmp/drills/logs/<drill>-<check>.log ; summary: /tmp/drills/logs/summary.json
Exit: 0 = no FAIL (PASS_WITH_FINDING is a pass with a documented defect),
      1 = at least one FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]  # scripts/ lives at repo root
# One guard, one implementation: harness-local/agent-workflow/memguard.sh is a shim to this file
# (it used to be a pre-receipt copy, so the documented path and the drills ran different code).
MEMGUARD = REPO / "scripts" / "memguard.sh"
LOGDIR = Path("/tmp/drills/logs")  # noqa: S108 - evidence scratch, never shipped
WORK = Path(f"/tmp/drills/work-{os.getpid()}")  # noqa: S108 - drill scratch, never shipped

# Parameters a drill must never inherit from the ambient shell of another drill/lane.
DRILL_PARAMETERS = [
    "TDT_CORPUS_DIR",
    "TDT_REFETCHED_CORPUS",
    "TDT_MEASURED_CORPUS",
    "MATTE_MODEL_DIR",
    "MATTE_TOOLS",
    "EDITION_PAGES_MAX",
    "TEST_DATABASE_URL",
    "PYTEST_XDIST_WORKER",
    "PYTHONFAULTHANDLER",
]

# Watchdog bounds: after SIGUSR1 the group gets USR1_GRACE_S to self-dump and
# exit, then SIGABRT (fallback only), then SIGKILL. Memguard's own timeout
# sits further out as a backstop (its SIGKILL must not preempt the dump); its
# memory kill is unchanged.
USR1_GRACE_S = 5
ABORT_GRACE_S = 10
KILL_GRACE_S = 5
MEMGUARD_BACKSTOP_S = 30
STACK_SAMPLE_LIMIT = 60

# SIGUSR1 self-dump shim: written into the scratch workdir and prepended to
# every child's PYTHONPATH (clean_env), so site.py imports it as
# `sitecustomize` at interpreter startup in all child shapes drills use
# (direct python, `uv run python -c`, `uv run pytest`). It registers one
# handler: on SIGUSR1, dump all thread stacks via faulthandler to the real
# stderr and os._exit(124). The real stderr is fd 2 dup'd at import time —
# before e.g. pytest capture redirects fd 2 — so the dump reaches the
# runner's pipe even though _exit skips pytest's capture flush. Normal
# completion never signals, so the shim is inert on the happy path.
SHIM_DIR = WORK / "watchdog-shim"
SHIM_MARKER = "DRILLS_WATCHDOG_SIGUSR1_DUMP"
_SHIM_TEMPLATE = """\
# Auto-written by scripts/run_drills.py (drills watchdog); reached via PYTHONPATH.
# On SIGUSR1: dump all thread stacks to the real stderr, then exit 124.
# No SIGABRT — a fatal-signal dump makes macOS ReportCrash write Python-*.ips.
import faulthandler as _fh
import os as _os
import signal as _sig
import sys as _sys

_MARKER = "__SHIM_MARKER__"
try:
    _REAL_ERR = _os.dup(2)
except OSError:
    _REAL_ERR = None


def _dump_and_exit(signum, frame):
    try:
        if _REAL_ERR is not None:
            _f = _os.fdopen(_os.dup(_REAL_ERR), "w")
            _owned = True
        else:
            _f, _owned = _sys.stderr, False
        try:
            _f.write(_MARKER + "\\n")
            _fh.dump_traceback(file=_f)
            _f.flush()
        finally:
            if _owned:
                _f.close()
        _sys.stdout.flush()
        _sys.stderr.flush()
    except Exception:
        pass
    finally:
        _os._exit(124)


try:
    _sig.signal(_sig.SIGUSR1, _dump_and_exit)
except Exception:
    pass
"""


def ensure_shim() -> Path:
    """Write the SIGUSR1 sitecustomize shim into the scratch workdir."""
    SHIM_DIR.mkdir(parents=True, exist_ok=True)
    target = SHIM_DIR / "sitecustomize.py"
    src = _SHIM_TEMPLATE.replace("__SHIM_MARKER__", SHIM_MARKER)
    if not target.is_file() or target.read_text() != src:
        target.write_text(src)
    return SHIM_DIR


RESULTS: list[dict] = []


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in DRILL_PARAMETERS}
    env.update(extra or {})
    # Arm faulthandler in every drill child (uv-run python, pytest, probes):
    # env is the one mechanism that reaches all shapes without argv surgery.
    # Forced after `extra` — a drill child is always samplable by the watchdog.
    env["PYTHONFAULTHANDLER"] = "1"
    # Prepend the SIGUSR1 self-dump shim (see ensure_shim): a caller's own
    # PYTHONPATH (e.g. D2/D3's backend/) stays intact behind it.
    shim = str(ensure_shim())
    parts = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != shim]
    env["PYTHONPATH"] = os.pathsep.join([shim, *parts])
    return env


def stack_sample(out: str, limit: int = STACK_SAMPLE_LIMIT) -> list[str]:
    """Bounded faulthandler dump from `out`: header, app frames first, then context.

    Accepts both dump shapes: the bare SIGUSR1 self-dump (the shim's marker
    line followed by `Thread 0x...` blocks from dump_traceback) and the
    legacy SIGABRT fallback block (`Fatal Python error: ...`). Takes the last
    dump block, surfaces frames in app code / `<string>` probes ahead of
    stdlib noise, and caps the result at `limit` lines. No dump marker ->
    bounded non-empty tail.
    """

    def is_header(ln: str) -> bool:
        s = ln.strip()
        return (
            s.startswith("Fatal Python error")
            or s == SHIM_MARKER
            or s.startswith(("Thread 0x", "Current thread 0x"))
        )

    lines = out.splitlines()
    # A dump group opens at its marker/Fatal line; bare Thread headers alone
    # (no marker seen) open at the first one. Latest group wins.
    starts = [
        i
        for i, ln in enumerate(lines)
        if ln.strip() == SHIM_MARKER or ln.startswith("Fatal Python error")
    ]
    if not starts:
        starts = [
            i
            for i, ln in enumerate(lines)
            if ln.strip().startswith(("Thread 0x", "Current thread 0x"))
        ][:1]
    if not starts:
        return [ln for ln in lines if ln.strip()][-limit:]
    block = [ln for ln in lines[starts[-1] :] if ln.strip()]

    def is_app_frame(ln: str) -> bool:
        stripped = ln.strip()
        if not stripped.startswith('File "'):
            return False
        path = stripped.split('"', 2)[1] if stripped.count('"') >= 2 else ""
        return (
            path == "<string>"
            or str(REPO) in path
            or "/app/" in path
            or path.startswith("backend/")
        )

    sample: list[str] = []
    seen: set[str] = set()

    def add(ln: str) -> None:
        if ln not in seen and len(sample) < limit:
            seen.add(ln)
            sample.append(ln)

    for ln in block:
        if is_header(ln):
            add(ln)
    for ln in block:
        if is_app_frame(ln):
            add(ln)
    for ln in block:
        add(ln)
    return sample


def _signal_group(pid: int, sig: signal.Signals) -> None:
    # Already gone (the good case) or nothing left we may signal: both fine.
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pid, sig)


def run_check(
    name: str,
    argv: list[str],
    *,
    env_extra=None,
    cwd=REPO,
    timeout_s: int = 120,
    mem_mb: int = 2048,
    use_memguard=True,
    log_name: str | None = None,
    expect_timeout: bool = False,
) -> dict:
    """Run one proving check (memguard-wrapped), log it, return timing/excerpt.

    Watchdog: the child leads its own process group (`start_new_session`). If
    it outlives `timeout_s`, the runner SIGUSR1s the group — the shim
    sitecustomize (armed by clean_env) dumps every thread's stack to the real
    stderr and the child exits 124 itself, so no macOS crash report is
    written. A survivor of the SIGUSR1 grace escalates to SIGABRT (the old
    faulthandler fatal dump), then SIGKILL after their graces. If the shim
    never imported (a shape ignoring PYTHONPATH), SIGUSR1's default action
    kills the group without a dump: `stack_sample` degrades to the bounded
    tail and the drill still FAILs on the timeout itself.
    `timed_out`/`stack_sample` ride along in the result; `expect_timeout=True`
    marks a drill that times out on purpose (D5), so the generic FAIL forcing
    in record() does not fire for it. Normal completion returns exactly what
    it returned before the watchdog existed, plus the (empty) watchdog fields.
    """
    cmd = list(argv)
    if use_memguard and MEMGUARD.is_file():
        # Backstop only: the watchdog owns timeout_s. Memguard at timeout_s
        # would SIGKILL the tree mid-hang and destroy the very stacks we want.
        cmd = [str(MEMGUARD), str(mem_mb), str(timeout_s + MEMGUARD_BACKSTOP_S), *cmd]
    t0 = time.monotonic()
    proc = subprocess.Popen(  # noqa: S603 - fixed internal argv lists, no shell
        cmd,
        cwd=str(cwd),
        env=clean_env(env_extra),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        _signal_group(proc.pid, signal.SIGUSR1)
        try:
            stdout, stderr = proc.communicate(timeout=USR1_GRACE_S)
        except subprocess.TimeoutExpired:
            # Shim absent or its handler deferred (e.g. parked in a long C
            # call): the old SIGABRT path still buys a faulthandler fatal
            # dump — at the price of a macOS crash report — then SIGKILL.
            _signal_group(proc.pid, signal.SIGABRT)
            try:
                stdout, stderr = proc.communicate(timeout=ABORT_GRACE_S)
            except subprocess.TimeoutExpired:
                _signal_group(proc.pid, signal.SIGKILL)
                try:
                    stdout, stderr = proc.communicate(timeout=KILL_GRACE_S)
                except subprocess.TimeoutExpired:
                    _signal_group(proc.pid, signal.SIGKILL)
                    stdout, stderr = proc.communicate(timeout=KILL_GRACE_S)
    wall = time.monotonic() - t0
    out = stdout + stderr
    if timed_out:
        out = (
            f"WATCHDOG TIMEOUT after {timeout_s}s: SIGUSR1 to process group "
            f"{proc.pid} (SIGABRT/SIGKILL escalation on grace expiry); "
            f"faulthandler stack sample in stderr below\n" + out
        )
    rc = 124 if timed_out else proc.returncode
    log = LOGDIR / f"{log_name or name}.log"
    log.write_text(out)
    tail = [ln for ln in out.splitlines() if ln.strip()][-6:]
    return {
        "check": name,
        "rc": rc,
        "wall_s": round(wall, 2),
        "log": str(log),
        "tail": tail,
        "out": out,
        "pid": proc.pid,
        "timed_out": timed_out,
        "expect_timeout": expect_timeout,
        "timeout_s": timeout_s,
        "stack_sample": stack_sample(out) if timed_out else [],
    }


def excerpt(out: str, *needles: str, width: int = 300) -> list[str]:
    hits = []
    for ln in out.splitlines():
        if any(n in ln for n in needles):
            hits.append(ln.strip()[:width])
    return hits[:4]


def record(
    drill: str,
    fault: str,
    verdict: str,
    wall: float,
    checks: list[dict],
    asserts: dict[str, bool],
    notes: list[str],
) -> None:
    # An unexpected watchdog timeout FAILs the drill even if every stated
    # assertion happened to hold: the hang itself is the finding, and the
    # captured stack sample is its evidence (full dump stays in the log).
    unexpected = [c for c in checks if c.get("timed_out") and not c.get("expect_timeout")]
    if unexpected:
        verdict = "FAIL"
        asserts = {**asserts, "no check timed out (watchdog stack sample captured)": False}
        notes = [
            *notes,
            "timeout + stack sample: "
            + ", ".join(
                f"{c['check']} ({len(c.get('stack_sample', []))} lines in summary; "
                f"full dump in {c['log']})"
                for c in unexpected
            ),
        ]
    summary_checks = []
    for c in checks:
        entry = {k: c[k] for k in ("check", "rc", "wall_s", "log", "tail")}
        if c.get("timed_out"):
            entry["timed_out"] = True
            entry["stack_sample"] = c.get("stack_sample", [])
        summary_checks.append(entry)
    RESULTS.append(
        {
            "drill": drill,
            "fault": fault,
            "verdict": verdict,
            "wall_s": round(wall, 2),
            "checks": summary_checks,
            "assertions": asserts,
            "notes": notes,
        }
    )
    print(f"\n[{drill}] {verdict}  wall={wall:.1f}s  fault: {fault}")
    for c in checks:
        print(f"  check {c['check']}: rc={c['rc']} wall={c['wall_s']}s log={c['log']}")
    for k, v in asserts.items():
        print(f"  {'ok ' if v else 'BAD'} {k}")
    for n in notes:
        print(f"  note: {n}")


# ---------------------------------------------------------------- D1
def d1(use_memguard: bool) -> None:
    t0 = time.monotonic()
    absent = WORK / "absent"
    if absent.exists():
        raise AssertionError("absent-corpus fixture must not exist")
    env = {
        "TDT_CORPUS_DIR": str(absent / "real"),
        "TDT_REFETCHED_CORPUS": str(absent / "refetched"),
        "TDT_MEASURED_CORPUS": str(absent / "measured"),
    }
    c = run_check(
        "D1",
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "-rs",
            "backend/tests/test_curated_hash_order.py",
            "backend/tests/test_facts_discussion.py",
        ],
        env_extra=env,
        timeout_s=120,
        use_memguard=use_memguard,
        log_name="D1-pytest",
    )
    out = c["out"]
    asserts = {
        "exit 0": c["rc"] == 0,
        "4 passed, 2 skipped": "4 passed, 2 skipped" in out,
        "hash_order skip reason": "the private corpus is absent" in out,
        "facts_discussion skip reason": "the owner's corpus is not in this checkout" in out,
        "no failures/errors": "failed" not in out.lower().split("passed")[-1]
        and "error" not in out.lower().split("passed")[-1],
        "fast (<60s; present-corpus hash_order alone is ~70s slow-marked)": c["wall_s"] < 60,
    }
    verdict = "PASS" if all(asserts.values()) else "FAIL"
    record(
        "D1",
        "TDT_CORPUS_DIR/TDT_REFETCHED_CORPUS/TDT_MEASURED_CORPUS -> "
        "nonexistent paths under scratch",
        verdict,
        time.monotonic() - t0,
        [c],
        asserts,
        ["excerpts: " + " | ".join(excerpt(out, "SKIPPED", "passed"))],
    )


# ---------------------------------------------------------------- D2
def d2(use_memguard: bool) -> None:
    t0 = time.monotonic()
    empty = WORK / "empty-models"
    empty.mkdir(parents=True, exist_ok=True)  # exists, but holds no model files
    probe = (
        "from app.core import matte\n"
        "rows=[r for r in matte.tools().rows if r.kind=='photo']\n"
        "present=sum(r.path.is_file() for r in rows)\n"
        "light=min(r.peak_mb for r in rows)\n"
        "row,why=matte.choice(url='https://platform.theverge.com/a.jpg',"
        " picture_kind=None, width=2040, peak_mb=light)\n"
        "print(f'DRILL_D2 row={row} why={why} files_present={present} light_peak_mb={light}')\n"
        "assert row is None and why=='model_absent' and present==0, (row, why, present)\n"
    )
    env = {"MATTE_MODEL_DIR": str(empty), "PYTHONPATH": str(REPO / "backend")}
    p = run_check(
        "D2-probe",
        ["uv", "run", "python", "-c", probe],
        env_extra=env,
        timeout_s=60,
        use_memguard=use_memguard,
        log_name="D2-probe",
    )
    c = run_check(
        "D2",
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "-rs",
            "backend/tests/test_matte.py::test_a_machine_that_cannot_spare_the_heavy_model_states_the_fallback_row",
            "backend/tests/test_picture_sizes.py::test_a_decode_pass_states_a_subject_and_a_cut_out_answer",
        ],
        env_extra={"MATTE_MODEL_DIR": str(empty)},
        timeout_s=180,
        use_memguard=use_memguard,
        log_name="D2-pytest",
    )
    asserts = {
        "probe exit 0": p["rc"] == 0,
        "probe states model_absent (row=None)": "DRILL_D2 row=None why=model_absent" in p["out"],
        "probe: zero photo model files present": "files_present=0" in p["out"],
        "probe: not over_budget confusion": "why=over_budget" not in p["out"],
        "pytest exit 0": c["rc"] == 0,
        "pytest 2 passed": "2 passed" in c["out"],
    }
    verdict = "PASS" if all(asserts.values()) else "FAIL"
    record(
        "D2",
        "MATTE_MODEL_DIR=<empty scratch dir> (no model files present)",
        verdict,
        time.monotonic() - t0,
        [p, c],
        asserts,
        ["excerpts: " + " | ".join(excerpt(p["out"], "DRILL_D2") + excerpt(c["out"], "passed"))],
    )


# ---------------------------------------------------------------- D3
def d3(use_memguard: bool) -> None:
    t0 = time.monotonic()
    dummy = {
        "DATABASE_URL": "postgresql+psycopg://u:pw@localhost:5432/dailytea_dummy",
        "SECRETS_KEY": "drill-dummy-secrets-key-at-least-32-bytes",
        "PYTHONPATH": str(REPO / "backend"),
    }
    probe = (
        "from app.composition.page_bounds import edition_pages_max\n"
        "print(f'DRILL_D3 edition_pages_max={edition_pages_max()}')\n"
    )
    live = run_check(
        "D3-probe-live",
        ["uv", "run", "--project", str(REPO), "python", "-c", probe],
        env_extra={**dummy, "EDITION_PAGES_MAX": "2"},
        cwd=WORK,
        timeout_s=60,
        use_memguard=use_memguard,
        log_name="D3-probe-live",
    )
    strip = (
        "import os\n"
        "for k in list(os.environ):\n"
        "    if k.startswith(('DATABASE_','TDT_')) or k=='SECRETS_KEY': del os.environ[k]\n"
        "from app.composition.page_bounds import edition_pages_max\n"
        "print(f'DRILL_D3 edition_pages_max={edition_pages_max()}')\n"
    )
    stripped = run_check(
        "D3-probe-stripped",
        ["uv", "run", "--project", str(REPO), "python", "-c", strip],
        env_extra={"EDITION_PAGES_MAX": "2", "PYTHONPATH": str(REPO / "backend")},
        cwd=WORK,
        timeout_s=60,
        use_memguard=use_memguard,
        log_name="D3-probe-stripped",
    )
    trio = (
        "test_page_ceiling_fails_instead_of_returning_a_partial_paper or "
        "test_the_ceiling_cuts_instead_of_stacking_placements or "
        "test_an_overflowing_item_is_cut_moved_for_space"
    )

    def trio_run(tag: str, pages: str) -> dict:
        return run_check(
            tag,
            ["uv", "run", "pytest", "-q", "-rs", "backend/tests/test_layout_pages.py", "-k", trio],
            env_extra={"EDITION_PAGES_MAX": pages},
            timeout_s=120,
            use_memguard=use_memguard,
            log_name=tag,
        )

    t2 = trio_run("D3-trio-env2", "2")
    t999 = trio_run("D3-trio-env999", "999")
    tail = run_check(
        "D3-tail-env2",
        [
            "uv",
            "run",
            "pytest",
            "-q",
            "-rs",
            "backend/tests/test_layout_pages.py",
            "-k",
            "test_a_tail_lost_at_the_ceiling_says_so",
        ],
        env_extra={"EDITION_PAGES_MAX": "2"},
        timeout_s=120,
        use_memguard=use_memguard,
        log_name="D3-tail-env2",
    )
    checks = [live, stripped, t2, t999, tail]
    asserts = {
        "resolver probe (dummy DATABASE_URL/SECRETS_KEY, cwd without .env): env=2 -> 2": (
            "DRILL_D3 edition_pages_max=2" in live["out"]
        ),
        "resolver under conftest-like strip: env=2 -> falls back to 100": (
            "DRILL_D3 edition_pages_max=100" in stripped["out"]
        ),
        "ceiling trio passes at EDITION_PAGES_MAX=2": t2["rc"] == 0 and "3 passed" in t2["out"],
        "ceiling trio also passes at EDITION_PAGES_MAX=999 (fixture masks env)": t999["rc"] == 0
        and "3 passed" in t999["out"],
        "non-fixture tail test passes at env=2 despite 99 fillers (env inert in pytest)": tail["rc"]
        == 0
        and "1 passed" in tail["out"],
    }
    # All assertions holding *proves the finding*: the env parameter is live in a real
    # process but inert inside pytest (conftest strips DATABASE_*/SECRETS_KEY and
    # chdirs off .env, so load_settings() raises and the resolver falls back to
    # 100; the trio additionally pins the ceiling via the page_ceiling fixture).
    verdict = "PASS_WITH_FINDING" if all(asserts.values()) else "FAIL"
    record(
        "D3",
        "EDITION_PAGES_MAX=2 (vs 999 control)",
        verdict,
        time.monotonic() - t0,
        checks,
        asserts,
        [
            "FINDING: trio cannot detect a broken EDITION_PAGES_MAX env parameter; "
            "only the fresh-process resolver probe can."
        ],
    )


# ---------------------------------------------------------------- D4
def d4(use_memguard: bool) -> None:
    t0 = time.monotonic()
    checks: list[dict] = []
    asserts: dict[str, bool] = {}
    notes: list[str] = []
    scratch_name = f"tdt_drill_{uuid.uuid4().hex[:12]}"
    server = url = None
    try:
        sys.path.insert(0, str(REPO / "backend"))
        # Local imports: backend/ must reach sys.path first (inserted above).
        from sqlalchemy.engine import make_url

        from app.db import to_sync_url
        from tests import db_server as ds

        raw = os.environ.get("TEST_DATABASE_URL")
        if not raw:
            for line in (REPO / ".env").read_text().splitlines():
                if line.startswith("DATABASE_URL="):
                    raw = line.split("=", 1)[1].strip()
                    break
        if not raw:
            raise AssertionError("no server URL: set TEST_DATABASE_URL or DATABASE_URL in .env")
        server = make_url(to_sync_url(raw))
        asserts["server is local (scratch creation is safe)"] = ds.is_local(server)
        if not ds.is_local(server):
            raise AssertionError(f"refusing non-local server host={server.host}")
        url = server.set(database=scratch_name)
        head = ds.code_head()
        old = ds._script_directory().get_revision(head).down_revision
        if not isinstance(old, str):
            raise AssertionError(f"head {head} has no single parent revision to stamp: {old!r}")
        ds.create_database(server, scratch_name)
        m = ds.migrate(url, "stamp", old)
        rev = ds.database_revision(url)
        asserts["scratch stamped at old revision"] = m.returncode == 0 and rev == old
        asserts["old != head"] = old != head
        notes.append(
            f"scratch={scratch_name} host={server.host}:{server.port} "
            f"stamped={rev} head={head} (stamp only; no downgrade run)"
        )

        g0 = time.monotonic()
        msg, guard_err = "", None
        try:
            ds.require_database_at_head(url)
        except ds.TestDatabaseDriftError as exc:  # single probe, not a loop
            guard_err, msg = type(exc).__name__, str(exc)
        guard_s = time.monotonic() - g0
        pw = server.password or ""
        asserts["guard raises TestDatabaseDriftError"] = guard_err == "TestDatabaseDriftError"
        asserts["guard fast (<10s)"] = guard_s < 10
        asserts["message names old rev + head"] = old in msg and head in msg
        asserts["message names remedy: alembic upgrade head via $TEST_DATABASE_URL"] = (
            "upgrade head" in msg
            and 'DATABASE_URL="$TEST_DATABASE_URL"' in msg
            and "alembic upgrade head" in msg
        )
        asserts["message leaks no password"] = not pw or pw not in msg
        notes.append(f"guard elapsed={guard_s:.2f}s; msg: {msg[:260]}")

        # Integration: one small DB node, single process (no xdist worker
        # provisioning, which would create a fresh head DB and mask drift).
        c = run_check(
            "D4",
            [
                "uv",
                "run",
                "pytest",
                "-q",
                "-rs",
                "backend/tests/test_editions_list_index.py::test_editions_list_index_exists",
            ],
            env_extra={"TEST_DATABASE_URL": url.render_as_string(hide_password=False)},
            timeout_s=120,
            use_memguard=use_memguard,
            log_name="D4-pytest",
        )
        checks.append(c)
        out = c["out"]
        asserts["pytest exits non-zero"] = c["rc"] != 0
        asserts["pytest error is TestDatabaseDriftError (ERROR at fixture setup)"] = (
            "TestDatabaseDriftError" in out and "1 error" in out
        )
        asserts["pytest output names remedy (upgrade head)"] = "upgrade head" in out
        asserts["pytest output names scratch DB"] = scratch_name in out
        asserts["pytest wall (<60s incl. startup; guard itself <10s above)"] = c["wall_s"] < 60
        notes.append("excerpts: " + " | ".join(excerpt(out, "TestDatabaseDriftError", "error in")))
    except Exception as exc:  # a drill must report, not crash the runner
        asserts[f"setup completed ({type(exc).__name__}: {exc})"] = False
    finally:
        restored = False
        if server is not None:
            try:
                from tests import db_server as ds

                ds.drop_database(server, scratch_name)
                restored = not ds.database_exists(server, scratch_name)
            except Exception as exc:  # teardown must not mask the drill verdict
                notes.append(f"teardown failed: {type(exc).__name__}: {exc}")
        asserts["scratch DB dropped (exists==False)"] = restored
        if server is not None:
            notes.append(f"restored: scratch exists after drop = {not restored}")
    verdict = "PASS" if all(asserts.values()) else "FAIL"
    record(
        "D4",
        "scratch DB stamped at head's parent revision; TEST_DATABASE_URL points at it",
        verdict,
        time.monotonic() - t0,
        checks,
        asserts,
        notes,
    )


def _crash_reports() -> set[str]:
    """Filenames of macOS Python crash reports (empty off macOS/no such dir)."""
    reports = Path.home() / "Library/Logs/DiagnosticReports"
    if not reports.is_dir():
        return set()
    return {p.name for p in reports.glob("Python-*.ips")}


# ---------------------------------------------------------------- D5
def d5(use_memguard: bool) -> None:
    """Drill the sampler itself: a hung child must leave a stack, not just die.

    Spawns a deliberately spinning python snippet through the same run_check /
    memguard path as D1-D4 with a 3s watchdog, asserts the faulthandler dump
    was captured with the spinning frame, that the whole process group is
    reliably gone afterwards (no orphaned spinner left on the machine), and
    that no new macOS Python-*.ips crash report appeared — the SIGUSR1
    self-dump must not become a user-visible "Python quit unexpectedly".
    (Attribution is by filename delta over this drill's short window; a
    concurrent lane aborting in the same seconds would show up here — the
    note names the files so a confound is diagnosable, not silent.)
    """
    t0 = time.monotonic()
    reports_before = _crash_reports()
    code = (
        "print('DRILL_D5 spinning', flush=True)\n"
        "def spin_forever():\n"
        "    while True:\n"
        "        pass\n"
        "spin_forever()\n"
    )
    c = run_check(
        "D5",
        ["uv", "run", "python", "-c", code],
        timeout_s=3,
        use_memguard=use_memguard,
        log_name="D5-watchdog",
        expect_timeout=True,
    )
    try:
        os.killpg(c["pid"], 0)
        group_gone = False
    except ProcessLookupError:
        group_gone = True
    except PermissionError:
        group_gone = False
    if SHIM_MARKER not in c["out"]:
        # SIGABRT fallback was (or may have been) taken: ReportCrash lags an
        # abort by seconds, so give it a short window to attribute honestly
        # instead of counting before the report lands.
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline and _crash_reports() == reports_before:
            time.sleep(0.25)
    reports_after = _crash_reports()
    new_reports = sorted(reports_after - reports_before)
    sample = c["stack_sample"]
    asserts = {
        "watchdog fired at the 3s deadline (timed_out)": c["timed_out"] is True,
        "rc 124 (timeout convention)": c["rc"] == 124,
        "child started (marker before the spin)": "DRILL_D5 spinning" in c["out"],
        "faulthandler dump captured (SIGUSR1 self-dump or SIGABRT fallback)": any(
            ln.strip() == SHIM_MARKER
            or ln.startswith(("Fatal Python error", "Thread 0x", "Current thread 0x"))
            for ln in sample
        ),
        "stack sample names the spinning frame": any("spin_forever" in ln for ln in sample),
        "stack sample bounded (<=60 lines)": 0 < len(sample) <= STACK_SAMPLE_LIMIT,
        "watchdog fired near deadline and runner recovered (<20s)": 2.9 <= c["wall_s"] < 20,
        "spinning process group reliably dead (pid gone)": group_gone,
        "no new macOS crash report (Python-*.ips) from the watchdog": not new_reports,
    }
    verdict = "PASS" if all(asserts.values()) else "FAIL"
    record(
        "D5",
        "deliberately spinning python child; 3s watchdog must SIGUSR1-sample it "
        "without a crash report",
        verdict,
        time.monotonic() - t0,
        [c],
        asserts,
        [
            f"stack sample ({len(sample)} lines): " + " | ".join(sample[:4]),
            f"crash reports before={len(reports_before)} after={len(reports_after)} "
            f"new={new_reports or 'none'}",
        ],
    )


DRILLS = {"D1": d1, "D2": d2, "D3": d3, "D4": d4, "D5": d5}


def git_status() -> str:
    r = subprocess.run(
        ["git", "status", "--porcelain=v1"],  # noqa: S607 - git is on PATH
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return r.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", default="", help="comma list, e.g. D1,D4 (default: all)")
    ap.add_argument("--no-memguard", action="store_true")
    ap.add_argument("--keep", action="store_true", help="keep scratch workdir")
    args = ap.parse_args()
    LOGDIR.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    selected = [s.strip() for s in args.only.split(",") if s.strip()] or list(DRILLS)
    t_all = time.monotonic()
    status_before = git_status()
    try:
        for name in selected:
            DRILLS[name](use_memguard=not args.no_memguard)
    finally:
        status_after = git_status()
        if not args.keep:
            shutil.rmtree(WORK, ignore_errors=True)
    failed = [r["drill"] for r in RESULTS if r["verdict"] == "FAIL"]
    summary = {
        "repo": str(REPO),
        "head": subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607 - git is on PATH
            cwd=REPO,
            capture_output=True,
            text=True,
        ).stdout.strip(),
        "wall_s": round(time.monotonic() - t_all, 2),
        "git_status_before": status_before,
        "git_status_after": status_after,
        "git_unchanged_by_drills": status_before == status_after,
        "results": RESULTS,
    }
    (LOGDIR / "summary.json").write_text(json.dumps(summary, indent=1))
    print(
        f"\n=== SUMMARY wall={summary['wall_s']}s failed={failed or 'none'} "
        f"git_unchanged={summary['git_unchanged_by_drills']} "
        f"summary={LOGDIR}/summary.json workdir={'kept ' + str(WORK) if args.keep else 'removed'}"
    )
    for r in RESULTS:
        print(f"  {r['drill']}: {r['verdict']} ({r['wall_s']}s)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
