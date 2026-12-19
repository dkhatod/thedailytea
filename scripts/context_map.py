"""The path → context router: layer, CONTEXT.md, owner doc, owning tests/commands, inbound links.

One engine for the deferred `make where PATH=…` (scout C6: build after the CONTEXT.md layers
land) and the link-graph scoreboard. For a path or a directory it answers, from data the tree
already owns:

    layer/role -> nearest CONTEXT.md -> owner doc (`governs:`/`verified:` frontmatter)
    -> declared owning tests (`harness.toml [[visibility.data_edges]]`) -> seam command
    (`[seam_checks]`) -> doc trigger (`[doc_triggers]`) -> inbound markdown links

`index()` is the snapshot `evidence/context-map.json` stores: governing docs, the inverted
`owners` map, the CONTEXT.md list, the harness.toml declarations and the link-graph stats
(documents, internal links, orphans, ADR index links, ADR records unreachable from the two entry
pages). Nothing is guessed: a page no `governs:` block names is printed **UNMAPPED**, and a
directory with no `CONTEXT.md` says **absent** — an honest absence, never a silent green. A path
that names no file or directory is refused (`no such path`), never printed as a `(file)`.

The human output is capped at 2 KB per path (`MAX_OUTPUT_BYTES`), because the reader is a lane
deciding whether to open another page, not a browser.

Exit: 0 printed / check green · 1 `--check` found the stored map stale · 2 not measured or refused
(not a git checkout, no tracked files, no map file to compare, or a query that is no such path).

    uv run python scripts/context_map.py backend/app/repositories/read_state.py
    uv run python scripts/context_map.py docs/composition-engine.md --json
    uv run python scripts/context_map.py --write                 # evidence/context-map.json
    uv run python scripts/context_map.py --check                 # stale map is red

`--check` is a gate, not a habit: `MAP_CHECK` in the Makefile runs it from `verify-static`, from the
shared `SCOPED_STATIC` chain and from `verify-static-changed`'s 0-changed arm, so a stale tracked
map reds the lane's gate first (18 Dec; 25 of 35 `visibility.data_edges` rows were stale at
08386e4eb with no gate reading the file). The fix is always `--write`, never a hand edit.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
import tomllib
from collections import deque
from collections.abc import Sequence
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

from scripts import check_doc_freshness as freshness  # noqa: E402

DEFAULT_MAP = "evidence/context-map.json"
MAX_OUTPUT_BYTES = 2048
#: A markdown link: `](target "optional title")`; angle-bracket destinations are not used here.
LINK_RE = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
#: Roles per layer, so a reader sees what a path is for and not only its number.
LAYER_ROLES = {
    "L0": "root router — contracts and pointers, no overview",
    "L1": "task map — one row per task, start here then next question",
    "L2": "per-dir context — subsystem pointer, <=1.5 KB",
    "L3": "one-owner page — a contract, vocabulary or rationale",
    "L4": "record/generated — queried by route, not read whole",
    "L5": "executable spec — a rule pinned by a failing exit code",
    "product-code": "product code — governed by L3 docs, proven by L5 tests",
    "directory": "directory — no CONTEXT.md; route by its files",
}


class Unmeasurable(Exception):
    """Nothing was measured: not a checkout or no tracked files."""


def _resolve(root: Path, value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def tracked_all(root: Path) -> list[str]:
    """Every tracked path, sorted; `Unmeasurable` outside a checkout or on an empty tree."""
    if proc.run(["git", "rev-parse", "--git-dir"], cwd=root).code != 0:
        raise Unmeasurable(f"{root} is not a git repository")
    done = proc.run(["git", "ls-files", "-z"], cwd=root, text=False)
    files = sorted(one.decode("utf-8", "replace") for one in done.stdout.split(b"\0") if one)
    if not files:
        raise Unmeasurable(f"no tracked files in {root}")
    return files


def tracked_docs(root: Path) -> list[str]:
    """Every tracked `*.md`, sorted."""
    return [path for path in tracked_all(root) if path.endswith(".md")]


def layer_for(path: str) -> str:
    """The context layer of one repository path (data rules, stable order)."""
    name = PurePosixPath(path).name
    if name == "AGENTS.md":
        return "L0"
    if path == "docs/README.md":
        return "L1"
    if name == "CONTEXT.md":
        return "L2"
    if path.startswith(("docs/adr/", "docs/archive/", "evidence/", "harness/report/")) or path in (
        "docs/concepts.md",
        "STATE.md",
    ):
        return "L4"
    if path.endswith(".md") or path == "harness/README.md":
        return "L3"
    in_product = path.startswith(("backend/", "frontend/", "plugins/"))
    if in_product and "/tests/" not in path and not path.startswith("backend/tests/"):
        return "product-code"
    if (
        path.endswith((".py", ".toml", ".sh"))
        or path
        in (
            "Makefile",
            "harness/harness.toml",
            "openapi.json",
            "pyproject.toml",
            "conftest.py",
            "alembic.ini",
            "uv.lock",
            "compose.yaml",
        )
        or path.startswith(".github/workflows/")
    ):
        return "L5"
    return "directory"


def _verified(value: str | None) -> str | None:
    """A `verified:` calendar day, or None when absent or not an ISO date."""
    if not value:
        return None
    day = value.strip()
    try:
        date.fromisoformat(day)
    except ValueError:
        return None
    return day


def _governs(fields: dict[str, str]) -> list[str]:
    raw = fields.get("governs", "")
    return [one for one in freshness.SEPARATOR.split(raw) if one]


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8", errors="replace")


def _governing(root: Path, docs: Sequence[str]) -> dict[str, dict[str, Any]]:
    """doc -> {governs, verified} for every page that declares a `governs:` block."""
    found: dict[str, dict[str, Any]] = {}
    for doc in docs:
        fields = freshness.front_matter(_read(root, doc))
        items = _governs(fields)
        if items:
            found[doc] = {"governs": items, "verified": _verified(fields.get("verified"))}
    return found


def _harness(root: Path) -> dict[str, Any]:
    """The three declaration tables this router reads from `harness/harness.toml`."""
    path = root / "harness" / "harness.toml"
    if not path.is_file():
        return {"data_edges": [], "seam_checks": {}, "doc_triggers": []}
    parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    visibility = parsed.get("visibility", {})
    # The `why` prose is the harness seam's own; the map stores only the routable fields (a
    # generated map that echoed the prose counted as a consumer in the projection census).
    edges = [
        {"glob": row["glob"], "tests": list(row.get("tests", []))}
        for row in visibility.get("data_edges", [])
        if "glob" in row
    ]
    triggers = [
        {
            "paths": list(row.get("paths", [])),
            "tier": row.get("tier", ""),
            "note": row.get("note", ""),
        }
        for row in parsed.get("doc_triggers", {}).get("rule", [])
    ]
    seams = {
        str(prefix): [str(word) for word in commands]
        for prefix, commands in parsed.get("seam_checks", {}).items()
        if isinstance(commands, list)
    }
    return {
        "data_edges": sorted(edges, key=lambda row: row["glob"]),
        "seam_checks": {key: seams[key] for key in sorted(seams)},
        "doc_triggers": triggers,
    }


def _links(root: Path, doc: str, tracked: set[str]) -> list[str]:
    """Internal markdown links in one doc, resolved to tracked paths (anchors and queries cut)."""
    text = _read(root, doc)
    found: list[str] = []
    for match in LINK_RE.finditer(text):
        raw = match.group(1).strip()
        if raw.startswith(("http://", "https://", "mailto:", "#", "<")):
            continue
        target = raw.split("#", 1)[0].split("?", 1)[0]
        if not target:
            continue
        if target.startswith("/"):
            rel = target.lstrip("/")
        else:
            rel = posixpath.normpath(posixpath.join(posixpath.dirname(doc), target))
        if rel.startswith("../"):
            continue
        rel = rel.rstrip("/") or "."
        if rel in tracked:
            found.append(rel)
    return sorted(set(found))


def _link_maps(
    root: Path, docs: Sequence[str], tracked: set[str]
) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
    """Inbound link sources per tracked target, and each doc's own resolved links."""
    inbound: dict[str, set[str]] = {}
    outward: dict[str, list[str]] = {}
    for doc in docs:
        targets = _links(root, doc, tracked)
        outward[doc] = targets
        for target in targets:
            if target != doc:
                inbound.setdefault(target, set()).add(doc)
    return inbound, outward


