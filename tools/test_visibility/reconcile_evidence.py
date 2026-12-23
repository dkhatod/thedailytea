"""Read-only observation loader: lake rows and land receipts bound to a plan."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from . import obligations, proc
from .reconcile import KNOWN_OUTCOMES, Observation, ObservedCase, plan


def _git(root: Path, *args: str) -> proc.Ran:
    return proc.run(("git", *args), cwd=root, timeout=30)


def plan_root(
    root: Path,
    base: str,
    scope: str,
    *,
    changed: tuple[str, ...] | None = None,
    head: str | None = None,
    dirty: bool | None = None,
) -> dict[str, Any]:
    """Build the plan from this checkout without running a child or writing a file."""
    resolved = _git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    base_sha = str(resolved.stdout).strip() if resolved.ok else base
    head_ran = _git(root, "rev-parse", "HEAD")
    head_sha = head or (str(head_ran.stdout).strip() if head_ran.ok else "")
    status = _git(root, "status", "--porcelain")
    is_dirty = dirty if dirty is not None else bool(str(status.stdout).strip())
    paths = tuple(changed) if changed is not None else obligations.changed_paths(root, base_sha)
    manifest = obligations.load(root)
    return plan(
        manifest,
        paths,
        scope,
        base=base_sha,
        head=head_sha,
        tree_sha=head_sha,
        dirty=is_dirty,
    )


def _tree_digest(root: Path) -> str:
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import land_check  # pyrefly: ignore[missing-import]

    return land_check.tree_digest(root)


def _dirty_blob_map(root: Path) -> dict[str, str | None]:
    names = set()
    tracked = _git(root, "diff", "HEAD", "--name-only", "-z")
    if tracked.ok:
        names |= {one for one in str(tracked.stdout).split("\0") if one}
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if untracked.ok:
        names |= {one for one in str(untracked.stdout).split("\0") if one}
    out: dict[str, str | None] = {}
    for rel in sorted(names):
        path = root / rel
        if not path.is_file():
            out[rel] = None
            continue
        data = path.read_bytes()
        header = f"blob {len(data)}\0".encode()
        out[rel] = hashlib.sha1(header + data).hexdigest()  # noqa: S324
    return out


def _lake_problem_observation(plan_data: dict[str, Any], code: str, run_id: str) -> Observation:
    ident = plan_data["identity"]
    return Observation(
        run_id=run_id,
        base=ident["base"],
        head=ident["head"],
        tree_sha=ident["tree_sha"],
        dirty=ident["dirty"],
        problems=(code,),
        trust_source="lake",
        policy_sha256=ident["policy_sha256"],
        selector_revision=ident["selector_revision"],
    )


def _receipt_observations(
    root: Path, plan_data: dict[str, Any], observations: list[Observation]
) -> None:
    path = root / ".cache" / "land" / "suite_green.json"
    if not path.is_file():
        return
    ident = plan_data["identity"]

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate key {key!r}")
            out[key] = value
        return out

    try:
        receipt = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
        if not isinstance(receipt, dict):
            raise ValueError("receipt is not an object")
    except (OSError, ValueError):
        observations.append(
            Observation(
                run_id="receipt:unreadable",
                base=ident["base"],
                head=ident["head"],
                tree_sha=ident["tree_sha"],
                dirty=ident["dirty"],
                problems=("unparseable_row",),
                trust_source="land-receipt",
                policy_sha256=ident["policy_sha256"],
                selector_revision=ident["selector_revision"],
            )
        )
        return
    try:
        digest = _tree_digest(root)
    except Exception:
        digest = ""
    if (
        not digest
        or receipt.get("digest") != digest
        or receipt.get("sha") != ident["head"]
        or receipt.get("failed") not in (0, None)
    ):
        observations.append(
            Observation(
                run_id=f"receipt:{str(receipt.get('sha') or 'unknown')[:12]}",
                base=ident["base"],
                head=ident["head"],
                tree_sha=ident["tree_sha"],
                dirty=ident["dirty"],
                problems=("stale_tree",),
                trust_source="land-receipt",
                policy_sha256=ident["policy_sha256"],
                selector_revision=ident["selector_revision"],
            )
        )


def load_observations(root: Path, plan_data: dict[str, Any]) -> list[Observation]:
    """Read-only lake and receipt observations bound to the plan's base and tree."""
    ident = plan_data["identity"]
    base = ident["base"]
    head = ident["head"]
    scope = plan_data["scope"]
    observations: list[Observation] = []
    _receipt_observations(root, plan_data, observations)
    try:
        from . import lake
    except Exception:
        observations.append(_lake_problem_observation(plan_data, "unparseable_row", "lake:absent"))
        return observations
    try:
        conn = lake.connect(read_only=True)
    except Exception:
        observations.append(
            _lake_problem_observation(plan_data, "unparseable_row", "lake:unreadable")
        )
        return observations
    try:
        try:
            run_rows = conn.execute(
                "SELECT r.run_id, r.stage, r.killer, r.killer_reason, r.passed, r.failed,"
                " g.sha, g.dirty FROM runs r LEFT JOIN git_snapshots g ON g.run_id = r.run_id"
                " WHERE g.sha = ? AND r.stage IN ('verify-changed', 'verify-fast', 'land-suite')"
                " ORDER BY r.run_id",
                [head],
            ).fetchall()
        except Exception:
            observations.append(
                _lake_problem_observation(plan_data, "unparseable_row", "lake:query")
            )
            return observations
        for run_id, stage, killer, killer_reason, passed_n, failed_n, sha, dirty in run_rows:
            try:
                selected_rows = conn.execute(
                    "SELECT base_sha, mode, selected_nodeids FROM selection_runs WHERE run_id = ?",
                    [run_id],
                ).fetchall()
            except Exception:
                observations.append(
                    _lake_problem_observation(plan_data, "unparseable_row", f"lake:{run_id}")
                )
                continue
            if not selected_rows:
                continue
            bases = {str(row[0]) for row in selected_rows if row[0]}
            if bases and base not in bases:
                continue
            if not bases:
                continue
            selected_nodeids: list[str] = []
            fallback = stage in ("verify-fast", "land-suite")
            for _row_base, mode, nodeids in selected_rows:
                if isinstance(mode, str) and mode.endswith(":fallback"):
                    fallback = True
                if isinstance(nodeids, list):
                    selected_nodeids.extend(str(one) for one in nodeids if one)
            selected_files = ("**",) if fallback else tuple(sorted(set(selected_nodeids)))
            try:
                test_rows = conn.execute(
                    "SELECT nodeid, file, outcome, reason_code, skip_reason FROM test_results"
                    " WHERE run_id = ?",
                    [run_id],
                ).fetchall()
            except Exception:
                observations.append(
                    _lake_problem_observation(plan_data, "unparseable_row", f"lake:{run_id}")
                )
                continue
            problems: list[str] = []
            cases: list[ObservedCase] = []
            for nodeid, file_name, outcome, reason_code, skip_reason in test_rows:
                if not isinstance(nodeid, str) or not nodeid or not isinstance(outcome, str):
                    problems.append("unparseable_row")
                    continue
                if outcome not in KNOWN_OUTCOMES:
                    problems.append("unparseable_row")
                    continue
                derived = (
                    file_name
                    if isinstance(file_name, str) and file_name
                    else nodeid.split("::", 1)[0]
                )
                cases.append(
                    ObservedCase(
                        nodeid=nodeid,
                        file=derived,
                        outcome=outcome,
                        reason_code=str(reason_code or ""),
                        skip_reason=str(skip_reason or ""),
                    )
                )
            stage_state = "complete"
            if killer or killer_reason:
                lowered = str(killer_reason or "").lower()
                if "timeout" in lowered or "timed out" in lowered:
                    stage_state = "timeout"
                elif "cancel" in lowered:
                    stage_state = "cancelled"
                else:
                    stage_state = "interrupted"
            if cases:
                failed_rows = sum(1 for row in cases if row.outcome in ("failed", "error"))
                passed_rows = sum(1 for row in cases if row.outcome == "passed")
                if isinstance(failed_n, int) and failed_n > 0 and failed_rows == 0:
                    problems.append("corrupt_row")
                if isinstance(passed_n, int) and passed_n > 0 and passed_rows == 0:
                    problems.append("corrupt_row")
            is_dirty = bool(dirty)
            trust_source = "lake"
            if is_dirty:
                if scope != "edit" or not ident["dirty"]:
                    problems.append("stale_tree")
                else:
                    try:
                        recorded = {
                            str(path): (str(blob) if blob is not None else None)
                            for path, blob in conn.execute(
                                "SELECT path, blob FROM run_blobs WHERE run_id = ?", [run_id]
                            ).fetchall()
                        }
                        current = _dirty_blob_map(root)
                        if recorded != current:
                            problems.append("stale_tree")
                        else:
                            trust_source = "local-dirty"
                    except Exception:
                        problems.append("stale_tree")
            if ident["dirty"] and not is_dirty:
                problems.append("stale_tree")
            attempt = 1
            manifest_path = lake.lake_path().parent / "runs" / str(run_id) / "manifest.json"
            if manifest_path.is_file():
                try:
                    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
                    if isinstance(manifest_data, dict) and isinstance(
                        manifest_data.get("attempt"), (int, str)
                    ):
                        attempt = int(manifest_data["attempt"])
                    if isinstance(manifest_data, dict) and manifest_data.get("git_sha") not in (
                        None,
                        sha,
                    ):
                        problems.append("stale_tree")
                except (OSError, ValueError):
                    problems.append("unparseable_row")
            observations.append(
                Observation(
                    run_id=str(run_id),
                    base=base,
                    head=head,
                    tree_sha=head,
                    dirty=is_dirty,
                    state=stage_state,
                    selected_files=selected_files,
                    rows=tuple(cases),
                    checks=(),
                    problems=tuple(dict.fromkeys(problems)),
                    trust_source=trust_source,
                    policy_sha256=ident["policy_sha256"],
                    selector_revision=ident["selector_revision"],
                    attempt=attempt,
                )
            )
    finally:
        conn.close()
    return observations
