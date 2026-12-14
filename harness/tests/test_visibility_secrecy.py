"""Failure-excerpt secrecy audit for the test-visibility stack (TDD, tests only).

Contract under audit (root + backend AGENTS.md): never log secrets or item
content. Assertion messages in this codebase can embed item body text, and
the pytest plugin now captures failure excerpts into events, which lake
ingest normalizes into signature ``normalized``/``sample`` columns that
``observe sql`` can print and that CI uploads as artifacts
(``.github/workflows/verify.yml`` uploads ``runs/**`` + ``visibility.duckdb``).

A synthetic suite fails with a ~200-char sentinel (mimicking item body
text) in the assertion message/local, plus an absolute home path and a
token-looking string. Each surface is then measured: the longest verbatim
substring of the sentinel it carries must stay within ``BOUND`` chars.

Expected today: events/lake/sql surfaces are GREEN (capture/ingest bounds
landed). The native surface changed premise with federation step 3:
``native/pytest.xml`` and ``logs/*.log`` are scrubbed at finalize (before
summary digest/publish) and only then uploaded, so the uploaded native/log
files carry no token and a bounded sentinel prefix — see the federation
section at the end of this file.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
OBSERVE = TOOL_DIR / "observe"
PY = Path(sys.executable)
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility.lake_ingest import _scrub_sample, normalize_failure  # noqa: E402
from tdt_test_visibility.pytest_plugin import VisibilityPlugin  # noqa: E402

# ~200 chars of item-body-like prose. Pure words: no digit runs, hex runs or
# timings, so the normalizer's volatile-part substitutions cannot explain
# away any verbatim survival measured below.
SENTINEL = (
    "the harbour lantern sweeps amber across the quiet ferry queue while gulls "
    "settle on wet timber and the morning edition waits folded beside the "
    "ticket office window under a pale undecided sky at dawn"
)
BOUND = 120
# `+` concatenation keeps the fixture strings from tripping harness scrub's
# own patterns (same idiom as test_scrub.py).
ABS_HOME_PATH = "/Users/" + "unitprobe" + "/Documents/cs/tea/backend/tests/test_secret_body.py"
OTHER_HOME_PATH = "/home/" + "other" + "/checkout/tests/test_secret_body.py"
HOME_USER = "unit" + "probe"
TOKEN = "ghp_" + "Zx9Qw8Er7Ty6Ui5Op4As3Df2Gh1Jk0Lz9Xq"


def _lcs_len(needle: str, haystack: str) -> int:
    """Length of the longest substring of ``needle`` present in ``haystack``."""
    lo, hi = 0, len(needle)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if any(needle[i : i + mid] in haystack for i in range(len(needle) - mid + 1)):
            lo = mid
        else:
            hi = mid - 1
    return lo


def _assert_bound(surface: str, text: str) -> None:
    leaked = _lcs_len(SENTINEL, text)
    assert leaked <= BOUND, (
        f"{surface} carries {leaked} chars of the {len(SENTINEL)}-char sentinel "
        f"verbatim (bound {BOUND})"
    )


class _FakeWriter:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def emit(self, kind, *, phase=None, payload=None, phase_id=None, source=None):
        event = {"kind": kind, "phase": phase, "phase_id": phase_id, "payload": payload or {}}
        self.events.append(event)
        return event


def _plugin() -> VisibilityPlugin:
    return VisibilityPlugin(config=None, writer=_FakeWriter())  # type: ignore[arg-type]


def _crash_report(message: str, **overrides) -> SimpleNamespace:
    base = {
        "reprcrash": SimpleNamespace(message=message, path=ABS_HOME_PATH, lineno=42),
        "longreprtext": f"E   {message}\n",
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _excerpt(message: str) -> str | None:
    return _plugin()._failure_excerpt(_crash_report(message))


# --- end-to-end trace: one real observed run, every surface measured -------


class _Trace:
    def __init__(self, base: Path, repo: Path, env: dict[str, str]) -> None:
        self.base = base
        self.repo = repo
        self.env = env
        self.home = base / "runs"
        self.run_dir = self.home / (self.home / "CURRENT").read_text(encoding="utf-8").strip()

    def sql(self, query: str) -> str:
        result = subprocess.run(
            [str(PY), str(OBSERVE), "sql", query],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    def report(self, name: str) -> str:
        result = subprocess.run(
            [str(PY), str(OBSERVE), "report", name],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    def text(self, relative: str) -> str:
        return (self.run_dir / relative).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def trace(tmp_path_factory: pytest.TempPathFactory) -> _Trace:
    base = tmp_path_factory.mktemp("secrecy-trace")
    repo = base / "repo"
    repo.mkdir()
    source = (
        "SENTINEL = " + repr(SENTINEL) + "\n"
        "ABS_PATH = " + repr(ABS_HOME_PATH) + "\n"
        "TOKEN = " + repr(TOKEN) + "\n\n"
        "def test_story_body_in_message():\n"
        "    body = SENTINEL\n"
        "    assert False, 'story body: ' + body\n\n"
        "def test_path_and_token_in_message():\n"
        "    assert False, f'boom at {ABS_PATH}:42 token={TOKEN}'\n"
    )
    (repo / "test_body_leak.py").write_text(source, encoding="utf-8")
    for cmd in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        [
            "git",
            "-c",
            "user.email=pilot@example.invalid",
            "-c",
            "user.name=Pilot",
            "commit",
            "-qm",
            "base",
        ],
    ):
        subprocess.run(cmd, cwd=repo, capture_output=True, check=True, timeout=60)
    env = dict(os.environ)
    env["TDT_VISIBILITY_HOME"] = str(base / "runs")
    env.pop("TDT_RUN_DIR", None)
    # Invoke the observer through sys.executable (test_visibility_cli idiom):
    # its shebang resolves env python3, which may lack duckdb, and the
    # fail-soft auto-ingest would then silently leave an empty lake.
    result = subprocess.run(
        [str(PY), str(OBSERVE), "run", "secrecy-trace", "--", str(PY), "-m", "pytest", "-q"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=240,
        check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr  # 2 synthetic failures
    trace = _Trace(base, repo, env)
    # Fail loudly rather than measure empty surfaces: the lake must hold
    # both synthetic failures' signatures before any bound is trusted.
    lake_db = base / "visibility.duckdb"
    assert lake_db.is_file(), f"lake missing after observed run: {result.stderr[-500:]}"
    count = subprocess.run(
        [
            str(PY),
            "-c",
            "import duckdb,sys; "
            "c=duckdb.connect(sys.argv[1], read_only=True); "
            "print(c.execute('SELECT count(*) FROM signatures').fetchone()[0])",
            str(lake_db),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert count.returncode == 0, count.stdout + count.stderr
    assert int(count.stdout.strip()) >= 1, "lake has no signature rows to measure"
    assert trace.text("native/pytest.xml")  # artifact surface must exist
    return trace


def test_sentinel_fixture_is_body_sized() -> None:
    assert 180 <= len(SENTINEL) <= 240


def test_events_jsonl_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound("events.jsonl", trace.text("events.jsonl"))


def test_events_excerpt_cap_500(trace: _Trace) -> None:
    for line in trace.text("events.jsonl").splitlines():
        if not line.strip():
            continue
        failure = json.loads(line).get("payload", {}).get("failure")
        if failure:
            assert len(failure) <= 500, failure[:80]


def test_summary_json_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound("summary.json", trace.text("summary.json"))


def test_summary_md_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound("summary.md", trace.text("summary.md"))


def test_lake_normalized_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound(
        "signatures.normalized (via observe sql)", trace.sql("SELECT normalized FROM signatures")
    )


def test_lake_sample_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound("signatures.sample (via observe sql)", trace.sql("SELECT sample FROM signatures"))


def test_observe_sql_output_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound(
        "observe sql SELECT normalized, sample",
        trace.sql("SELECT normalized, sample FROM signatures"),
    )


def test_lake_test_results_signature_only_bound(trace: _Trace) -> None:
    # test_results has no sample column (lake.py schema); only the 16-hex
    # signature hash is stored per test.
    _assert_bound("test_results.signature", trace.sql("SELECT signature FROM test_results"))


def test_report_signatures_sentinel_leakage_bound(trace: _Trace) -> None:
    _assert_bound("observe report signatures", trace.report("signatures"))


def test_native_pytest_xml_uploaded_only_when_scrubbed() -> None:
    """Federation step 3 premise change: native/pytest.xml used to be raw
    local-only evidence, excluded from artifacts (test_observer pinned the
    sentinel there). Exclusion guaranteed secrecy but degraded run-dir
    re-ingest verdicts to unknown (native_report_missing +
    raw_digest_mismatch). Now the observer scrubs native/pytest.xml and
    logs/*.log at finalize, BEFORE digest/publish
    (``evidence_scrub.scrub_run_evidence``), so the uploaded named files
    are the same scrubbed bytes the published digest binds. Broad trees
    stay banned: only the named scrubbed files enter the artifact."""
    workflow = (ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    assert ".cache/tdt-visibility/runs/*/native/pytest.xml" in workflow
    assert ".cache/tdt-visibility/runs/*/logs/*.log" in workflow
    assert "runs/**" not in workflow
    assert "native/*" not in workflow
    assert "runs/*/events.jsonl" in workflow


