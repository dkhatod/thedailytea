"""The refresh's safety edges: no orphan wall, one refresh at a time, no stamp on a moved tree.

The defect this file guards (SELF-IMPROVE rot #2, worklog eval-loop-followups-2 and
scoped-static-citations-1): a foreground `make walls-refresh` killed at the tool cap left its
`make sabotage` child mutating tracked files, and a concurrent refresh signed a **false 59/60
WRONG REASON** reading. Each test here is a falsifier on one sentence -- *a killed refresh leaves
no wall running, a second refresh refuses, and a stamp is only signed for the tree that was read* --
run on a temporary git repo whose wall command is a script the test owns.

The signal tests spawn a real driver interpreter because a signal handler cannot be reached from
inside the test process; the wall script spawns a real long child so "the group died" is a fact
about the process table, not a mocked call.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import tip_audit  # noqa: E402  # pyrefly: ignore[missing-import]
import tip_stamps  # noqa: E402  # pyrefly: ignore[missing-import]

VERDICT = r"{name}: \d+ verdict"
LOCK = Path(".git") / "walls-refresh.lock"


def _repo(tmp_path: Path, monkeypatch) -> Path:
    """A one-file git repo whose single wall depends on that file, and nothing else."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[tool.tdt.visibility]\npath_roots = ["", "."]\nscan_roots = ["."]\n',
        encoding="utf-8",
    )
    for args in (("init", "-q"), ("config", "user.email", "a@b.c"), ("config", "user.name", "t")):
        tip_audit.git(*args, root=root)
    (root / "wall_dep.py").write_text("X = 1\n", encoding="utf-8")
    _commit(root, "the wall's subject")
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), ""))
    monkeypatch.setattr(tip_stamps, "STAMPS", root / "tip_stamps.json")
    monkeypatch.setattr(tip_stamps, "TERM_GRACE", 0.4, raising=False)
    return root


def _table(monkeypatch, *rows: tuple[str, tuple[str, ...], str]) -> None:
    """Install the wall table the test argues with: `(name, declared inputs, command)` per row."""
    monkeypatch.setattr(
        tip_audit,
        "WALLS",
        tuple(
            tip_audit.Wall(
                name, f"{name}'s number", declared, command, command, VERDICT.format(name=name)
            )
            for name, declared, command in rows
        ),
    )


def _commit(root: Path, message: str) -> None:
    """Stage everything and commit: the temp tree's whole history is these calls."""
    for args in (("add", "-A"), ("commit", "-qm", message)):
        assert tip_audit.git(*args, root=root) is not None


def _sign(root: Path) -> int:
    """Record this tree as read *with a verdict*, the baseline a stale wall moves away from."""
    return tip_stamps.record(root, states={wall.name: "green" for wall in tip_audit.WALLS})


def _stamps(root: Path) -> dict[str, dict[str, str]]:
    """The certificate file as a reader sees it."""
    return json.loads((root / "tip_stamps.json").read_text(encoding="utf-8"))["wall"]


def _stale(root: Path) -> Path:
    """Sign the tree, move its only input, and commit: the refresh now has a wall to read."""
    assert _sign(root) == 0
    (root / "wall_dep.py").write_text("X = 2\n", encoding="utf-8")
    _commit(root, "a refactor, and no re-read of the wall")
    return root


def _reader(root: Path, name: str = "sabotage") -> str:
    """A wall command the test owns: write `ran.log`, print a verdict, exit 0."""
    script = root.parent / f"{name}.py"
    script.write_text(
        "import time\n"
        f"open({str(root.parent / 'ran.log')!r}, 'a', encoding='utf-8').write({name!r} + '\\n')\n"
        f"print({name!r} + ': 3 verdict', flush=True)\n"
        "time.sleep(0.05)\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {script}"


def _driver(tmp_path: Path, root: Path, command: str, name: str = "driver.py") -> Path:
    """A child interpreter whose whole job is one `tip_stamps.refresh(root)` with this wall."""
    driver = tmp_path / name
    driver.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
        "import tip_audit\n"
        "import tip_stamps\n"
        f"root = Path({str(root)!r})\n"
        f"command = {command!r}\n"
        "tip_audit.WALLS = (\n"
        "    tip_audit.Wall(\n"
        "        'sabotage', 'guards that bit', ('wall_dep.py',), command, command,\n"
        f"        r'{VERDICT.format(name='sabotage')}',\n"
        "    ),\n"
        ")\n"
        "tip_stamps.STAMPS = root / 'tip_stamps.json'\n"
        "raise SystemExit(tip_stamps.refresh(root))\n",
        encoding="utf-8",
    )
    return driver


