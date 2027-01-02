"""Materialize a source-only wave: precheck, codegen, rederive, receipt; never push or merge.

Reads the one ownership manifest (`scripts/derive_manifest.py`) and a preflight JSON from
`tools/merge_train.py queue`. Refuses before changing refs when any per-PR gate is missing:
exact-SHA review JSON, review_currency exit 0, required PR CI success, wave-owned mergeability,
owner hold absence and revamp criteria disposition PASS. Builds source-only wave commits from the
frozen base and PR heads, prechecks source equivalence against the source-only tip before
creating a branch/worktree or running codegen, then materializes codegen (`make docs-openapi`),
one canonical `size_pins.py --write --why <frozen wave reason>` budget/pin step (preserving the
source-owned reason ledger; refusing above-ceiling growth, source reason changes or non-owned
writes) and one canonical `rederive.py --commit` in a temporary worktree -- including the DB-backed
`docs/schema.md` section from a fresh disposable database migrated at the wave tip, failing closed
when no database/migration is measurable -- rechecks equivalence at the wave tip and writes a
receipt mapping each reviewed head source blob to the wave-tip blob with status exact,
line_hand_exact, section_hand_exact, base_merge_exact; legacy delta declarations fail closed. Any
refusal removes a newly created wave branch/worktree/receipt and preserves pre-existing refs. Never
pushes, merges or edits PR branches.

Exit: 0 green + receipt · 1 refused · 2 NOT MEASURED (offline codegen/live base/preflight or
unavailable database/migration for the schema doc)."""

from __future__ import annotations

import argparse
import dataclasses
import json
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
import wave_source as ws  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from wave_source import (  # noqa: E402  # pyrefly: ignore[missing-import]
    NOT_MEASURED,
    REFUSED,
    Refusal,
)

CRITERIA_ALLOWED = frozenset({"PASS", "FIX-IN-PR", "SPLIT", "PARK-REBUILD"})
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
SIZE_REASONS = "scripts/size_debt_reasons.json"


@dataclasses.dataclass(frozen=True)
class Commands:
    codegen: Callable[[Path], tuple[int, str]]
    size_pins: Callable[[Path, str], tuple[int, str]]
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


def default_commands(why: str | None = None) -> Commands:
    reason = why or "frozen wave materialization: record reviewed source growth within ceilings"
    prefix = ["uv", "run", "python"] if shutil.which("uv") else [sys.executable]
    rederive = [*prefix, "scripts/rederive.py"]
    pins = [*prefix, "scripts/size_pins.py"]
    return Commands(
        codegen=lambda tree: _run_argv(_codegen_argv(), tree, 300.0),
        size_pins=lambda tree, why: _run_argv(
            [*pins, "--write", "--why", why or reason], tree, 300.0
        ),
        rederive_commit=lambda tree: _run_argv([*rederive, "--commit"], tree, 1800.0),
        rederive_check=lambda tree: _run_argv([*rederive, "--check"], tree, 600.0),
        docs_drift=lambda tree: _run_argv(["make", "docs-drift"], tree, 300.0),
    )


def _delta_meta(data: dict[str, Any]) -> dict[str, Any]:
    nested = data.get("delta") if isinstance(data.get("delta"), dict) else {}
    meta = {
        key: data.get(key) if data.get(key) is not None else nested.get(key)
        for key in ws.STRICT_DELTA_KEYS
        if data.get(key) is not None or nested.get(key) is not None
    }
    refused = ws.delta_meta_refusal(meta, data)
    if refused:
        raise Refusal(
            REFUSED,
            "legacy_delta_declarations_refused: delta metadata schema invalid: "
            + ", ".join(refused),
        )
    return meta