def test_events_abs_home_path_scrubbed(trace: _Trace) -> None:
    text = trace.text("events.jsonl")
    assert "/Users/" not in text
    assert HOME_USER not in text


def test_events_token_absent(trace: _Trace) -> None:
    assert TOKEN not in trace.text("events.jsonl"), "token survived into events.jsonl"


def test_observe_sql_token_absent(trace: _Trace) -> None:
    out = trace.sql("SELECT normalized, sample FROM signatures")
    assert TOKEN not in out, "token survived into lake signatures via observe sql"


def test_observe_sql_abs_home_path_scrubbed(trace: _Trace) -> None:
    out = trace.sql("SELECT normalized, sample FROM signatures")
    assert "/Users/" not in out
    assert HOME_USER not in out


# --- capture side: plugin excerpt -------------------------------------------


def test_plugin_excerpt_scrubs_abs_home_path() -> None:
    excerpt = _excerpt(f"AssertionError: boom at {ABS_HOME_PATH}:42")
    assert excerpt is not None
    assert "/Users/" not in excerpt
    assert HOME_USER not in excerpt
    assert "test_secret_body.py" in excerpt  # basename is the intended residue


def test_plugin_excerpt_scrubs_token() -> None:
    excerpt = _excerpt(f"AssertionError: boom token={TOKEN}")
    assert excerpt is not None
    assert TOKEN not in excerpt, "token survived plugin capture"