def _alive(pid: int) -> bool:
    """Whether a pid is still in the process table (a zombie counts until it is reaped)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _wait_for(path: Path, timeout: float = 10.0) -> bool:
    """Wait for a child to drop a marker file, polling at a humanly short interval."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.05)
    return path.exists()


def _wait_dead(pids: list[int], timeout: float = 10.0) -> bool:
    """Wait until every pid is gone; the caller asserts, so a leaked child fails loudly."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not any(_alive(pid) for pid in pids):
            return True
        time.sleep(0.05)
    return not any(_alive(pid) for pid in pids)


def _kill(pids: list[int]) -> None:
    """Best-effort cleanup so a failed red test never leaves a sleeper behind."""
    for pid in pids:
        with suppress(ProcessLookupError, PermissionError):
            os.kill(pid, signal.SIGKILL)


def _long_wall(tmp_path: Path, *, ignore_term: bool = False) -> tuple[str, Path, Path]:
    """A wall that spawns a real long child and writes both pids before sleeping."""
    wall = tmp_path / "long_wall.py"
    pids = tmp_path / "pids.json"
    ignore = "import signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n" if ignore_term else ""
    wall.write_text(
        "import json, os, subprocess, sys, time\n"
        f"{ignore}"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"open({str(pids)!r}, 'w', encoding='utf-8').write(json.dumps([os.getpid(), child.pid]))\n"
        "print('sabotage: 1 verdict', flush=True)\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    return f"{sys.executable} {wall}", wall, pids


# --- 1. no orphan: a signalled or timed-out refresh kills the wall's process group ------------
def test_sigterm_to_the_refresh_kills_the_wall_process_group(tmp_path, monkeypatch) -> None:
    """The incident shape: parent receives SIGTERM and must take the wall child with it."""
    root = _stale(_repo(tmp_path, monkeypatch))
    command, _wall, pids = _long_wall(tmp_path)
    driver = _driver(tmp_path, root, command)
    first = subprocess.Popen(  # noqa: S603 - a test driver this file wrote
        [sys.executable, str(driver)], start_new_session=True
    )
    seen: list[int] = []
    try:
        assert _wait_for(pids), "the fake wall never started"
        seen = json.loads(pids.read_text(encoding="utf-8"))
        assert all(_alive(pid) for pid in seen), "precondition: the wall and its child are alive"
        first.send_signal(signal.SIGTERM)
        assert first.wait(timeout=10) != 0, "a signalled refresh must not exit 0"
        assert _wait_dead(seen), f"orphan wall processes survived SIGTERM: {seen}"
        assert not (root / LOCK).exists(), "the signalled parent must release its lock"
    finally:
        if first.poll() is None:
            first.kill()
            first.wait(timeout=5)
        _kill(seen)


def test_a_timeout_sends_sigterm_grace_then_sigkills_a_child_that_ignores_it(
    tmp_path, monkeypatch
) -> None:
    """SIGTERM first gives a mutating wall its chance to restore; SIGKILL ends a stubborn one."""
    root = _stale(_repo(tmp_path, monkeypatch))
    command, _wall, pids = _long_wall(tmp_path, ignore_term=True)
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), command))
    monkeypatch.setattr(tip_stamps, "RUN_CAP", 0.3)
    monkeypatch.setattr(tip_stamps, "TERM_GRACE", 0.3, raising=False)
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")
    started = time.monotonic()
    try:
        assert tip_stamps.refresh(root) == 2, "a timed-out wall is not a reading"
        assert time.monotonic() - started < 8, "the grace must be short, not the whole cap"
        assert _wait_for(pids), "the fake wall never started"
        seen = json.loads(pids.read_text(encoding="utf-8"))
        assert _wait_dead(seen), f"a SIGTERM-ignoring child survived the timeout: {seen}"
        assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before
    finally:
        if pids.exists():
            _kill(json.loads(pids.read_text(encoding="utf-8")))


def test_sabotage_sigterm_restores_the_mutated_tree_and_kills_its_gate(tmp_path) -> None:
    """SIGTERM from a cancelled refresh lets sabotage restore its mutant; the gate goes too."""
    root = tmp_path / "sandbox"
    root.mkdir()
    (root / "guarded.py").write_text("VALUE = 1\n", encoding="utf-8")
    gate_pid = tmp_path / "gate.pid"
    marker = tmp_path / "mutated"
    gate = tmp_path / "gate.sh"
    gate.write_text(
        "#!/bin/sh\n"
        "if grep -q 'VALUE = 2' guarded.py; then\n"
        f"  echo $$ > {gate_pid}\n"
        f"  touch {marker}\n"
        "  sleep 30\n"
        "fi\n"
        "echo 'VALUE grew past its budget'\n",
        encoding="utf-8",
    )
    driver = tmp_path / "sabotage_driver.py"
    driver.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
        "import sabotage\n"
        f"root = Path({str(root)!r})\n"
        f"gate = {str(gate)!r}\n"
        "entry = sabotage.Entry(\n"
        "    name='probe', guard='guards/test_guard.py::test_probe', target='guarded.py',\n"
        "    find='VALUE = 1', replace='VALUE = 2', gate=f'sh {gate}',\n"
        "    expect='VALUE grew past its budget', note='signal proof',\n"
        ")\n"
        "sabotage.run_catalogue([entry], root, echo=lambda line: None)\n",
        encoding="utf-8",
    )
    process = subprocess.Popen(  # noqa: S603 - a test driver this file wrote
        [sys.executable, str(driver)], start_new_session=True
    )
    seen: list[int] = []
    try:
        assert _wait_for(marker, timeout=15), "the mutation never landed"
        seen = [int(gate_pid.read_text(encoding="utf-8").strip())]
        assert _alive(seen[0]), "precondition: the gate is running under the mutation"
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=15) != 0, "a signalled sabotage run must not exit 0"
        assert (root / "guarded.py").read_text(encoding="utf-8") == "VALUE = 1\n", (
            "SIGTERM mid-mutation must restore the cached original"
        )
        assert _wait_dead(seen), f"the gate child survived the interruption: {seen}"
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        _kill(seen)


# --- 2. one refresh at a time: a live owner refuses clearly; a dead one is stale ------------
def test_a_live_owner_lock_refuses_a_second_refresh_clearly(tmp_path, monkeypatch, capsys) -> None:
    """The owner file names pid, start and lane; a second refresh refuses and runs nothing."""
    root = _stale(_repo(tmp_path, monkeypatch))
    lock = root / LOCK
    lock.write_text(
        json.dumps({"pid": os.getpid(), "start": "2026-12-18T00:00:00-05:00", "lane": "other"}),
        encoding="utf-8",
    )
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root)))
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")
    assert tip_stamps.refresh(root) == 2
    err = capsys.readouterr().err
    assert "already running" in err and str(os.getpid()) in err and "other" in err, err
    assert "wait for it or kill it first" in err, err
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before
    assert lock.exists(), "a refused refresh may not release somebody else's lock"
    assert not (root.parent / "ran.log").exists(), "a refused refresh must not run the wall"


def test_a_second_live_refresh_process_refuses_while_the_first_runs(tmp_path, monkeypatch, capsys):
    """The real race: a second process reads the first's lock and refuses without running."""
    root = _stale(_repo(tmp_path, monkeypatch))
    marker = tmp_path / "started"
    wall = tmp_path / "slow_wall.py"
    wall.write_text(
        "import pathlib, time\n"
        f"pathlib.Path({str(marker)!r}).touch()\n"
        "print('sabotage: 1 verdict', flush=True)\n"
        "time.sleep(2.5)\n",
        encoding="utf-8",
    )
    command = f"{sys.executable} {wall}"
    driver = _driver(tmp_path, root, command)
    first = subprocess.Popen(  # noqa: S603 - a test driver this file wrote
        [sys.executable, str(driver)], start_new_session=True
    )
    try:
        assert _wait_for(marker), "the first refresh never started its wall"
        _table(monkeypatch, ("sabotage", ("wall_dep.py",), command))
        before = (root / "tip_stamps.json").read_text(encoding="utf-8")
        assert tip_stamps.refresh(root) == 2
        err = capsys.readouterr().err
        assert "already running" in err and str(first.pid) in err, err
        assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before
        assert first.wait(timeout=15) == 0, "the first refresh should finish and sign"
        assert not (root / LOCK).exists(), "the lock must be released on exit"
    finally:
        if first.poll() is None:
            first.terminate()
            first.wait(timeout=5)


