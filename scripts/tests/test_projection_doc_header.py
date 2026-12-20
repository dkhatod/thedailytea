"""The projection doc's measurement sha is a real fork commit, not a stale number.

Split from `test_projection_census.py` so the census file stays under its 700-line ceiling.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "projection-layer-design.md"


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def _git(*args: str) -> str:
    sys.path.insert(0, str(ROOT))
    from harness.core import proc  # pyrefly: ignore[missing-import]

    ran = proc.run(["git", *args], cwd=ROOT, timeout=60)
    assert ran.code == 0, f"git {' '.join(args)} failed: {ran.stderr.strip()}"
    return ran.stdout.strip()


def test_the_header_names_the_sha_the_numbers_were_measured_at() -> None:
    text = _doc()
    header = re.search(r"^Measured at `([0-9a-f]{7,40})`", text, re.M)
    assert header, "the doc header must name the sha the numbers were measured at"
    sha = header.group(1)
    assert _git("cat-file", "-t", sha) == "commit", f"header sha {sha} is not a commit here"
    lane = "lane/projection-design"
    branch = lane if _git("branch", "--list", lane) else "HEAD"
    tip = _git("rev-parse", "--verify", f"{branch}^{{commit}}")
    base = _git("merge-base", branch, "origin/land/final5")
    if base == tip or branch == "HEAD":
        merges = _git("log", "--merges", "--format=%P\t%s", "origin/land/final5").splitlines()
        named = rf"(?<![A-Za-z0-9_-]){re.escape(lane)}(?![A-Za-z0-9_-])"
        p = next((q for q in map(str.split, reversed(merges)) if tip in q[:2]), None)
        p = p or next((ps.split() for ps in merges if re.search(named, ps)), None)
        base = _git("merge-base", *p[:2]) if p else None
        base = base or (_git("merge-base", sha, "HEAD") if not merges else f"no merge of {lane}")
    assert _git("rev-parse", "--verify", f"{sha}^{{commit}}") == base, f"fork {base} (header {sha})"
    assert "52c5eb8ff" not in text, "the doc still quotes the old measurement sha"
    pat = r"(?:(?:Measured|measured)\s+at|clean|(?<![A-Za-z])at)\s+`([0-9a-f]{7,40})`"
    mentions = set(re.findall(pat, text))
    assert mentions, "the doc has no measurement-sha mention besides the header"
    assert mentions == {sha}, f"measurement-sha mentions disagree with the header {sha}: {mentions}"
    assert f"rest are measured at `{sha}`" in text
    assert f"input sets at `{sha}`" in text
    assert f"wall_inputs` at `{sha}`" in text