def _area(doc: str) -> str:
    for prefix in ("docs/adr/", ".agents/skills/", "docs/harness/", "docs/archive/"):
        if doc.startswith(prefix):
            return prefix.rstrip("/")
    return "other"


def _link_graph(
    root: Path,
    docs: Sequence[str],
    tracked: set[str],
    inbound: dict[str, set[str]],
    outward: dict[str, list[str]],
) -> dict[str, Any]:
    """The link-graph scoreboard: orphans, ADR click reachability and the biggest inbound hubs."""
    docs_set = set(docs)
    orphans = [doc for doc in docs if not inbound.get(doc)]
    adr_records = [
        doc
        for doc in docs
        if doc.startswith("docs/adr/")
        and PurePosixPath(doc).name not in ("README.md", "TEMPLATE.md")
    ]
    adr_orphans = [doc for doc in adr_records if not inbound.get(doc)]
    adr_readme = "docs/adr/README.md"
    adr_readme_links = len([one for one in outward.get(adr_readme, []) if one in docs_set])
    entries = [one for one in ("AGENTS.md", "docs/README.md") if one in docs_set]
    seen: set[str] = set(entries)
    queue = deque(entries)
    while queue:
        doc = queue.popleft()
        for target in outward.get(doc, []):
            if target in docs_set and target not in seen:
                seen.add(target)
                queue.append(target)
    adr_unreachable = [doc for doc in adr_records if doc not in seen]
    counts: dict[str, int] = {}
    for doc in orphans:
        counts[_area(doc)] = counts.get(_area(doc), 0) + 1
    top = sorted(
        ((doc, len(inbound.get(doc, set()))) for doc in docs),
        key=lambda row: (-row[1], row[0]),
    )[:5]
    return {
        "documents": len(docs),
        "markdown_links": sum(len(links) for links in outward.values()),
        "orphans": orphans,
        "orphan_docs": len(orphans),
        "orphan_bytes": sum(
            (root / doc).stat().st_size for doc in orphans if (root / doc).is_file()
        ),
        "orphan_areas": {key: counts[key] for key in sorted(counts)},
        "adr_total": len(adr_records),
        "adr_orphans": len(adr_orphans),
        "adr_readme_links": adr_readme_links,
        "reachable_from_entries": len(seen),
        "adr_unreachable": len(adr_unreachable),
        "top_inbound": [{"path": path, "inbound": count} for path, count in top],
    }