def test_a_lock_from_a_dead_pid_is_cleared_and_the_refresh_runs(tmp_path, monkeypatch, capsys):
    """A crash leaves the owner file; a dead pid is stale, not a permanent refusal."""
    root = _stale(_repo(tmp_path, monkeypatch))
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait(timeout=5)
    lock = root / LOCK
    lock.write_text(
        json.dumps({"pid": dead.pid, "start": "then", "lane": "gone"}), encoding="utf-8"
    )
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), _reader(root)))
    assert tip_stamps.refresh(root) == 0
    assert _stamps(root)["sabotage"]["state"] == "green"
    assert not lock.exists(), "the stale lock must be cleared and the new lock released"
    assert "stale lock" in capsys.readouterr().err


def test_the_lock_names_pid_start_and_lane_and_is_released(tmp_path, monkeypatch) -> None:
    """The owner file is inspectable while the refresh runs: pid, start time and lane."""
    root = _stale(_repo(tmp_path, monkeypatch))
    seen = tmp_path / "lock_seen.json"
    wall = tmp_path / "reads_lock.py"
    wall.write_text(
        "import pathlib, time\n"
        f"lock = pathlib.Path({str(root / LOCK)!r})\n"
        f"pathlib.Path({str(seen)!r}).write_text(\n"
        "    lock.read_text(encoding='utf-8'), encoding='utf-8')\n"
        "print('sabotage: 1 verdict', flush=True)\n"
        "time.sleep(0.05)\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("LANE", "lane/walls-refresh-orphan-safe-1")
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), f"{sys.executable} {wall}"))
    assert tip_stamps.refresh(root) == 0
    owner = json.loads(seen.read_text(encoding="utf-8"))
    assert owner["pid"] == os.getpid()
    assert owner["lane"] == "lane/walls-refresh-orphan-safe-1"
    assert isinstance(owner["start"], str) and owner["start"]
    assert not (root / LOCK).exists(), "the owner file is released when the refresh exits"


