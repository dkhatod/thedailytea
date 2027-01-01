"""Observed pytest children get a narrow plugin shim, never the repo root on PYTHONPATH."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.test_visibility.proc import run  # noqa: E402

OBSERVE = Path(os.environ.get("TDT_OBSERVER", str(ROOT / "tools" / "observe")))
PROBE = """
import importlib.util
import json
import os
from pathlib import Path

def test_probe():
    Path(os.environ["PP_PROBE_PATH"]).write_text(json.dumps({
        "entries": [part for part in os.environ.get("PYTHONPATH", "").split(os.pathsep) if part],
        "harness": importlib.util.find_spec("harness") is not None,
    }))
"""


def test_pytest_child_pythonpath_is_a_narrow_shim_not_the_repo_root(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "test_path_probe.py").write_text(PROBE, encoding="utf-8")
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.pop("TDT_RUN_DIR", None)
    env["VISIBILITY_HOME"] = str(tmp_path / "runs")
    env["PP_PROBE_PATH"] = str(tmp_path / "pythonpath.json")
    done = run(
        [str(OBSERVE), "run", "path", "--", sys.executable, "-m", "pytest", "-q"],
        cwd=repo,
        env=env,
        timeout=60,
    )
    assert done.code == 0, done.output
    probe = json.loads((tmp_path / "pythonpath.json").read_text(encoding="utf-8"))
    assert str(ROOT) not in probe["entries"]
    assert len(probe["entries"]) == 1 and Path(probe["entries"][0]).is_dir()
    assert probe["harness"] is False