def index(root: Path) -> dict[str, Any]:
    """The router's input index and link-graph stats, deterministic and JSON-serializable."""
    tracked = tracked_all(root)
    tracked_set = set(tracked)
    docs = [path for path in tracked if path.endswith(".md")]
    governing = _governing(root, docs)
    owners: dict[str, list[str]] = {}
    for doc, row in governing.items():
        for item in row["governs"]:
            owners.setdefault(item, []).append(doc)
    context_files = [
        {"path": path, "dir": str(PurePosixPath(path).parent)}
        for path in tracked
        if PurePosixPath(path).name == "CONTEXT.md"
    ]
    inbound, outward = _link_maps(root, docs, tracked_set)
    harness = _harness(root)
    return {
        "schema": 1,
        "governing_docs": governing,
        "owners": {item: sorted(set(owners[item])) for item in sorted(owners)},
        "context_files": sorted(context_files, key=lambda row: row["path"]),
        "data_edges": harness["data_edges"],
        "seam_checks": harness["seam_checks"],
        "doc_triggers": harness["doc_triggers"],
        "link_graph": _link_graph(root, docs, tracked_set, inbound, outward),
    }


def _governs_match(item: str, query: str, is_dir: bool) -> bool:
    prefix = item.rstrip("/")
    if is_dir:
        return prefix == query or prefix.startswith(query + "/") or query.startswith(prefix + "/")
    return prefix == query or query.startswith(prefix + "/")


