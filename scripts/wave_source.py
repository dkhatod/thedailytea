"""Source-only wave tree builder and source-equivalence receipt helpers (including hub unions)."""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]
import derived_conflict  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

REFUSED, NOT_MEASURED = 1, 2
DELTA_EXPLICIT_KINDS = frozenset({"declared-sync", "explicit"})
BLOB_RE = re.compile(r"^[0-9a-f]{7,40}$")
PIN_KEY_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


class Refusal(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def git(root: Path, *args: str, timeout: float = 120.0, env: dict[str, str] | None = None) -> Ran:
    return proc.run(("git", *args), cwd=root, timeout=timeout, env=env)


def git_ok(root: Path, *args: str, what: str, code: int = REFUSED) -> str:
    done = git(root, *args)
    if done.code != 0:
        raise Refusal(code, f"{what}: {(done.stderr or done.stdout).strip()[-300:]}")
    return str(done.stdout)


def blob(root: Path, commit: str, path: str) -> str | None:
    done = git(root, "rev-parse", "--verify", "--quiet", f"{commit}:{path}")
    value = done.stdout.strip() if done.code == 0 else ""
    return value or None


def show_text(root: Path, commit: str, path: str) -> str | None:
    done = git(root, "show", f"{commit}:{path}")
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
    done = git(root, "merge-tree", "--write-tree", "--name-only", ours, theirs)
    if done.code not in (0, 1):
        raise Refusal(
            REFUSED,
            f"git merge-tree failed for {ours[:9]} + {theirs[:9]}: {done.stderr.strip()[:200]}",
        )
    return _parse_tree_list(str(done.stdout))


def _union_step(root: Path, ours: str, theirs: str, path: str) -> tuple[bool, str | None, str]:
    done = git(root, "merge-base", ours, theirs)
    if done.code != 0 or not str(done.stdout).strip():
        return False, None, "merge-base failed"
    base = str(done.stdout).splitlines()[0].strip()
    return derived_conflict.union_merge(
        path,
        show_text(root, base, path),
        show_text(root, ours, path),
        show_text(root, theirs, path),
    )


def _conflict_mechanical(root: Path, ours: str, theirs: str, path: str) -> tuple[bool, str]:
    cls = derive_manifest.ownership_class(path)
    if cls in derive_manifest.WHOLE_DERIVED_CLASSES:
        return True, f"derived:{cls}"
    if cls == derive_manifest.LINE and derived_conflict.line_conflict_pinned_git(
        root, ours, theirs, path
    ):
        return True, "line:pinned"
    if cls == derive_manifest.UNION:
        ok, _text, why = _union_step(root, ours, theirs, path)
        return (True, "union") if ok else (False, f"union conflict: {why}")
    owner = derive_manifest.owner_for(path)
    return False, f"{cls or 'unknown'} owner={owner.owner if owner else 'unknown'}"


def _tree_entry(root: Path, tree: str, path: str) -> tuple[str, str] | None:
    done = git(root, "ls-tree", "-z", tree, "--", path)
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
    mode = "normal"
    for line in merged.splitlines(keepends=True):
        if line.startswith("<<<<<<<"):
            mode = "ours"
            continue
        if line.startswith("|||||||"):
            mode = "base"
            continue
        if line.startswith("======="):
            mode = "theirs"
            continue
        if line.startswith(">>>>>>>"):
            mode = "normal"
            continue
        if mode in ("base", "theirs"):
            continue
        if any(pattern.match(line.rstrip("\r\n")) for pattern in patterns):
            match = PIN_KEY_RE.match(line)
            if not match or match.group(1) not in base_pins:
                return None
            out.append(base_pins[match.group(1)])
        else:
            out.append(line)
    return "".join(out)


def _reset_derived_tree(
    root: Path, tree: str, ours: str, union_overrides: dict[str, str | None] | None = None
) -> str:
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
            merged_text = show_text(root, tree, path)
            base_text = show_text(root, ours, path)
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
                cwd=root,
                timeout=30,
                env=env,
            )
            if done.code != 0:
                raise Refusal(REFUSED, f"update-index failed for {path}")
        for path, text in sorted((union_overrides or {}).items()):
            if text is None:
                cmd = ("git", "update-index", "--force-remove", "--", path)
            else:
                blobfile = Path(tmp) / "union"
                blobfile.write_text(text, encoding="utf-8")
                hashed = proc.run(("git", "hash-object", "-w", str(blobfile)), cwd=root, timeout=30)
                if hashed.code != 0:
                    raise Refusal(REFUSED, f"hash-object failed for {path}")
                blob = str(hashed.stdout).strip()
                cmd = ("git", "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
            done = proc.run(cmd, cwd=root, timeout=30, env=env)
            if done.code != 0:
                raise Refusal(REFUSED, f"update-index failed for {path}")
        written = proc.run(("git", "write-tree"), cwd=root, timeout=60, env=env)
        if written.code != 0 or not str(written.stdout).strip():
            raise Refusal(REFUSED, "write-tree failed while resetting derived paths")
        return str(written.stdout).splitlines()[0].strip()


def _commit_stamp(root: Path, commit: str) -> dict[str, str]:
    done = git(root, "show", "-s", "--format=%aI%x00%cI", commit)
    fields = str(done.stdout).rstrip("\n").split("\0") if done.code == 0 else []
    if len(fields) != 2 or not all(field.strip() for field in fields):
        raise Refusal(REFUSED, f"commit date provenance unreadable for {commit[:10]}")
    author, committer = (field.strip() for field in fields)
    return {"GIT_AUTHOR_DATE": author, "GIT_COMMITTER_DATE": committer}


def _commit_tree(root: Path, tree: str, parent: str, message: str, stamp: dict[str, str]) -> str:
    env = {**os.environ, **stamp}
    done = git(root, "commit-tree", tree, "-p", parent, "-m", message, env=env)
    if done.code != 0 or not str(done.stdout).strip():
        raise Refusal(REFUSED, f"commit-tree failed: {done.stderr.strip()[:200]}")
    return str(done.stdout).splitlines()[0].strip()


def build_source_only(
    root: Path, base: str, prs: list[dict[str, Any]]
) -> tuple[str, list[dict[str, Any]]]:
    current = base
    steps: list[dict[str, Any]] = []
    for item in prs:
        head = item["head"]
        tree, conflicts = _merge_tree(root, current, head)
        merge_base = (
            git_ok(root, "merge-base", current, head, what=f"PR #{item['pr']} merge-base")
            .splitlines()[0]
            .strip()
        )
        changed = git_ok(
            root, "diff", "--name-only", f"{merge_base}..{head}", what=f"PR #{item['pr']} diff"
        )
        union_changed = sorted(
            {line.strip() for line in changed.splitlines() if line.strip()}
            & derive_manifest.UNION_PATHS
        )
        union_overrides: dict[str, str | None] = {}
        semantic: list[dict[str, str]] = []
        for path in union_changed:
            ok, text, why = derived_conflict.union_merge(
                path,
                show_text(root, merge_base, path),
                show_text(root, current, path),
                show_text(root, head, path),
            )
            if ok:
                union_overrides[path] = text
            else:
                semantic.append({"path": path, "reason": f"hub-union conflict: {why}"})
        for path in conflicts:
            if path in union_overrides or any(one["path"] == path for one in semantic):
                continue
            ok, why = _conflict_mechanical(root, current, head, path)
            if not ok:
                semantic.append({"path": path, "reason": why})
        if semantic:
            raise Refusal(REFUSED, f"PR #{item['pr']} has non-mechanical conflict: {semantic}")
        fixed = _reset_derived_tree(root, tree, current, union_overrides)
        commit = _commit_tree(
            root,
            fixed,
            current,
            f"wave source-only: PR #{item['pr']} @ {head[:10]}",
            _commit_stamp(root, head),
        )
        steps.append(
            {
                "pr": item["pr"],
                "head": head,
                "conflicts": conflicts,
                "commit": commit,
                "tree": fixed,
            }
        )
        current = commit
    return current, steps


def _strip_pins(path: str, text: str) -> str:
    patterns = derive_manifest.line_patterns(path)
    return "".join(
        line
        for line in text.splitlines(keepends=True)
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
            tip_blob.lower() == value or (len(value) >= 7 and tip_blob.lower().startswith(value))
        ):
            return {"kind": "semantic_blob", "declared_blob": value, "delta_kind": kind or None}
    if (
        isinstance(declared, list)
        and path in {str(x).strip() for x in declared}
        and isinstance(evidence, str)
        and evidence.strip()
        and kind in DELTA_EXPLICIT_KINDS
    ):
        return {"kind": kind, "evidence": evidence.strip()[:200]}
    return None


def _line_diff_is_pinned(root: Path, base: str, head: str, path: str) -> bool:
    done = git(root, "diff", "-U0", f"{base}..{head}", "--", path)
    if done.code != 0:
        return False
    lines: list[str] = []
    for line in str(done.stdout).splitlines():
        if line.startswith(("+++", "---", "@@", "diff ", "index ")):
            continue
        if line.startswith(("+", "-")):
            lines.append(line[1:])
    return derive_manifest.changed_lines_are_pinned(path, lines)


def _base_merge_blob(
    root: Path,
    base: str,
    head: str,
    path: str,
    cache: dict[tuple[str, str], tuple[str, list[str]] | None],
) -> str | None:
    key = (base, head)
    if key not in cache:
        done = git(root, "merge-tree", "--write-tree", "--name-only", base, head)
        if done.code not in (0, 1):
            cache[key] = None
        else:
            tree, conflicts = _parse_tree_list(str(done.stdout))
            cache[key] = (tree, conflicts) if tree else None
    entry = cache[key]
    if entry is None:
        return None
    tree, conflicts = entry
    if path in conflicts:
        return None
    return blob(root, tree, path)


def _union_expected(
    root: Path, base: str, prs: list[dict[str, Any]], path: str
) -> tuple[bool, str | None, str]:
    current = show_text(root, base, path)
    for item in prs:
        head = str(item["head"])
        done = git(root, "merge-base", base, head)
        if done.code != 0 or not str(done.stdout).strip():
            return False, None, "merge-base failed"
        merge_base = str(done.stdout).splitlines()[0].strip()
        ok, current, why = derived_conflict.union_merge(
            path, show_text(root, merge_base, path), current, show_text(root, head, path)
        )
        if not ok:
            return False, None, why
    return True, current, ""


def source_equivalence(
    root: Path,
    base: str,
    final_tip: str,
    prs: list[dict[str, Any]],
    gates: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    report: dict[str, Any] = {"all_preserved": True, "prs": {}}
    merge_cache: dict[tuple[str, str], tuple[str, list[str]] | None] = {}
    union_cache: dict[str, tuple[bool, str | None, str]] = {}
    for item in prs:
        num, head = int(item["pr"]), str(item["head"])
        merge_base = git_ok(root, "merge-base", base, head, what=f"PR #{num} merge-base").strip()
        changed = git_ok(
            root, "diff", "--name-only", f"{merge_base}..{head}", what=f"PR #{num} diff"
        )
        paths = []
        for raw in changed.splitlines():
            path = raw.strip()
            if not path or path in derive_manifest.WHOLE_DERIVED_PATHS:
                continue
            if derive_manifest.ownership_class(
                path
            ) == derive_manifest.LINE and _line_diff_is_pinned(root, merge_base, head, path):
                continue
            paths.append(path)
        paths = sorted(set(paths))
        meta = gates[num].get("delta") or {}
        files: dict[str, Any] = {}
        preserved = True
        for path in paths:
            reviewed = blob(root, head, path)
            tip = blob(root, final_tip, path)
            entry: dict[str, Any] = {
                "reviewed_head_blob": reviewed,
                "wave_tip_blob": tip,
                "status": "exact" if reviewed == tip else "mismatch",
            }
            if reviewed != tip:
                kind = derive_manifest.ownership_class(path)
                head_text = show_text(root, head, path)
                tip_text = show_text(root, final_tip, path)
                texts = head_text is not None and tip_text is not None
                if (
                    kind == derive_manifest.LINE
                    and texts
                    and (_strip_pins(path, head_text) == _strip_pins(path, tip_text))
                ):
                    entry["status"] = "line_hand_exact"
                    entry["note"] = "pinned lines differ; hand lines byte-identical"
                if kind == derive_manifest.SECTION and texts:
                    head_hand = derive_manifest.section_hand_text(path, head_text)
                    tip_hand = derive_manifest.section_hand_text(path, tip_text)
                    if head_hand is not None and head_hand == tip_hand:
                        entry["status"] = "section_hand_exact"
                        entry["note"] = (
                            "generated block differs; hand text outside markers byte-identical"
                        )
                if kind == derive_manifest.UNION and texts:
                    if path not in union_cache:
                        union_cache[path] = _union_expected(root, base, prs, path)
                    ok_union, expected_text, _why = union_cache[path]
                    if ok_union and expected_text == tip_text:
                        entry["status"] = "wave_union_exact"
                        entry["note"] = (
                            "wave-owned hub union preserves reviewed changes with wave peers"
                        )
                if entry["status"] == "mismatch" and kind == derive_manifest.UNION:
                    preserved = False
                elif entry["status"] == "mismatch":
                    declared = _declared_delta(meta, path, tip)
                    if declared is not None:
                        entry["status"] = "declared_delta"
                        entry["declaration"] = declared
                    else:
                        merged = _base_merge_blob(root, base, head, path, merge_cache)
                        if merged is not None and merged == tip:
                            entry["status"] = "base_merge_exact"
                            entry["base_merge_blob"] = merged
                            entry["note"] = (
                                "merge-tip blob equals clean base+PR merge; "
                                "PR hunks preserved with base-only changes"
                            )
                        else:
                            preserved = False
            files[path] = entry
        report["prs"][str(num)] = {
            **{
                k: gates[num][k]
                for k in (
                    "head",
                    "review_file",
                    "review_sha",
                    "review_verdict",
                    "criteria_disposition",
                    "review_currency_exit",
                    "required_pr_ci",
                    "mergeable",
                    "merge_state",
                    "wave_owned_blockers",
                )
            },
            "source_files": files,
            "all_preserved": preserved,
        }
        if not preserved:
            report["all_preserved"] = False
    return report


def _pinned_lines(path: str, text: str) -> list[str]:
    patterns = derive_manifest.line_patterns(path)
    return [
        line.rstrip("\r\n")
        for line in text.splitlines()
        if any(pattern.match(line.rstrip("\r\n")) for pattern in patterns)
    ]


def derived_changes_before(root: Path, base: str, tip: str) -> list[str]:
    changed = {
        line.strip()
        for line in git_ok(
            root, "diff", "--name-only", f"{base}..{tip}", what="source-only diff"
        ).splitlines()
        if line.strip()
    }
    bad = sorted(changed & derive_manifest.WHOLE_DERIVED_PATHS)
    for path in sorted(changed & set(derive_manifest.LINE_PATTERNS)):
        base_text = show_text(root, base, path)
        tip_text = show_text(root, tip, path)
        if (
            base_text is None
            or tip_text is None
            or (_pinned_lines(path, base_text) != _pinned_lines(path, tip_text))
        ):
            bad.append(path)
    for path in sorted(changed & derive_manifest.SECTION_PATHS):
        base_text = show_text(root, base, path)
        tip_text = show_text(root, tip, path)
        if (
            base_text is None
            or tip_text is None
            or derive_manifest.section_generated_changed(path, base_text, tip_text)
        ):
            bad.append(path)
    return sorted(set(bad))