def _review_for(pr: dict[str, Any], review_dir: Path) -> tuple[Path, dict[str, Any]]:
    file_name = (
        ((pr.get("review") or {}).get("file")) if isinstance(pr.get("review"), dict) else None
    )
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
    root: Path,
    base: str,
    prs: list[dict[str, Any]],
    preflight: dict[str, Any],
    review_dir: Path,
    run_verdict: bool,
) -> dict[int, dict[str, Any]]:
    entries = {
        int(entry["pr"]): entry
        for entry in preflight.get("entries", [])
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
            raise Refusal(
                REFUSED, f"PR #{num} has semantic conflicts: {merge_tree['semantic_conflicts']}"
            )
        ownership = (
            entry.get("wave_ownership") if isinstance(entry.get("wave_ownership"), dict) else {}
        )
        owned = set(ownership.get("owned_blockers") or [])
        remaining = [b for b in (entry.get("blockers") or []) if b not in owned]
        if remaining:
            raise Refusal(REFUSED, f"PR #{num} has non-wave blockers: {remaining}")
        if not (entry.get("ready") or ownership.get("eligible")):
            raise Refusal(REFUSED, f"PR #{num} is not wave eligible")
        review = entry.get("review") if isinstance(entry.get("review"), dict) else {}
        if not review.get("match_live_head") or review.get("blockers_count") not in (0, None):
            raise Refusal(REFUSED, f"PR #{num} review is not exact-head with no blockers")
        currency = (
            entry.get("review_currency") if isinstance(entry.get("review_currency"), dict) else {}
        )
        if currency.get("exit") != 0:
            raise Refusal(REFUSED, f"PR #{num} review_currency exit {currency.get('exit')} != 0")
        ci = entry.get("required_pr_ci") if isinstance(entry.get("required_pr_ci"), dict) else {}
        if ci.get("state") != "success":
            raise Refusal(REFUSED, f"PR #{num} required PR CI state {ci.get('state')} != success")
        mergeable, merge_state = (
            str(entry.get("mergeable") or ""),
            str(entry.get("merge_state") or ""),
        )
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
            raise Refusal(
                REFUSED, f"PR #{num} merge_state {merge_state or 'unknown'} is not usable"
            )
        review_path, data = _review_for({"pr": num, "head": head, "review": review}, review_dir)
        verdict_line = _check_review_verdict(root, review_path) if run_verdict else "skipped"
        disposition = _criteria(data, num)
        results[num] = {
            "pr": num,
            "head": head,
            "review_file": review_path.name,
            "review_verdict": verdict_line,
            "review_sha": data.get("sha"),
            "criteria_disposition": disposition,
            "review_currency_exit": currency.get("exit"),
            "required_pr_ci": ci.get("state"),
            "mergeable": mergeable,
            "merge_state": merge_state,
            "wave_owned_blockers": sorted(owned),
            "delta": _delta_meta(data),
        }
    return results


def _check_live_base(root: Path, remote: str, base_ref: str, base: str) -> str:
    done = ws.git(root, "ls-remote", remote, f"refs/heads/{base_ref}")
    if done.code != 0:
        raise Refusal(NOT_MEASURED, f"live base NOT MEASURED: ls-remote {remote} failed")
    parts = str(done.stdout).split()
    live = parts[0] if parts else ""
    if live.lower() != base.lower():
        raise Refusal(
            REFUSED,
            f"stale frozen base {base[:9]} != live {remote}/{base_ref} {live[:9] or 'absent'}",
        )
    return live


def _record_command(
    records: list[dict[str, Any]],
    name: str,
    fn: Callable[[Path], tuple[int, str]],
    tree: Path,
) -> int:
    started = time.monotonic()
    code, detail = fn(tree)
    records.append(
        {
            "name": name,
            "exit": code,
            "seconds": round(time.monotonic() - started, 2),
            "detail": detail,
        }
    )
    return code


def _clean_worktree(root: Path, wt: Path, force: bool = False) -> bool:
    args = ["worktree", "remove"]
    if force:
        args.append("--force")
    done = ws.git(root, *args, str(wt))
    if done.code != 0 and not force:
        ws.git(root, "worktree", "remove", "--force", str(wt))
    ws.git(root, "worktree", "prune")
    if wt.exists():
        shutil.rmtree(wt, ignore_errors=True)
        ws.git(root, "worktree", "prune")
    return not wt.exists()


def _mismatch_summary(equivalence: dict[str, Any]) -> dict[str, list[str]]:
    return {
        pr: [p for p, row in body["source_files"].items() if row["status"] == "mismatch"]
        for pr, body in equivalence["prs"].items()
    }


def _wave_reason(base: str, prs: list[dict[str, Any]]) -> str:
    members = ", ".join(f"#{int(item['pr'])}@{str(item['head'])[:9]}" for item in prs)
    return (
        f"frozen wave {base[:9]} [{members}]: record reviewed source growth in "
        "integration-owned size budgets within existing ceilings"
    )


def _dirty_paths(root: Path) -> set[str]:
    done = ws.git(root, "status", "--porcelain", "--untracked-files=all")
    if done.code != 0:
        detail = (done.stderr or done.stdout).strip()[:200]
        raise Refusal(NOT_MEASURED, f"git status NOT MEASURED: {detail}")
    paths: set[str] = set()
    for line in str(done.stdout).splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.add(path.strip('"'))
    return paths


def _preserve_source_reasons(wt: Path, before: bytes | None) -> bool:
    path = wt / SIZE_REASONS
    after = path.read_bytes() if path.exists() else None
    if after == before:
        return False
    try:
        old = json.loads(before.decode("utf-8")) if before else {}
        new = json.loads(after.decode("utf-8")) if after else {}
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Refusal(REFUSED, f"size-pins reason ledger unreadable: {exc}") from exc
    if not isinstance(old, dict) or not isinstance(new, dict):
        raise Refusal(REFUSED, "size-pins reason ledger is not a JSON object")
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    unreasoned = sorted(
        rel
        for rel in set(old) & set(new)
        if old[rel] != new[rel] and (not isinstance(old.get(rel), str) or not str(old[rel]).strip())
    )
    if added or removed or unreasoned:
        raise Refusal(
            REFUSED,
            f"size-pins writer changed source-owned reason row(s) in {SIZE_REASONS}: "
            f"added={added} removed={removed} unreasoned={unreasoned}; "
            "every raised row needs a fresh written reason from its source PR",
        )
    if before is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(before)
    return True


def _commit_size_pin_outputs(
    wt: Path, dirty_before: set[str], reasons_before: bytes | None
) -> tuple[list[str], bool]:
    restored = _preserve_source_reasons(wt, reasons_before)
    changed = sorted(_dirty_paths(wt) - dirty_before)
    foreign = [path for path in changed if path not in derive_manifest.DERIVED_PATHS]
    if foreign:
        raise Refusal(
            REFUSED,
            f"size-pins writer changed non-owned or source path(s): {foreign}",
        )
    if changed:
        ws.git_ok(wt, "add", "--", *changed, what="size-pins add")
        ws.git_ok(
            wt,
            "commit",
            "-q",
            "-m",
            "chore(derived): refresh wave-tip size budgets and pins",
            "--",
            *changed,
            what="size-pins commit",
        )
    return changed, restored


def materialize(
    root: Path,
    base: str,
    prs: list[dict[str, Any]],
    preflight: dict[str, Any],
    review_dir: Path,
    receipt_path: Path,
    *,
    branch: str | None = None,
    remote: str = "origin",
    base_ref: str = "revamp/backend-revamp",
    commands: Commands | None = None,
    run_verdict: bool = True,
) -> int:
    try:
        if not FULL_SHA.match(base):
            raise Refusal(REFUSED, "--base must be a full 40-char commit sha")
        for item in prs:
            if not FULL_SHA.match(str(item.get("head") or "")):
                raise Refusal(REFUSED, f"PR #{item.get('pr')} head must be a full sha")
            if ws.git(root, "cat-file", "-e", f"{item['head']}^{{commit}}").code != 0:
                raise Refusal(REFUSED, f"PR #{item['pr']} head {item['head'][:9]} not in repo")
        if ws.git(root, "cat-file", "-e", f"{base}^{{commit}}").code != 0:
            raise Refusal(REFUSED, f"base {base[:9]} not in repo")
        live = _check_live_base(root, remote, base_ref, base)
        gates = validate_preflight(root, base, prs, preflight, review_dir, run_verdict)
        source_tip, steps = ws.build_source_only(root, base, prs)
        derived_before = ws.derived_changes_before(root, base, source_tip)
        if derived_before:
            raise Refusal(
                REFUSED, f"source-only view still changes derived paths: {derived_before}"
            )
        precheck_equivalence = ws.source_equivalence(root, base, source_tip, prs, gates)
        if not precheck_equivalence["all_preserved"]:
            missing = _mismatch_summary(precheck_equivalence)
            raise Refusal(REFUSED, f"source-equivalence mismatch: {missing}")
        branch_name = branch or f"wave/source-only-{base[:9]}"
        if ws.git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch_name}").code == 0:
            raise Refusal(REFUSED, f"branch {branch_name} already exists; refusing to move it")
        ws.git_ok(root, "branch", branch_name, source_tip, what="branch create")
        parent = root.parent if root.parent.is_dir() else Path(tempfile.gettempdir())
        wt = Path(tempfile.mkdtemp(prefix="wave-materialize-", dir=str(parent)))
        green = False
        removed = False
        receipt_existed_before = receipt_path.exists()
        try:
            wt.rmdir()
            added = ws.git(root, "worktree", "add", str(wt), branch_name)
            if added.code != 0:
                raise Refusal(REFUSED, f"worktree add failed: {added.stderr.strip()[:200]}")
            wave_why = _wave_reason(base, prs)
            cmds = commands or default_commands(wave_why)
            records: list[dict[str, Any]] = []
            code = _record_command(records, "codegen docs-openapi", cmds.codegen, wt)
            if code != 0:
                raise Refusal(NOT_MEASURED, f"codegen NOT MEASURED (exit {code}); never green")
            dirty_before = _dirty_paths(wt)
            reasons_path = wt / SIZE_REASONS
            reasons_before = reasons_path.read_bytes() if reasons_path.exists() else None
            code = _record_command(
                records,
                "size-pins --write --why",
                lambda tree: cmds.size_pins(tree, wave_why),
                wt,
            )
            if code != 0:
                detail = str(records[-1]["detail"])
                raise Refusal(
                    REFUSED,
                    f"size-pins --write --why exited {code} at wave tip: {detail[-300:]}",
                )
            size_paths, reasons_restored = _commit_size_pin_outputs(
                wt, dirty_before, reasons_before
            )
            code = _record_command(records, "rederive --commit", cmds.rederive_commit, wt)
            if code != 0:
                raise Refusal(
                    code if code == NOT_MEASURED else REFUSED,
                    f"canonical rederive --commit exited {code} (schema doc/DB fail-closed)",
                )
            if ws.git(wt, "status", "--porcelain").stdout.strip():
                raise Refusal(REFUSED, "rederive --commit left a dirty worktree")
            code = _record_command(records, "rederive --check", cmds.rederive_check, wt)
            if code != 0:
                raise Refusal(
                    code if code == NOT_MEASURED else REFUSED,
                    f"rederive --check exited {code} at wave tip",
                )
            code = _record_command(records, "docs-drift", cmds.docs_drift, wt)
            if code != 0:
                raise Refusal(REFUSED, f"make docs-drift exited {code} at wave tip")
            final_tip = ws.git_ok(wt, "rev-parse", "HEAD", what="wave tip").strip()
            equivalence = ws.source_equivalence(root, base, final_tip, prs, gates)
            if not equivalence["all_preserved"]:
                missing = _mismatch_summary(equivalence)
                raise Refusal(REFUSED, f"source-equivalence mismatch: {missing}")
            derived_changed = sorted(
                {
                    line.strip()
                    for line in ws.git_ok(
                        root, "diff", "--name-only", f"{base}..{final_tip}", what="wave tip diff"
                    ).splitlines()
                    if line.strip()
                    in (derive_manifest.DERIVED_PATHS | derive_manifest.SECTION_PATHS)
                }
            )
            removed = _clean_worktree(root, wt) if wt.exists() else True
            receipt = {
                "tool": "wave_materialize",
                "version": 1,
                "base": {
                    "sha": base,
                    "ref": base_ref,
                    "remote": remote,
                    "live_sha": live,
                    "live_checked": True,
                },
                "branch": branch_name,
                "source_only_tip": source_tip,
                "wave_tip": final_tip,
                "steps": steps,
                "preflight": {
                    "criteria_gate": "PASS required per PR",
                    "per_pr": list(gates.values()),
                },
                "source_equivalence_precheck": {
                    "all_preserved": precheck_equivalence["all_preserved"],
                    "source_tip": source_tip,
                },
                "commands": records,
                "size_pins": {
                    "why": wave_why,
                    "changed_paths": size_paths,
                    "source_reasons_preserved": True,
                    "reason_ledger_restored": reasons_restored,
                },
                "source_equivalence": equivalence,
                "derived_changed_paths": derived_changed,
                "derived_before_materialize": derived_before,
                "worktree_removed": removed,
                "no_push": True,
                "no_merge": True,
                "merge_authority": (
                    "unchanged: exact-SHA review JSON, review_currency exit 0, required PR CI, "
                    "mergeability, owner gates and revamp criteria PASS disposition; "
                    "normal merge only"
                ),
                "limits": [
                    "materializer never pushes or merges",
                    "full wave-tip tests/static/land-check remain the integrator's gate",
                ],
            }
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_path.write_text(
                json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            green = True
        finally:
            if wt.exists():
                removed = _clean_worktree(root, wt, force=not green)
            if not green:
                if not receipt_existed_before and receipt_path.exists():
                    receipt_path.unlink()
                ws.git(root, "update-ref", "-d", f"refs/heads/{branch_name}")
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
    parser.add_argument(
        "--pr",
        action="append",
        required=True,
        metavar="N=SHA",
        help="PR number and exact head sha, in wave order",
    )
    parser.add_argument(
        "--preflight",
        required=True,
        metavar="PATH",
        help="merge_train.py queue --json output for this wave",
    )
    parser.add_argument(
        "--review-dir", required=True, metavar="DIR", help="exact-SHA review JSON directory"
    )
    parser.add_argument(
        "--receipt", required=True, metavar="PATH", help="source-equivalence receipt output path"
    )
    parser.add_argument("--branch", help="local wave branch name")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--base-ref", default="revamp/backend-revamp")
    args = parser.parse_args(argv)
    try:
        prs = _parse_prs(args.pr)
        preflight = json.loads(Path(args.preflight).read_text(encoding="utf-8"))
        if not isinstance(preflight, dict):
            raise Refusal(REFUSED, "preflight JSON must be an object")
    except Refusal as bad:
        print(f"wave-materialize: exit {bad.code} — {bad}", file=sys.stderr)
        return bad.code
    except (OSError, json.JSONDecodeError) as bad:
        print(f"wave-materialize: exit {NOT_MEASURED} — {bad}", file=sys.stderr)
        return NOT_MEASURED
    return materialize(
        Path(args.repo).expanduser().resolve(),
        args.base,
        prs,
        preflight,
        Path(args.review_dir).expanduser().resolve(),
        Path(args.receipt).expanduser(),
        branch=args.branch,
        remote=args.remote,
        base_ref=args.base_ref,
    )


if __name__ == "__main__":
    raise SystemExit(main())