def _glob_hits(glob: str, query: str, is_dir: bool, tracked: Sequence[str]) -> bool:
    if not is_dir:
        return PurePosixPath(query).full_match(glob)
    return any(
        PurePosixPath(candidate).full_match(glob)
        for candidate in tracked
        if candidate.startswith(query + "/")
    )


def _context_file(query: str, is_dir: bool, tracked_set: set[str]) -> str | None:
    current = query if is_dir else posixpath.dirname(query)
    while True:
        candidate = f"{current}/CONTEXT.md" if current else "CONTEXT.md"
        if candidate in tracked_set:
            return candidate
        if not current:
            return None
        parent = posixpath.dirname(current)
        current = "" if parent == current else parent


def describe(root: Path, query: str) -> dict[str, Any]:
    """One path (or directory) routed: layer, context, owner docs, tests, commands, inbound."""
    tracked = tracked_all(root)
    tracked_set = set(tracked)
    query = query.strip().strip("/")
    if query.startswith("./"):
        query = query[2:]
    known = bool(query) and (
        (root / query).exists()
        or query in tracked_set
        or any(one.startswith(query + "/") for one in tracked)
    )
    if not known:
        raise Unmeasurable(f"no such path: {query or '(empty)'}")
    is_dir = (root / query).is_dir() or any(one.startswith(query + "/") for one in tracked)
    docs = [path for path in tracked if path.endswith(".md")]
    governing = _governing(root, docs)
    inbound, _outward = _link_maps(root, docs, tracked_set)
    harness = _harness(root)
    context = _context_file(query, is_dir, tracked_set)
    owners = [
        {"doc": doc, "verified": row["verified"]}
        for doc, row in sorted(governing.items())
        if any(_governs_match(item, query, is_dir) for item in row["governs"])
    ]
    tests: set[str] = set()
    for edge in harness["data_edges"]:
        if _glob_hits(edge["glob"], query, is_dir, tracked):
            tests.update(edge["tests"])
    trimmed = query.rstrip("/")
    prefixes = [
        prefix
        for prefix in harness["seam_checks"]
        if trimmed == prefix.rstrip("/") or trimmed.startswith(prefix.rstrip("/") + "/")
    ]
    commands = list(harness["seam_checks"][max(prefixes, key=len)]) if prefixes else []
    triggers = [
        row
        for row in harness["doc_triggers"]
        if any(
            (
                query == p.rstrip("/")
                or query.startswith(p.rstrip("/") + "/")
                or p.rstrip("/").startswith(query + "/")
            )
            for p in row["paths"]
        )
    ]
    targets = [one for one in tracked if one.startswith(query + "/")] if is_dir else [query]
    sources = sorted({source for target in targets for source in inbound.get(target, set())})
    layer = "directory" if is_dir and not context else layer_for(query)
    return {
        "path": query,
        "kind": "dir" if is_dir else "file",
        "layer": layer,
        "role": LAYER_ROLES.get(layer, LAYER_ROLES["directory"]),
        "context_file": context,
        "context_present": context is not None,
        "governing_docs": owners,
        "unmapped": not owners,
        "tests": sorted(tests),
        "commands": commands,
        "triggers": triggers,
        "inbound": sources,
        "inbound_count": len(sources),
    }


def _short(values: Sequence[str], limit: int = 4) -> str:
    shown = ", ".join(values[:limit])
    if len(values) > limit:
        shown += f" … (+{len(values) - limit} more)"
    return shown