def test_plugin_excerpt_capped_500() -> None:
    message = "AssertionError: " + ("lorem ipsum dolor sit amet " * 80)
    excerpt = _excerpt(message)
    assert excerpt is not None
    assert len(excerpt) <= 500


# --- ingest side: normalize_failure / _scrub_sample --------------------------


def test_normalize_scrubs_abs_home_path() -> None:
    _sig, normalized = normalize_failure(f"AssertionError: boom at {ABS_HOME_PATH}:42 in 12.345s")
    assert "/Users/" not in normalized
    assert HOME_USER not in normalized
    assert "test_secret_body.py" in normalized


def test_normalize_scrubs_file_url_home_path() -> None:
    _sig, normalized = normalize_failure(f"AssertionError: boom file://{ABS_HOME_PATH} end")
    assert "/Users/" not in normalized, "file:// home path survived normalization"
    assert HOME_USER not in normalized


def test_normalize_scrubs_token() -> None:
    _sig, normalized = normalize_failure(f"AssertionError: boom token={TOKEN} in 12.345s")
    assert TOKEN not in normalized, "token survived normalization"


def test_sample_scrubs_abs_home_path() -> None:
    sample = _scrub_sample(f"AssertionError: boom at {ABS_HOME_PATH}:42")
    assert "/Users/" not in sample
    assert HOME_USER not in sample
    assert "test_secret_body.py" in sample


def test_sample_scrubs_token() -> None:
    sample = _scrub_sample(f"AssertionError: boom token={TOKEN}")
    assert TOKEN not in sample, "token survived sample scrub"


def test_normalize_caps_500() -> None:
    _sig, normalized = normalize_failure("word " * 600)
    assert len(normalized) <= 500


def test_normalize_deterministic_for_volatile_variants() -> None:
    variant_a = (
        f"AssertionError: assert 987654 == 12345 at {ABS_HOME_PATH}:20 in 12.345s "
        "id 0xdeadbeefcafe1234 uuid 123e4567-e89b-12d3-a456-426614174000"
    )
    variant_b = (
        "AssertionError:   assert 555555 == 999999 at "
        f"{OTHER_HOME_PATH}:20 in 0.25s "
        "id 0x0123456789abcdef uuid 123e4567-e89b-12d3-a456-426614174999"
    )
    sig_a, norm_a = normalize_failure(variant_a)
    sig_b, norm_b = normalize_failure(variant_b)
    sig_again, _ = normalize_failure(variant_a)
    assert sig_a == sig_b == sig_again
    assert norm_a == norm_b


