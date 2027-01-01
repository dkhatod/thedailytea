"""Two refusals the feed performed silently on 15 Dec: a missing tool, and an unimportable file.

Both are the same rule in two readers: **an instrument whose dependency is absent or refused
says so**, with a row or a sentence and never a traceback and never a zero that reads like a
measurement. `make selftest` (its own absent search tool) is covered in `test_selftest.py`;
this file covers the observer's two boundaries:

| defect | the line before | now |
| ------ | --------------- | --- |
| the child inherits `TDT_COVERAGE_NIGHTLY`, which `Settings` refuses |
  18 collection errors, 0 tests, `not_run: 6569` | the parameter crosses as
  `TDTOBS_COVERAGE_NIGHTLY` |
| a collection error counted as a test result | `failed: 18`, `passed: 0`, no sentence |
  `NOT MEASURED: k collection error(s), first: <file>: <reason>`, exit 2 |

The helpers are the observer's own (`harness.tests.test_observer`), imported rather than
copied: a second `make_repo` would be a second contract with the observer.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.test_visibility.tests.test_observer import (  # pyrefly: ignore[missing-import]
    ENV_PROBE_SUITE,
    OBSERVE,
    do_run,
    make_repo,
    observer_env,
    pytest_cmd,
    run,
    show,
)

COLLECTION_FAILURE_SUITE = {
    "test_broken.py": "import no_such_module_at_all\n\n\ndef test_never_imported():\n    pass\n",
}


def test_coverage_parameter_crosses_to_the_child_under_a_name_the_app_accepts(
    tmp_path: Path,
) -> None:
    """The visibility var is the harness's; `Settings` is the app's, and it refuses strangers.

    `TDT_COVERAGE_NIGHTLY=1 make test-visible` → 18 collection errors in 233 s, **0 tests
    executed**, `not_run: 6569`: every module that builds `Settings` at import died on
    `unknown environment variable(s): TDT_COVERAGE_NIGHTLY`. The child reads
    `TDTOBS_COVERAGE_NIGHTLY` instead, which the app does not police, so the feed can
    collect without editing the backend contract.
    """
    repo = make_repo(tmp_path, ENV_PROBE_SUITE)
    env = {
        key: value
        for key, value in observer_env(tmp_path).items()
        if not key.startswith(("TDT", "TDTOBS"))
    }
    env["ENV_PROBE_PATH"] = str(tmp_path / "child-env.json")
    env["TDT_COVERAGE_NIGHTLY"] = "1"

    result = run(
        [OBSERVE, "run", "coverage-handshake", "--", *pytest_cmd()],
        cwd=repo,
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    child_env = json.loads((tmp_path / "child-env.json").read_text(encoding="utf-8"))
    assert "TDT_COVERAGE_NIGHTLY" not in child_env, child_env
    assert child_env["TDTOBS_COVERAGE_NIGHTLY"] == "1", child_env


def test_a_collection_error_is_not_measured_and_names_the_first_error(tmp_path: Path) -> None:
    """`not_run: N` beside `passed: 0` is not a measurement: nothing could be imported.

    The 15 Dec feed printed exactly that and looked like an empty selection, so the loop that
    fills the lake could not tell "nobody needs the lake" from "the feed never collected". A
    collection error is now an event, a `NOT MEASURED` sentence on stderr, and exit 2.
    """
    repo = make_repo(tmp_path, COLLECTION_FAILURE_SUITE)
    result = do_run(repo, tmp_path, "collect", pytest_cmd())

    assert result.returncode == 2, result.stdout + result.stderr
    assert "NOT MEASURED: 1 collection error(s), first:" in result.stderr, result.stderr
    assert "no_such_module_at_all" in result.stderr, result.stderr
    summary = show(tmp_path, "current")
    assert summary["verdict"] == "unknown", summary
    assert summary["collection_errors"]["count"] == 1, summary
    assert "collection_error" in summary["issues"], summary