# --- 3. never sign a reading from a tree that changed while the walls ran --------------------
def test_a_concurrent_commit_during_the_run_is_refused_not_signed(tmp_path, monkeypatch, capsys):
    """A reading taken at the old tree must not be signed at the new one as a false green."""
    root = _stale(_repo(tmp_path, monkeypatch))
    wall = tmp_path / "commits.py"
    wall.write_text(
        "import pathlib, subprocess, sys\n"
        f"root = pathlib.Path({str(root)!r})\n"
        "(root / 'wall_dep.py').write_text('X = 3\\n', encoding='utf-8')\n"
        "subprocess.run(['git', 'add', 'wall_dep.py'], cwd=root, check=True)\n"
        "subprocess.run(['git', 'commit', '-qm', 'concurrent change'], cwd=root, check=True)\n"
        "print('sabotage: 1 verdict', flush=True)\n",
        encoding="utf-8",
    )
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), f"{sys.executable} {wall}"))
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")
    assert tip_stamps.refresh(root) == 2
    err = capsys.readouterr().err
    assert "tracked files changed while the walls ran" in err, err
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before, (
        "a wall reading from a moved tree must not become a stamp"
    )


def test_a_tracked_file_changed_during_the_run_is_refused_not_signed(tmp_path, monkeypatch, capsys):
    """A concurrent writer leaving a tracked file dirty refuses every signing in one sentence."""
    root = _stale(_repo(tmp_path, monkeypatch))
    wall = tmp_path / "dirties.py"
    wall.write_text(
        f"import pathlib\npathlib.Path({str(root / 'wall_dep.py')!r}).write_text('X = 4\\n')\n"
        "print('sabotage: 1 verdict', flush=True)\n",
        encoding="utf-8",
    )
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), f"{sys.executable} {wall}"))
    before = (root / "tip_stamps.json").read_text(encoding="utf-8")
    assert tip_stamps.refresh(root) == 2
    err = capsys.readouterr().err
    assert "tracked files changed while the walls ran" in err, err
    assert (root / "tip_stamps.json").read_text(encoding="utf-8") == before


