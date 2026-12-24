"""Materialize one source-only wave view: codegen + canonical rederive, receipt, no push or merge.

Reads the one ownership manifest (`scripts/derive_manifest.py`) and a preflight JSON from
`tools/merge_train.py queue`. Refuses before changing refs when any per-PR gate is missing:
exact-SHA review JSON, review_currency exit 0, required PR CI success, wave-owned mergeability,
owner hold absence and revamp criteria disposition PASS. Builds source-only wave commits from the
frozen base and PR heads, materializes codegen (`make docs-openapi`) and one canonical
`rederive.py --commit` in a temporary worktree, then writes a source-equivalence receipt mapping
each reviewed head source blob to the wave-tip blob. Never pushes, merges or edits PR branches.

Exit: 0 green + receipt · 1 refused · 2 NOT MEASURED (offline codegen/live base/preflight)."""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

REFUSED, NOT_MEASURED = 1, 2
CRITERIA_ALLOWED = frozenset({"PASS", "FIX-IN-PR", "SPLIT", "PARK-REBUILD"})
DELTA_EXPLICIT_KINDS = frozenset({"declared-sync", "explicit"})
BLOB_RE = re.compile(r"^[0-9a-f]{7,40}$")
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
PIN_KEY_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


class Refusal(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclasses.dataclass(frozen=True)
class Commands:
    codegen: Callable[[Path], tuple[int, str]]
    rederive_commit: Callable[[Path], tuple[int, str]]
    rederive_check: Callable[[Path], tuple[int, str]]
    docs_drift: Callable[[Path], tuple[int, str]]


def _run_argv(argv: list[str], cwd: Path, timeout: float) -> tuple[int, str]:
    done = proc.run(tuple(argv), cwd=cwd, timeout=timeout)
    text = (str(done.stdout or "") + "\n" + str(done.stderr or "")).strip()
    return done.code, text[-600:]


def _codegen_argv() -> list[str]:
    row = next(
        (o for o in derive_manifest.OWNERSHIP if o.ownership_class == derive_manifest.CODEGEN),
        None,
    )
    if row is None or not row.refresh:
        raise Refusal(NOT_MEASURED, "manifest has no codegen writer")
    return shlex.split(row.refresh)


def default_commands() -> Commands:
    rederive = (
        ["uv", "run", "python", "scripts/rederive.py"]
        if shutil.which("uv")
        else [sys.executable, "scripts/rederive.py"]
    )
    return Commands(
        codegen=lambda tree: _run_argv(_codegen_argv(), tree, 300.0),
        rederive_commit=lambda tree: _run_argv([*rederive, "--commit"], tree, 1800.0),
        rederive_check=lambda tree: _run_argv([*rederive, "--check"], tree, 600.0),
        docs_drift=lambda tree: _run_argv(["make", "docs-drift"], tree, 300.0),
    )


def _git(root: Path, *args: str, timeout: float = 120.0) -> Ran:
    return proc.run(("git", *args), cwd=root, timeout=timeout)


def _git_ok(root: Path, *args: str, what: str, code: int = REFUSED) -> str:
    done = _git(root, *args)
    if done.code != 0:
        raise Refusal(code, f"{what}: {(done.stderr or done.stdout).strip()[-300:]}")
    return str(done.stdout)


def _blob(root: Path, commit: str, path: str) -> str | None:
    done = _git(root, "rev-parse", "--verify", "--quiet", f"{commit}:{path}")
    value = done.stdout.strip() if done.code == 0 else ""
    return value or None


def _show_text(root: Path, commit: str, path: str) -> str | None:
    done = _git(root, "show", f"{commit}:{path}")
    return str(done.stdout) if done.code == 0 else None


def _parse_tree_list(stdout: str) -> tuple[str, list[str]]:
    lines = stdout.splitlines()
    tree = lines[0].strip() if lines else ""
    conflicts: list[str] = []
    for line in lines[1:]:
        if not line.strip():
            break
        name = line.split("\t", 1)[1] if "\t" in line else line
        conflicts.append(name.strip())
    return tree, sorted(set(conflicts))


def _merge_tree(root: Path, ours: str, theirs: str) -> tuple[str, list[str]]:
    done = _git(root, "merge-tree", "--write-tree", "--name-only", ours, theirs)
    if done.code not in (0, 1):
        raise Refusal(
            REFUSED, f"git merge-tree failed for {ours[:9]} + {theirs[:9]}: {done.stderr.strip()[:200]}"
        )
    return _parse_tree_list(str(done.stdout))


def _conflict_mechanical(root: Path, ours: str, theirs: str, path: str) -> tuple[bool, str]:
    cls = derive_manifest.ownership_class(path)
    if cls in derive_manifest.WHOLE_DERIVED_CLASSES:
        return True, f"derived:{cls}"
    if cls == derive_manifest.LINE and derive_manifest.line_conflict_pinned_git(root, ours, theirs, path):
        return True, "line:pinned"
    owner = derive_manifest.owner_for(path)
    return False, f"{cls or 'unknown'} owner={owner.owner if owner else 'unknown'}"


def _tree_entry(root: Path, tree: str, path: str) -> tuple[str, str] | None:
    done = _git(root, "ls-tree", "-z", tree, "--", path)
    record = str(done.stdout).split("\0")[0] if done.code == 0 and done.stdout else ""
    meta, _, actual = record.partition("\t")
    parts = meta.split()
    return (parts[0], parts[2]) if len(parts) >= 3 and actual == path else None


def _reset_pinned_text(path: str, merged: str, base: str) -> str | None:
    patterns = derive_manifest.line_patterns(path)
    if not patterns:
        return merged
    base_pins: dict[str, str] = {}
    for line in base.splitlines(keepends=True):
        if any(pattern.match(line.rstrip("\r\n")) for pattern in patterns):
            match = PIN_KEY_RE.match(line)
            if match:
                base_pins[match.group(1)] = line
    out: list[str] = []
    for line in merged.splitlines(keepends=True):
        if any(pattern.match(line.rstrip("\r\n")) for pattern in patterns):
            match = PIN_KEY_RE.match(line)
            if not match or match.group(1) not in base_pins:
                return None
            out.append(base_pins[match.group(1)])
        else:
            out.append(line)
    return "".join(out)


def _reset_derived_tree(root: Path, tree: str, ours: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        index = str(Path(tmp) / "index")
        env = dict(os.environ, GIT_INDEX_FILE=index)
        ran = proc.run(("git", "read-tree", tree), cwd=root, timeout=60, env=env)
        if ran.code != 0:
            raise Refusal(REFUSED, "read-tree failed while resetting derived paths")
        for path in sorted(derive_manifest.WHOLE_DERIVED_PATHS):
            entry = _tree_entry(root, ours, path)
            if entry is not None:
                mode, blob = entry
                cmd = ("git", "update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}")
            else:
                cmd = ("git", "update-index", "--force-remove", "--", path)
            done = proc.run(cmd, cwd=root, timeout=30, env=env)
            if done.code != 0:
                raise Refusal(REFUSED, f"update-index failed for {path}")
        for path in sorted(derive_manifest.LINE_PATTERNS):
            merged_text = _show_text(root, tree, path)
            base_text = _show_text(root, ours, path)
            if merged_text is None or base_text is None:
                if merged_text != base_text:
                    raise Refusal(REFUSED, f"line-owned {path} missing on one side of the wave")
                continue
            reset = _reset_pinned_text(path, merged_text, base_text)
            if reset is None:
                raise Refusal(REFUSED, f"line-owned {path} changed an unpinned or unknown pin line")
            entry = _tree_entry(root, tree, path) or ("100644", "")
            blobfile = Path(tmp) / "blob"
            blobfile.write_text(reset, encoding="utf-8")
            hashed = proc.run(("git", "hash-object", "-w", str(blobfile)), cwd=root, timeout=30)
            if hashed.code != 0:
                raise Refusal(REFUSED, f"hash-object failed for {path}")
            blob = str(hashed.stdout).strip()
            done = proc.run(
                ("git", "update-index", "--add", "--cacheinfo", f"{entry[0]},{blob},{path}"),
                cwd=root, timeout=30, env=env,
            )
            if done.code != 0:
                raise Refusal(REFUSED, f"update-index failed for {path}")
        written = proc.run(("git", "write-tree"), cwd=root, timeout=60, env=env)
        if written.code != 0 or not str(written.stdout).strip():
            raise Refusal(REFUSED, "write-tree failed while resetting derived paths")
        return str(written.stdout).splitlines()[0].strip()


def _commit_tree(root: Path, tree: str, parent: str, message: str) -> str:
    done = _git(root, "commit-tree", tree, "-p", parent, "-m", message)
    if done.code != 0 or not str(done.stdout).strip():
        raise Refusal(REFUSED, f"commit-tree failed: {done.stderr.strip()[:200]}")
    return str(done.stdout).splitlines()[0].strip()


def build_source_only(root: Path, base: str, prs: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    current = base
    steps: list[dict[str, Any]] = []
    for item in prs:
        head = item["head"]
        tree, conflicts = _merge_tree(root, current, head)
        semantic: list[dict[str, str]] = []
        for path in conflicts:
            ok, why = _conflict_mechanical(root, current, head, path)
            if not ok:
                semantic.append({"path": path, "reason": why})
        if semantic:
            raise Refusal(REFUSED, f"PR #{item['pr']} has non-mechanical conflict: {semantic}")
        fixed = _reset_derived_tree(root, tree, current)
        commit = _commit_tree(
            root, fixed, current,
            f"wave source-only: PR #{item['pr']} @ {head[:10]}",
        )
        steps.append({
            "pr": item["pr"], "head": head, "conflicts": conflicts,
            "commit": commit, "tree": fixed,
        })
        current = commit
    return current, steps


def _delta_meta(data: dict[str, Any]) -> dict[str, Any]:
    nested = data.get("delta") if isinstance(data.get("delta"), dict) else {}
    meta: dict[str, Any] = {}
    for key in (
        "reviewed_parent", "delta_of", "delta_files", "delta_derived_files",
        "delta_semantic_blobs", "delta_evidence", "delta_kind",
    ):
        value = data.get(key)
        if value is None:
            value = nested.get(key)
        if value is not None:
            meta[key] = value
    return meta


def _review_for(pr: dict[str, Any], review_dir: Path) -> tuple[Path, dict[str, Any]]:
    file_name = ((pr.get("review") or {}).get("file")) if isinstance(pr.get("review"), dict) else None
    if not isinstance(file_name, str) or not file_name:
        raise Refusal(REFUSED, f"PR #{pr.get('pr')} preflight has no exact-head review file")
    path = review_dir / Path(file_name).name
    if not path.is_file():
        raise Refusal(REFUSED, f"PR #{pr.get('pr')} review file missing: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise Refusal(REFUSED, f"PR #{pr.get('pr')} review unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise Refusal(REFUSED, f"PR #{pr.get('pr')} review is not an object")
    if str(data.get("sha") or "").strip().lower() != str(pr.get("head") or "").strip().lower():
        raise Refusal(REFUSED, f"PR #{pr.get('pr')} review sha is not exact head")
    return path, data


def _check_review_verdict(root: Path, review_path: Path) -> str:
    script = root / "scripts" / "review_verdict.py"
    if not script.is_file():
        raise Refusal(NOT_MEASURED, "scripts/review_verdict.py missing")
    done = proc.run(
        (sys.executable, str(script), "--check", str(review_path)), cwd=root, timeout=60
    )
    text = (str(done.stdout or "") + "\n" + str(done.stderr or "")).strip()
    if done.code == 2:
        raise Refusal(NOT_MEASURED, f"review_verdict NOT MEASURED: {text[-200:]}")
    if done.code != 0:
        raise Refusal(REFUSED, f"review_verdict refused: {text[-300:]}")
    return text.splitlines()[0] if text else "OK"


def _criteria(data: dict[str, Any], pr_num: object) -> str:
    gate = data.get("revamp_criteria_gate")
    disposition = gate.get("disposition") if isinstance(gate, dict) else None
    if not isinstance(disposition, str) or not disposition.strip():
        raise Refusal(REFUSED, f"PR #{pr_num} has no recorded revamp criteria disposition")
    value = disposition.strip()
    if value not in CRITERIA_ALLOWED:
        raise Refusal(REFUSED, f"PR #{pr_num} criteria disposition {value!r} is not recognised")
    if value != "PASS":
        raise Refusal(REFUSED, f"PR #{pr_num} criteria disposition is {value}, not PASS")
    return value


def validate_preflight(
    root: Path, base: str, prs: list[dict[str, Any]], preflight: dict[str, Any],
    review_dir: Path, run_verdict: bool,
) -> dict[int, dict[str, Any]]:
    entries = {
        int(entry["pr"]): entry for entry in preflight.get("entries", [])
        if isinstance(entry, dict) and isinstance(entry.get("pr"), int)
    }
    results: dict[int, dict[str, Any]] = {}
    for item in prs:
        num, head = int(item["pr"]), str(item["head"])
        entry = entries.get(num)
        if entry is None:
            raise Refusal(REFUSED, f"PR #{num} absent from preflight")
        if str(entry.get("head") or "").lower() != head.lower():
            raise Refusal(REFUSED, f"PR #{num} preflight head != requested head")
        if entry.get("owner_hold"):
            raise Refusal(REFUSED, f"PR #{num} has owner hold")
        if str(entry.get("state") or "").upper() != "OPEN" or entry.get("draft"):
            raise Refusal(REFUSED, f"PR #{num} is not an open non-draft PR")
        unknown = entry.get("unknown") or []
        if unknown:
            raise Refusal(REFUSED, f"PR #{num} has unknown gates: {unknown}")
        merge_tree = entry.get("merge_tree") if isinstance(entry.get("merge_tree"), dict) else {}
        if merge_tree.get("status") == "unknown":
            raise Refusal(REFUSED, f"PR #{num} merge-tree unknown")
        if merge_tree.get("semantic_conflicts"):
            raise Refusal(REFUSED, f"PR #{num} has semantic conflicts: {merge_tree['semantic_conflicts']}")
        ownership = entry.get("wave_ownership") if isinstance(entry.get("wave_ownership"), dict) else {}
        owned = set(ownership.get("owned_blockers") or [])
        remaining = [b for b in (entry.get("blockers") or []) if b not in owned]
        if remaining:
            raise Refusal(REFUSED, f"PR #{num} has non-wave blockers: {remaining}")
        if not (entry.get("ready") or ownership.get("eligible")):
            raise Refusal(REFUSED, f"PR #{num} is not wave eligible")
        review = entry.get("review") if isinstance(entry.get("review"), dict) else {}
        if not review.get("match_live_head") or review.get("blockers_count") not in (0, None):
            raise Refusal(REFUSED, f"PR #{num} review is not exact-head with no blockers")
        currency = entry.get("review_currency") if isinstance(entry.get("review_currency"), dict) else {}
        if currency.get("exit") != 0:
            raise Refusal(
                REFUSED, f"PR #{num} review_currency exit {currency.get('exit')} != 0"
            )
        ci = entry.get("required_pr_ci") if isinstance(entry.get("required_pr_ci"), dict) else {}
        if ci.get("state") != "success":
            raise Refusal(REFUSED, f"PR #{num} required PR CI state {ci.get('state')} != success")
        mergeable, merge_state = str(entry.get("mergeable") or ""), str(entry.get("merge_state") or "")
        derived_only = (
            merge_tree.get("status") == "conflicts"
            and merge_tree.get("conflict_kind") == "derived"
            and not merge_tree.get("semantic_conflicts")
        )
        if mergeable == "CONFLICTING" and not derived_only:
            raise Refusal(REFUSED, f"PR #{num} mergeable CONFLICTING is not derived-only")
        if mergeable not in ("MERGEABLE", "CONFLICTING"):
            raise Refusal(REFUSED, f"PR #{num} mergeable {mergeable or 'unknown'} is not usable")
        if merge_state == "DIRTY" and not derived_only:
            raise Refusal(REFUSED, f"PR #{num} merge_state DIRTY is not derived-only")
        if merge_state not in ("CLEAN", "BEHIND", "DIRTY"):
            raise Refusal(REFUSED, f"PR #{num} merge_state {merge_state or 'unknown'} is not usable")
        review_path, data = _review_for({"pr": num, "head": head, "review": review}, review_dir)
        verdict_line = _check_review_verdict(root, review_path) if run_verdict else "skipped"
        disposition = _criteria(data, num)
        results[num] = {
            "pr": num, "head": head, "review_file": review_path.name,
            "review_verdict": verdict_line, "review_sha": data.get("sha"),
            "criteria_disposition": disposition,
            "review_currency_exit": currency.get("exit"),
            "required_pr_ci": ci.get("state"), "mergeable": mergeable,
            "merge_state": merge_state, "wave_owned_blockers": sorted(owned),
            "delta": _delta_meta(data),
        }
    return results


def _strip_pins(path: str, text: str) -> str:
    patterns = derive_manifest.line_patterns(path)
    return "".join(
        line for line in text.splitlines(keepends=True)
        if not any(pattern.match(line.rstrip("\r\n")) for pattern in patterns)
    )


def _declared_delta(meta: dict[str, Any], path: str, tip_blob: str | None) -> dict[str, Any] | None:
    semantic = meta.get("delta_semantic_blobs")
    declared = meta.get("delta_files")
    evidence = meta.get("delta_evidence")
    kind = str(meta.get("delta_kind") or "").strip()
    if isinstance(semantic, dict) and path in semantic and tip_blob:
        value = str(semantic[path]).strip().lower()
        if BLOB_RE.match(value) and (
            tip_blob.lower() == value
            or (len(value) >= 7 and tip_blob.lower().startswith(value))
        ):
            return {"kind": "semantic_blob", "declared_blob": value, "delta_kind": kind or None}
    if (
        isinstance(declared, list) and path in {str(x).strip() for x in declared}
        and isinstance(evidence, str) and evidence.strip()
        and kind in DELTA_EXPLICIT_KINDS
    ):
        return {"kind": kind, "evidence": evidence.strip()[:200]}
    return None


def source_equivalence(
    root: Path, base: str, final_tip: str, prs: list[dict[str, Any]],
    gates: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    report: dict[str, Any] = {"all_preserved": True, "prs": {}}
    for item in prs:
        num, head = int(item["pr"]), str(item["head"])
        merge_base = _git_ok(root, "merge-base", base, head, what=f"PR #{num} merge-base").strip()
        changed = _git_ok(
            root, "diff", "--name-only", f"{merge_base}..{head}", what=f"PR #{num} diff"
        )
        paths = sorted({
            line.strip() for line in changed.splitlines()
            if line.strip()
            and line.strip() not in derive_manifest.WHOLE_DERIVED_PATHS
        })
        meta = gates[num].get("delta") or {}
        files: dict[str, Any] = {}
        preserved = True
        for path in paths:
            reviewed = _blob(root, head, path)
            tip = _blob(root, final_tip, path)
            entry: dict[str, Any] = {
                "reviewed_head_blob": reviewed, "wave_tip_blob": tip,
                "status": "exact" if reviewed == tip else "mismatch",
            }
            if reviewed != tip:
                if derive_manifest.ownership_class(path) == derive_manifest.LINE:
                    head_text = _show_text(root, head, path)
                    tip_text = _show_text(root, final_tip, path)
                    if head_text is not None and tip_text is not None:
                        stripped_reviewed = _strip_pins(path, head_text)
                        stripped_tip = _strip_pins(path, tip_text)
                        if stripped_reviewed == stripped_tip:
                            entry["status"] = "line_hand_exact"
                            entry["note"] = "pinned lines differ; hand lines byte-identical"
                if entry["status"] == "mismatch":
                    declared = _declared_delta(meta, path, tip)
                    if declared is not None:
                        entry["status"] = "declared_delta"
                        entry["declaration"] = declared
                    else:
                        preserved = False
            files[path] = entry
        report["prs"][str(num)] = {
            **{k: gates[num][k] for k in (
                "head", "review_file", "review_sha", "review_verdict",
                "criteria_disposition", "review_currency_exit", "required_pr_ci",
                "mergeable", "merge_state", "wave_owned_blockers",
            )},
            "source_files": files, "all_preserved": preserved,
        }
        if not preserved:
            report["all_preserved"] = False
    return report


def _check_live_base(root: Path, remote: str, base_ref: str, base: str) -> str:
    done = _git(root, "ls-remote", remote, f"refs/heads/{base_ref}")
    if done.code != 0:
        raise Refusal(NOT_MEASURED, f"live base NOT MEASURED: ls-remote {remote} failed")
    parts = str(done.stdout).split()
    live = parts[0] if parts else ""
    if live.lower() != base.lower():
        raise Refusal(
            REFUSED, f"stale frozen base {base[:9]} != live {remote}/{base_ref} {live[:9] or 'absent'}"
        )
    return live


def _record_command(
    records: list[dict[str, Any]], name: str, fn: Callable[[Path], tuple[int, str]], tree: Path,
) -> int:
    started = time.monotonic()
    code, detail = fn(tree)
    records.append({
        "name": name, "exit": code, "seconds": round(time.monotonic() - started, 2),
        "detail": detail,
    })
    return code


def _clean_worktree(root: Path, wt: Path) -> bool:
    done = _git(root, "worktree", "remove", str(wt))
    return done.code == 0


def _pinned_lines(path: str, text: str) -> list[str]:
    patterns = derive_manifest.line_patterns(path)
    return [
        line.rstrip("\r\n") for line in text.splitlines()
        if any(pattern.match(line.rstrip("\r\n")) for pattern in patterns)
    ]


def _derived_changes_before(root: Path, base: str, tip: str) -> list[str]:
    changed = {
        line.strip()
        for line in _git_ok(root, "diff", "--name-only", f"{base}..{tip}",
                            what="source-only diff").splitlines()
        if line.strip()
    }
    bad = sorted(changed & derive_manifest.WHOLE_DERIVED_PATHS)
    for path in sorted(changed & set(derive_manifest.LINE_PATTERNS)):
        base_text = _show_text(root, base, path)
        tip_text = _show_text(root, tip, path)
        if base_text is None or tip_text is None or (
            _pinned_lines(path, base_text) != _pinned_lines(path, tip_text)
        ):
            bad.append(path)
    return sorted(set(bad))


def materialize(
    root: Path, base: str, prs: list[dict[str, Any]], preflight: dict[str, Any],
    review_dir: Path, receipt_path: Path, *, branch: str | None = None,
    remote: str = "origin", base_ref: str = "revamp/backend-revamp",
    commands: Commands | None = None, run_verdict: bool = True,
) -> int:
    try:
        if not FULL_SHA.match(base):
            raise Refusal(REFUSED, "--base must be a full 40-char commit sha")
        for item in prs:
            if not FULL_SHA.match(str(item.get("head") or "")):
                raise Refusal(REFUSED, f"PR #{item.get('pr')} head must be a full sha")
            if _git(root, "cat-file", "-e", f"{item['head']}^{{commit}}").code != 0:
                raise Refusal(REFUSED, f"PR #{item['pr']} head {item['head'][:9]} not in repo")
        if _git(root, "cat-file", "-e", f"{base}^{{commit}}").code != 0:
            raise Refusal(REFUSED, f"base {base[:9]} not in repo")
        live = _check_live_base(root, remote, base_ref, base)
        gates = validate_preflight(root, base, prs, preflight, review_dir, run_verdict)
        source_tip, steps = build_source_only(root, base, prs)
        derived_before = _derived_changes_before(root, base, source_tip)
        if derived_before:
            raise Refusal(REFUSED, f"source-only view still changes derived paths: {derived_before}")
        branch_name = branch or f"wave/source-only-{base[:9]}"
        if _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch_name}").code == 0:
            raise Refusal(REFUSED, f"branch {branch_name} already exists; refusing to move it")
        _git_ok(root, "branch", branch_name, source_tip, what="branch create")
        parent = root.parent if root.parent.is_dir() else Path(tempfile.gettempdir())
        wt = Path(tempfile.mkdtemp(prefix="wave-materialize-", dir=str(parent)))
        succeeded = False
        try:
            wt.rmdir()
            added = _git(root, "worktree", "add", str(wt), branch_name)
            if added.code != 0:
                raise Refusal(REFUSED, f"worktree add failed: {added.stderr.strip()[:200]}")
            cmds = commands or default_commands()
            records: list[dict[str, Any]] = []
            code = _record_command(records, "codegen docs-openapi", cmds.codegen, wt)
            if code != 0:
                raise Refusal(NOT_MEASURED, f"codegen NOT MEASURED (exit {code}); never green")
            code = _record_command(records, "rederive --commit", cmds.rederive_commit, wt)
            if code != 0:
                raise Refusal(REFUSED, f"canonical rederive --commit exited {code}")
            if _git(wt, "status", "--porcelain").stdout.strip():
                raise Refusal(REFUSED, "rederive --commit left a dirty worktree")
            code = _record_command(records, "rederive --check", cmds.rederive_check, wt)
            if code != 0:
                raise Refusal(REFUSED, f"rederive --check exited {code} at wave tip")
            code = _record_command(records, "docs-drift", cmds.docs_drift, wt)
            if code != 0:
                raise Refusal(REFUSED, f"make docs-drift exited {code} at wave tip")
            final_tip = _git_ok(wt, "rev-parse", "HEAD", what="wave tip").strip()
            succeeded = True
        finally:
            removed = _clean_worktree(root, wt) if wt.exists() else True
            if not succeeded:
                _git(root, "update-ref", "-d", f"refs/heads/{branch_name}")
        equivalence = source_equivalence(root, base, final_tip, prs, gates)
        if not equivalence["all_preserved"]:
            missing = {
                pr: [p for p, row in body["source_files"].items() if row["status"] == "mismatch"]
                for pr, body in equivalence["prs"].items()
            }
            raise Refusal(REFUSED, f"source-equivalence mismatch: {missing}")
        derived_changed = sorted({
            line.strip()
            for line in _git_ok(
                root, "diff", "--name-only", f"{base}..{final_tip}", what="wave tip diff"
            ).splitlines()
            if line.strip() in derive_manifest.DERIVED_PATHS
        })
        receipt = {
            "tool": "wave_materialize", "version": 1,
            "base": {"sha": base, "ref": base_ref, "remote": remote, "live_sha": live,
                     "live_checked": True},
            "branch": branch_name,
            "source_only_tip": source_tip, "wave_tip": final_tip,
            "steps": steps,
            "preflight": {
                "criteria_gate": "PASS required per PR",
                "per_pr": list(gates.values()),
            },
            "commands": records,
            "source_equivalence": equivalence,
            "derived_changed_paths": derived_changed,
            "derived_before_materialize": derived_before,
            "worktree_removed": removed,
            "no_push": True, "no_merge": True,
            "merge_authority": (
                "unchanged: exact-SHA review JSON, review_currency exit 0, required PR CI, "
                "mergeability, owner gates and revamp criteria PASS disposition; normal merge only"
            ),
            "limits": [
                "materializer never pushes or merges",
                "full wave-tip tests/static/land-check remain the integrator's gate",
            ],
        }
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except Refusal as bad:
        label = "NOT MEASURED" if bad.code == NOT_MEASURED else "REFUSED"
        print(f"wave-materialize: exit {bad.code} — {label}: {bad.message}", file=sys.stderr)
        return bad.code
    print(
        f"wave-materialize: green — base {base[:9]} branch {branch_name} "
        f"wave_tip {final_tip[:9]} receipt {receipt_path}"
    )
    return 0


def _parse_prs(values: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[int] = set()
    for value in values:
        if "=" not in value:
            raise Refusal(REFUSED, f"--pr must be N=SHA, got {value!r}")
        num_text, head = value.split("=", 1)
        try:
            num = int(num_text.strip().lstrip("#"))
        except ValueError as exc:
            raise Refusal(REFUSED, f"--pr number invalid: {value!r}") from exc
        if num in seen:
            raise Refusal(REFUSED, f"duplicate --pr {num}")
        seen.add(num)
        items.append({"pr": num, "head": head.strip().lower()})
    if not items:
        raise Refusal(REFUSED, "at least one --pr N=SHA is required")
    return items


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=str(ROOT), help="product repository root")
    parser.add_argument("--base", required=True, help="frozen base commit sha")
    parser.add_argument("--pr", action="append", required=True, metavar="N=SHA",
                        help="PR number and exact head sha, in wave order")
    parser.add_argument("--preflight", required=True, metavar="PATH",
                        help="merge_train.py queue --json output for this wave")
    parser.add_argument("--review-dir", required=True, metavar="DIR",
                        help="exact-SHA review JSON directory")
    parser.add_argument("--receipt", required=True, metavar="PATH",
                        help="source-equivalence receipt output path")
    parser.add_argument("--branch", help="local wave branch name")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--base-ref", default="revamp/backend-revamp")
    args = parser.parse_args(argv)
    try:
        prs = _parse_prs(args.pr)
        preflight = json.loads(Path(args.preflight).read_text(encoding="utf-8"))
        if not isinstance(preflight, dict):
            raise Refusal(REFUSED, "preflight JSON must be an object")
    except (Refusal, OSError, json.JSONDecodeError) as bad:
        code = bad.code if isinstance(bad, Refusal) else NOT_MEASURED
        print(f"wave-materialize: exit {code} — {bad}", file=sys.stderr)
        return code
    return materialize(
        Path(args.repo).expanduser().resolve(), args.base, prs, preflight,
        Path(args.review_dir).expanduser().resolve(), Path(args.receipt).expanduser(),
        branch=args.branch, remote=args.remote, base_ref=args.base_ref,
    )


if __name__ == "__main__":
    raise SystemExit(main())
