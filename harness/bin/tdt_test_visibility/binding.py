"""Command shape checks and the immutable binding of one observed run."""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from .common import canonical, digest_bytes, digest_file, run_root

VALUE_OPTIONS = {
    "-n",
    "--numprocesses",
    "--dist",
    "-p",
    "--plugin",
    "--junitxml",
    "--durations",
    "--durations-min",
    "-m",
    "-k",
    "-o",
    "--override-ini",
}
DB_NAMES = ("TEST_DATABASE_URL", "DATABASE_URL", "PG_DSN")


class CommandShapeError(ValueError):
    """The caller's command has an ambiguous or conflicting reporter shape."""

    def __init__(self, message: str, reason: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass
class CommandInfo:
    is_pytest: bool
    injected_command: list[str]
    runner: str = "pytest"
    reporter_options: dict[str, Any] = field(default_factory=dict)
    worker_class: str = "unset"
    retry_class: str = "unset"
    db_class: str = "absent"
    cache_class: str = "default"
    selection_inputs: list[str] = field(default_factory=list)


def git_bytes(cwd: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, check=False, timeout=20
        )
    except (OSError, subprocess.TimeoutExpired):
        return b""
    return result.stdout if result.returncode == 0 else b""


def git_sha(cwd: Path) -> str:
    return git_bytes(cwd, "rev-parse", "HEAD").decode("utf-8", "replace").strip()


def hash_git_stream(cwd: Path, hasher: Any, *args: str) -> None:
    """Fold a git command's stdout into a hash without buffering it all."""
    try:
        process = subprocess.Popen(
            ["git", *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
    except OSError:
        return
    assert process.stdout is not None
    for chunk in iter(lambda: process.stdout.read(1024 * 1024), b""):
        hasher.update(chunk)
    process.stdout.close()
    process.wait()


def candidate_hash(cwd: Path) -> str:
    """Hash the complete tracked diff and every untracked candidate file."""
    hasher = hashlib.sha256()
    hash_git_stream(cwd, hasher, "diff", "--no-ext-diff", "--binary", "HEAD")
    names = git_bytes(cwd, "ls-files", "--others", "--exclude-standard").splitlines()
    root = run_root()
    for raw_name in sorted(names):
        name = raw_name.decode("utf-8", "replace")
        path = cwd / name
        try:
            path.resolve().relative_to(root)
        except ValueError:
            pass
        else:
            continue
        normalized = name.replace("\\", "/")
        if "/__pycache__/" in f"/{normalized}" or "/.pytest_cache/" in f"/{normalized}":
            continue
        if normalized.endswith((".pyc", ".pyo")):
            continue
        hasher.update(name.encode("utf-8"))
        if not path.is_file():
            hasher.update(b"missing")
            continue
        hasher.update(str(path.stat().st_size).encode("ascii"))
        hasher.update(digest_file(path).encode("ascii"))
    return hasher.hexdigest()


def parse_inputs(pairs: list[str], cwd: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for pair in pairs:
        name, separator, raw_path = pair.partition("=")
        if not separator or not name or not raw_path:
            raise ValueError(f"input must be NAME=PATH, got {pair!r}")
        path = Path(raw_path)
        if not path.is_absolute():
            path = cwd / path
        if not path.is_file():
            raise ValueError(f"input {name!r} is not a file: {path}")
        hashes[name] = digest_file(path)
    return hashes


def _option_values(tokens: list[str], names: set[str]) -> list[str]:
    values: list[str] = []
    for index, token in enumerate(tokens):
        if token in names and index + 1 < len(tokens):
            values.append(tokens[index + 1])
        for name in names:
            if token.startswith(f"{name}="):
                values.append(token.split("=", 1)[1])
    return values


def _classify_workers(tokens: list[str]) -> str:
    """Bind the exact worker value so -n 2 and -n 3 are different runs."""
    values = _option_values(tokens, {"-n", "--numprocesses"})
    return values[-1] if values else "unset"


def _classify_retries(tokens: list[str]) -> str:
    values = _option_values(tokens, {"--reruns"})
    if not values:
        return "unset"
    return "0" if values[-1] == "0" else "enabled"


def _selection_inputs(tokens: list[str], pytest_index: int) -> list[str]:
    result: list[str] = []
    index = pytest_index + 1
    while index < len(tokens):
        token = tokens[index]
        if token in VALUE_OPTIONS:
            index += 2
            continue
        if token.startswith("-"):
            index += 1
            continue
        result.append(token)
        index += 1
    return result


def inspect_command(
    command: list[str], native_path: Path, *, runner: str = "auto"
) -> CommandInfo:
    """Detect a pytest token; never rewrite the caller's selection or flags."""
    tokens = [str(token) for token in command]
    if not tokens:
        raise CommandShapeError("empty command")

    pytest_positions = [
        index
        for index, token in enumerate(tokens)
        if os.path.basename(token) in {"pytest", "py.test"}
        and not (index > 0 and tokens[index - 1] == "--junitxml")
    ]
    if len(pytest_positions) > 1:
        raise CommandShapeError("more than one pytest token is ambiguous")

    if runner == "pytest":
        if not pytest_positions:
            raise CommandShapeError(
                "pytest_token_missing",
                reason={
                    "kind": "command_shape",
                    "code": "pytest_token_missing",
                    "params": {"runner": runner},
                },
            )
        is_pytest = True
    elif runner in {"generic", "playwright"}:
        is_pytest = False
    else:
        is_pytest = bool(pytest_positions)
    resolved = (
        "pytest"
        if is_pytest
        else ("playwright" if runner == "playwright" else "generic")
    )
    junit_values = _option_values(tokens, {"--junitxml"})
    if junit_values and any(
        os.path.abspath(value) != os.path.abspath(native_path) for value in junit_values
    ):
        raise CommandShapeError(
            "caller supplied --junitxml; the pilot allows only the run-native path"
        )
    plugin_flags = _option_values(tokens, {"-p", "--plugin"})
    if any(value.startswith("no:tdt_test_visibility") for value in plugin_flags):
        raise CommandShapeError("caller disables the visibility plugin")

    reporter_options: dict[str, Any] = {
        "existing_junitxml": junit_values,
        "existing_durations": _option_values(
            tokens, {"--durations", "--durations-min"}
        ),
        "existing_plugin": "tdt_test_visibility.pytest_plugin" in plugin_flags,
    }
    injected = list(tokens)
    if is_pytest:
        if not reporter_options["existing_plugin"]:
            injected.extend(["-p", "tdt_test_visibility.pytest_plugin"])
        if not junit_values:
            injected.append(f"--junitxml={native_path}")
        injected.append("--durations=20")

    return CommandInfo(
        is_pytest=is_pytest,
        injected_command=injected,
        runner=resolved,
        reporter_options=reporter_options,
        worker_class=_classify_workers(tokens),
        retry_class=_classify_retries(tokens),
        db_class="present"
        if any(name in os.environ for name in DB_NAMES)
        else "absent",
        cache_class=(
            "off"
            if any("no:cacheprovider" in value for value in plugin_flags)
            else "default"
        ),
        selection_inputs=_selection_inputs(tokens, pytest_positions[0])
        if is_pytest
        else [],
    )


def runner_versions() -> dict[str, str]:
    result = {"python": platform.python_version(), "pytest": "unavailable"}
    for package, key in (("pytest", "pytest"), ("pytest-xdist", "xdist")):
        try:
            result[key] = version(package)
        except PackageNotFoundError:
            continue
    return result


def build_binding(
    cwd: Path,
    command: list[str],
    input_hashes: dict[str, str],
    command_digest: str,
    selection_inputs: list[str],
) -> dict[str, Any]:
    return {
        "git_sha": git_sha(cwd),
        "candidate_hash": candidate_hash(cwd),
        "input_hashes": input_hashes,
        "command_digest": command_digest,
        "selection_inputs": selection_inputs,
        "selection_digest": digest_bytes(canonical(selection_inputs).encode("utf-8")),
    }


def binding_id(binding: dict[str, Any], command_info: CommandInfo) -> str:
    payload = dict(binding)
    payload.update(
        {
            "runner": command_info.runner,
            "workers": command_info.worker_class,
            "retries": command_info.retry_class,
            "db_class": command_info.db_class,
            "cache_class": command_info.cache_class,
            "runner_versions": runner_versions(),
        }
    )
    return digest_bytes(canonical(payload).encode("utf-8"))