def test_a_wall_that_mutates_and_restores_between_readings_is_signed(tmp_path, monkeypatch):
    """The neighbour: a wall's own mutate/restore run ends on the same tree and is a reading."""
    root = _stale(_repo(tmp_path, monkeypatch))
    wall = tmp_path / "mutates_then_restores.py"
    wall.write_text(
        f"import pathlib, time\npath = pathlib.Path({str(root / 'wall_dep.py')!r})\n"
        "original = path.read_text(encoding='utf-8')\n"
        "path.write_text('X = 999\\n', encoding='utf-8')\n"
        "time.sleep(0.05)\n"
        "path.write_text(original, encoding='utf-8')\n"
        "print('sabotage: 1 verdict', flush=True)\n",
        encoding="utf-8",
    )
    _table(monkeypatch, ("sabotage", ("wall_dep.py",), f"{sys.executable} {wall}"))
    assert tip_stamps.refresh(root) == 0
    assert _stamps(root)["sabotage"]["state"] == "green"


# --- 4. ergonomics: --detach starts a new session, prints the log, and is refresh-only --------
def test_detach_is_refresh_only_and_prints_where_the_log_went(tmp_path, monkeypatch, capsys):
    """`--refresh --detach` returns at once with a log path; alone or with --record it refuses."""
    root = _repo(tmp_path, monkeypatch)
    monkeypatch.setattr(tip_stamps, "ROOT", root)
    assert tip_stamps.main(["--detach"], root=root) == 2
    assert tip_stamps.main(["--record", "--detach"], root=root) == 2
    capsys.readouterr()
    launched: dict[str, object] = {}

    def _fake_popen(argv: list[str], **kw: object) -> object:
        launched["argv"] = argv
        launched["kw"] = kw
        handle = kw.get("stdout")
        launched["log"] = Path(getattr(handle, "name", ""))
        return type("_Child", (), {"pid": 4242})()

    monkeypatch.setattr(tip_stamps, "_popen", _fake_popen)
    monkeypatch.setenv("ARGS", "--detach")
    monkeypatch.setenv("MAKEFLAGS", "ARGS=--detach")
    assert tip_stamps.main(["--refresh", "--detach"], root=root) == 0
    out = capsys.readouterr().out
    kw = launched["kw"]
    assert isinstance(kw, dict)
    assert kw["start_new_session"] is True, "the detached child must outlive the shell's session"
    env = kw["env"]
    assert isinstance(env, dict) and "ARGS" not in env and "MAKEFLAGS" not in env, env
    argv = launched["argv"]
    assert isinstance(argv, list) and "--refresh" in argv, argv
    log = launched["log"]
    assert isinstance(log, Path) and log.parent == root / ".git" and log.suffix == ".log"
    assert str(log) in out and "detached refresh pid 4242" in out, out