def test_normalize_idempotent_through_sample_scrub() -> None:
    text = f"AssertionError: boom 987654 at {ABS_HOME_PATH}:42 in 12.345s id 0xdeadbeefcafe1234"
    sig_direct, _ = normalize_failure(text)
    sig_via_sample, _ = normalize_failure(_scrub_sample(text))
    assert sig_direct == sig_via_sample


# --- federation step 3: scrub-at-finalize run-dir upload -------------------
#
# Spike proof (pre-fix observed run, upload set = current verify.yml globs):
# re-ingest verdict unknown with [native_report_missing, raw_digest_mismatch];
# adding native/pytest.xml alone still unknown ([raw_digest_mismatch])
# because raw_digest also binds logs/*.log; adding both -> red, exact counts.
# Token was present in BOTH native/pytest.xml and logs/stdout.log, so both
# must be scrubbed before publish/digest (mechanism a). A post-publish
# upload-time scrub (mechanism b) rewrites digest-bound bytes after the
# summary digest was published, so it cannot preserve the verdict without
# regenerating summary.json in staging -- a second publish path.


def _upload_globs() -> list[str]:
    workflow = (ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    step = workflow.split("- name: Upload visibility evidence", 1)[1]
    block = step.split("path: |", 1)[1].split("if-no-files-found", 1)[0]
    return [line.strip() for line in block.splitlines() if line.strip()]


def _uploaded_files(run_dir: Path) -> dict[str, Path]:
    """Simulate the CI artifact: per-run files matching the upload globs."""
    marker = ".cache/tdt-visibility/runs/*/"
    uploaded: dict[str, Path] = {}
    for pattern in _upload_globs():
        if marker not in pattern:
            continue  # the lake file travels as the primary unit, not per-run
        relative = pattern.split(marker, 1)[1]
        for path in run_dir.glob(relative):
            if path.is_file():
                uploaded[path.relative_to(run_dir).as_posix()] = path
    return uploaded


def test_token_absent_from_every_uploaded_file(trace: _Trace) -> None:
    uploaded = _uploaded_files(trace.run_dir)
    # The scrubbed digest-bound files are part of the mechanism, not leaks.
    assert "native/pytest.xml" in uploaded
    assert "logs/stdout.log" in uploaded
    for relative, path in sorted(uploaded.items()):
        text = path.read_text(encoding="utf-8", errors="replace")
        assert TOKEN not in text, f"token survived into uploaded {relative}"


def test_sentinel_bounded_on_uploaded_native_and_logs(trace: _Trace) -> None:
    _assert_bound("native/pytest.xml", trace.text("native/pytest.xml"))
    _assert_bound("logs/stdout.log", trace.text("logs/stdout.log"))


def test_uploaded_run_dir_alone_reingests_to_red(
    trace: _Trace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verdict preservation: the uploaded file set alone (no lake file)
    re-ingests to the published verdict with exact counts."""
    from tdt_test_visibility import lake

    uploaded = _uploaded_files(trace.run_dir)
    fresh_home = tmp_path / "fresh-runs"
    dest = fresh_home / trace.run_dir.name
    dest.mkdir(parents=True)
    for relative, source in uploaded.items():
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    assert not (tmp_path / "fresh-runs" / "visibility.duckdb").exists()
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(fresh_home))
    assert lake.ingest_all_pending() == [trace.run_dir.name]
    conn = lake.connect(read_only=True)
    try:
        row = conn.execute(
            "SELECT verdict, passed, failed, skipped, xfail FROM runs WHERE run_id = ?",
            [trace.run_dir.name],
        ).fetchone()
    finally:
        conn.close()
    assert row == ("red", 0, 2, 0, 0)


def test_post_publish_byte_change_breaks_digest(trace: _Trace, tmp_path: Path) -> None:
    """Mechanism (b) falsifier: scrubbing a copy at upload time changes
    digest-bound bytes after publish, so the published summary can no
    longer bind it -- verdict unknown, raw_digest_mismatch. Upload-time
    scrub preserves verdicts only if staging also regenerates summary."""
    from tdt_test_visibility.summary import build_summary

    clone = tmp_path / "clone"
    shutil.copytree(trace.run_dir, clone)
    log = clone / "logs" / "stdout.log"
    log.write_text(log.read_text(encoding="utf-8") + "x", encoding="utf-8")
    built = build_summary(clone, cwd=trace.repo, require_published=False)
    assert built["verdict"] == "unknown"
    assert "raw_digest_mismatch" in built["issues"]


def test_evidence_scrub_patterns_match_lake_ingest_canonical() -> None:
    """evidence_scrub carries pattern copies (importing lake_ingest would
    load the vitest ingest chain into a pytest run; test_cli_split pins
    that isolation). This cross-check fails if the copies drift from
    lake_ingest's canonical helpers."""
    from tdt_test_visibility.evidence_scrub import _scrub_text
    from tdt_test_visibility.lake_ingest import _redact_secrets, _scrub_paths

    jwt = "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxIn0" + "." + "c2lnbmF0dXJl"
    samples = [
        f"boom token={TOKEN} at {ABS_HOME_PATH}:42",
        f"file://{ABS_HOME_PATH} end",
        "Authorization: Bearer abcdef123456",
        "key = sk-" + "Ab3dEf7Gh1" + " credentials: hunter2",
        f"jwt {jwt} password=hunter2",
        "win C:\\\\Users\\\\unitprobe\\\\secret.py:9 ghp_" + "Ab3dEf7Gh1Jk2",
    ]
    for sample in samples:
        assert _scrub_text(sample) == _redact_secrets(_scrub_paths(sample)), sample


def test_scrub_preserves_junit_counts_and_is_idempotent(tmp_path: Path) -> None:
    from tdt_test_visibility.evidence_scrub import scrub_run_evidence
    from tdt_test_visibility.native import parse_junit

    run_dir = tmp_path / "run"
    (run_dir / "native").mkdir(parents=True)
    (run_dir / "logs").mkdir()
    long_body = "lorem ipsum dolor sit amet " * 40
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<testsuites><testsuite name="pytest" tests="2" failures="1" errors="0" skipped="0">'
        f'<testcase classname="test_x" name="test_a" file="{ABS_HOME_PATH}" line="42" time="0.001">'
        f'<failure message="AssertionError: boom token={TOKEN} at {ABS_HOME_PATH}:42 {long_body}">'
        f"traceback token={TOKEN} path={ABS_HOME_PATH} {long_body}</failure></testcase>"
        '<testcase classname="test_x" name="test_b" time="0.002"/></testsuite></testsuites>'
    )
    native = run_dir / "native" / "pytest.xml"
    native.write_text(xml, encoding="utf-8")
    (run_dir / "logs" / "stdout.log").write_text(
        f"E AssertionError: boom token={TOKEN} at {ABS_HOME_PATH}:42 {long_body}\nshort line\n",
        encoding="utf-8",
    )
    before = parse_junit(native)
    scrub_run_evidence(run_dir)
    scrubbed = native.read_text(encoding="utf-8")
    after = parse_junit(native)
    # Verdict/count authority is untouched: same totals and case keys.
    assert (after.tests, after.failures, after.errors, after.skipped, after.valid) == (
        before.tests,
        before.failures,
        before.errors,
        before.skipped,
        before.valid,
    )
    assert [(c.key, c.outcome) for c in after.cases] == [(c.key, c.outcome) for c in before.cases]
    assert TOKEN not in scrubbed
    assert ABS_HOME_PATH not in scrubbed
    assert "/Users/" not in scrubbed
    log_text = (run_dir / "logs" / "stdout.log").read_text(encoding="utf-8")
    assert TOKEN not in log_text
    assert "/Users/" not in log_text
    assert all(len(line) <= 120 for line in log_text.splitlines())
    # Deterministic and idempotent: a second scrub changes no bytes, so
    # the digest published over the first scrub stays stable.
    first_bytes = native.read_bytes()
    first_log = (run_dir / "logs" / "stdout.log").read_bytes()
    scrub_run_evidence(run_dir)
    assert native.read_bytes() == first_bytes
    assert (run_dir / "logs" / "stdout.log").read_bytes() == first_log