def format_record(record: dict[str, Any]) -> str:
    """Human output for one record, capped at `MAX_OUTPUT_BYTES` (2 KB)."""
    lines = [
        f"path: {record['path']} ({record['kind']})",
        f"layer: {record['layer']} — {record['role']}",
    ]
    if record["context_present"]:
        lines.append(f"context: {record['context_file']}")
    else:
        lines.append("context: absent — no CONTEXT.md for this path")
    if record["governing_docs"]:
        lines.append("owner doc(s):")
        for row in record["governing_docs"][:4]:
            dated = f"verified {row['verified']}" if row["verified"] else "unverified"
            lines.append(f"  {row['doc']} ({dated})")
        if len(record["governing_docs"]) > 4:
            lines.append(f"  … (+{len(record['governing_docs']) - 4} more)")
    else:
        lines.append("owner doc(s): UNMAPPED — no governs: frontmatter names this path")
    lines.append(
        f"owning tests ({len(record['tests'])}): {_short(record['tests']) or 'none declared'}"
    )
    lines.append(
        f"commands ({len(record['commands'])}): {_short(record['commands']) or 'none declared'}"
    )
    for row in record["triggers"][:3]:
        lines.append(f"doc trigger: {row['tier']} — {row['note']}")
    lines.append(
        f"inbound links ({record['inbound_count']}): {_short(record['inbound']) or 'none'}"
    )
    text = "\n".join(lines) + "\n"
    encoded = text.encode("utf-8")
    if len(encoded) <= MAX_OUTPUT_BYTES:
        return text
    return encoded[: MAX_OUTPUT_BYTES - 16].decode("utf-8", "ignore") + "\n… truncated\n"


def _document(root: Path) -> str:
    return json.dumps(index(root), indent=2, sort_keys=True) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="path -> context router and link graph.")
    parser.add_argument(
        "--root", default=str(ROOT), help="repository root (default: this checkout)"
    )
    parser.add_argument("query", nargs="?", help="path or directory to route")
    parser.add_argument("--json", action="store_true", help="print a record or the full index")
    parser.add_argument("--write", action="store_true", help="write the map JSON")
    parser.add_argument("--out", default=DEFAULT_MAP, help="map JSON path")
    parser.add_argument("--check", action="store_true", help="red when the stored map is stale")
    args = parser.parse_args(argv)
    root = Path(args.root)
    try:
        if args.write:
            target = _resolve(root, args.out)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(_document(root), encoding="utf-8")
            graph = index(root)["link_graph"]
            print(
                f"context-map: wrote {target.name} — {graph['documents']} doc(s), "
                f"{graph['orphan_docs']} orphan(s), {graph['adr_orphans']} ADR orphan(s), "
                f"{graph['adr_readme_links']} ADR index link(s)"
            )
            return 0
        if args.check:
            target = _resolve(root, args.out)
            if not target.is_file():
                raise Unmeasurable(f"no map at {target} — run --write")
            if target.read_text(encoding="utf-8") != _document(root):
                print(f"context-map: STALE — {target} differs from this tree; run --write")
                return 1
            print(f"context-map: green — {target.name} matches this tree")
            return 0
        if args.query:
            record = describe(root, args.query)
            print(
                json.dumps(record, indent=2, sort_keys=True)
                if args.json
                else format_record(record),
                end="" if not args.json else "\n",
            )
            return 0
        full = index(root)
        if args.json:
            print(json.dumps(full, indent=2, sort_keys=True))
            return 0
        graph = full["link_graph"]
        print(
            f"context-map: {graph['documents']} doc(s) · "
            f"{graph['markdown_links']} internal link(s) · "
            f"{graph['orphan_docs']} orphan(s) ({graph['orphan_bytes']} B) · "
            f"{graph['adr_orphans']} of {graph['adr_total']} ADR record(s) orphaned · "
            f"{graph['adr_readme_links']} link(s) in docs/adr/README.md · "
            f"{graph['reachable_from_entries']} reachable from AGENTS.md/docs/README.md"
        )
        return 0
    except Unmeasurable as exc:
        print(f"context-map: NOT MEASURED — {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
