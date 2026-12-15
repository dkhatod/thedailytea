"""The doc sweeps, case by case: what a page must be caught doing, and what it must not.

Four instruments, one row in the table, because they answer one question -- *was this page read, and
was what it said true?* -- and each case names which wore the hat:

* `vocab` -- the make target a page names (`scripts/vocab.py`), with two views: `claims` (was the
  page opened at all?) and `reds` (is a dead verb enforced?);
* `citations` -- a pointer whose target is not there (`scripts/check_doc_citations.py`);
* `readcut` -- a page over the read cut with no signpost (`scripts/harness_docs.py`);
* `scrub` -- a personal path in a tracked file (`harness/bin/scrub.py`, through `env.configure`).

The two views exist because the defect that bit was *reach*: a phantom on `CONTRIBUTING.md` was not
red, but the sweep had not opened the page at all. A label of `reds: []` alone cannot tell "read it
and decided it is a report-only page" from "never opened it", so the claims view names the page.
"""

from __future__ import annotations

import sys
from pathlib import Path

from harness.scenarios.cases import Case

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from harness_docs import READ_CUT  # noqa: E402

MAKEFILE = ".PHONY: alpha beta\n\nalpha:\n\t@echo a\n\nbeta:\n\t@echo b\n"
TOOL = "scripts/tool.py"
TOOL_LINES = "VALUE = 1\nOTHER = 2\n"
PROSE = "line of prose here\n"


def _baseline() -> dict[str, str]:
    """One page per instrument's reach, all green: a target that exists, a citation that resolves,
    a page under the cut, and a README with no personal path."""
    return {
        "Makefile": MAKEFILE,
        "docs/harness/HEAD.md": "# head\n\n## section\n\ntext\n",
        "docs/page.md": f"see `{TOOL}:1`\n",
        TOOL: TOOL_LINES,
        "README.md": "run `make alpha`\n",
    }


BASELINE = _baseline()


def _vocab(
    name: str,
    mutation: str,
    files: dict[str, str],
    claim: str,
    *,
    view: str = "reds",
    contains: tuple[str, ...] = (),
) -> Case:
    """A `vocab` case; `claim` is the `page:line:target` the mutation wrote."""
    observe = {"sweep": "vocab", "view": view}
    if view == "claims":
        observe["page"] = claim.split(":")[0]
    return Case(name, mutation, files, observe, {"items": (claim,), "contains": contains})


def _clean(
    name: str, mutation: str, files: dict[str, str], sweep: str, *, contains: tuple[str, ...] = ()
) -> Case:
    """A precision case: the sweep ran and must report nothing."""
    return Case(name, mutation, files, {"sweep": sweep}, {"items": (), "contains": contains})


def _page_claim(page: str, text: str, target: str) -> tuple[dict[str, str], str]:
    """One page, one `make` claim; the item is derived from the same three facts that wrote it."""
    return {page: text}, f"{page}:1:{target}"


def _phantom_in_docs_harness() -> Case:
    target = "ghost"
    files, claim = _page_claim("docs/harness/PAGE.md", f"run `make {target}` now\n", target)
    return _vocab(
        "phantom-in-enforced-page",
        "a dead verb on a docs/harness page is a red with a nearest-target hint",
        files,
        claim,
        contains=("RED", "no such target"),
    )


def _phantom_on_root_page() -> Case:
    target = "ghost"
    page = "CONTRIBUTING.md"
    files, claim = _page_claim(page, f"run `make {target}` now\n", target)
    return _vocab(
        "phantom-on-root-page-is-read",
        "the sweep read README.md alone and missed CONTRIBUTING.md: the root page must be opened",
        files,
        claim,
        view="claims",
    )


def _root_page_is_report_only() -> Case:
    target = "ghost"
    files, _ = _page_claim("CONTRIBUTING.md", f"run `make {target}` now\n", target)
    return Case(
        "phantom-on-root-page-is-not-enforced",
        "the same page is read and classified report-only, which is a decision and not a miss",
        files,
        {"sweep": "vocab", "view": "reds"},
        {"items": (), "contains": ("1 report-only",)},
    )


def _phantom_in_docstring() -> Case:
    target = "ghost"
    page = "scripts/newtool.py"
    command = f"make {target}"
    source = f'"""\n$ {command}\n"""\n'
    line = source[: source.index(command)].count("\n") + 1
    return _vocab(
        "phantom-in-python-docstring",
        "a docstring is instruction to the next reader: `scripts/impact.py` promised a dead verb",
        {page: source},
        f"{page}:{line}:{target}",
        contains=("RED",),
    )


def _planned_phantom() -> Case:
    target = "ghost"
    files, _ = _page_claim(
        "docs/harness/PAGE.md", f"`make {target}` is planned and not built yet.\n", target
    )
    return Case(
        "planned-target-is-not-a-red",
        "an absent target admitted in the same sentence is a plan, counted and never red",
        files,
        {"sweep": "vocab", "view": "reds"},
        {"items": (), "contains": ("1 planned",)},
    )


def _struck_phantom() -> Case:
    target = "ghost"
    files, _ = _page_claim("docs/harness/PAGE.md", f"~~`make {target}`~~ was retired.\n", target)
    return _clean(
        "struck-target-is-not-a-red",
        "struck text records a removal; reading it as an instruction is the false red it prevents",
        files,
        "vocab",
        contains=("0 red(s)",),
    )


def _brief_claim() -> Case:
    target = "ghost"
    page = "briefs/old-brief.md"
    files, claim = _page_claim(page, f"run `make {target}` now\n", target)
    return _vocab(
        "brief-claim-is-read",
        "a finished lane's brief is history: the claim is counted, so the page was opened",
        files,
        claim,
        view="claims",
    )


def _brief_not_red() -> Case:
    target = "ghost"
    files, _ = _page_claim("briefs/old-brief.md", f"run `make {target}` now\n", target)
    return Case(
        "brief-claim-is-not-a-red",
        "history does not block: the red is for pages read now, and the count says report-only",
        files,
        {"sweep": "vocab", "view": "reds"},
        {"items": (), "contains": ("1 report-only",)},
    )


def _citation_past_end() -> Case:
    past = len(TOOL_LINES.splitlines()) + 5
    files = {"docs/page.md": f"see `{TOOL}:{past}`\n"}
    return Case(
        "citation-past-the-end",
        f"a range ending on line {past} of a {len(TOOL_LINES.splitlines())}-line file",
        files,
        {"sweep": "citations"},
        {"items": ("docs/page.md:1",), "contains": ("range past the file",)},
    )


def _citation_missing_file() -> Case:
    cited = "scripts/nothere.py"
    files = {"docs/page.md": f"see `{cited}:1`\n"}
    return Case(
        "citation-names-no-file",
        f"a citation of {cited}, which this tree does not have",
        files,
        {"sweep": "citations"},
        {"items": ("docs/page.md:1",), "contains": ("missing file",)},
    )


def _citation_makefile_phantom() -> Case:
    target = "ghost"
    files = {"docs/page.md": f"see `Makefile::{target}`\n"}
    return Case(
        "citation-names-no-target",
        f"`Makefile::{target}` is the citation grammar for a target, and that target is absent",
        files,
        {"sweep": "citations"},
        {"items": ("docs/page.md:1",), "contains": ("no such target",)},
    )


def _citation_valid() -> Case:
    files = {"docs/page.md": f"see `{TOOL}:2`\n"}
    return _clean(
        "citation-that-resolves-is-quiet",
        "a citation inside the file is not a finding; the sweep must not invent one",
        files,
        "citations",
    )


def _short_page_no_tldr() -> Case:
    files = {"docs/harness/HEAD.md": "# head\n\n## section\n\n" + PROSE * 10}
    return _clean(
        "read-cut-under-is-quiet",
        "a page read whole needs no signpost, and the check must not ask for one",
        files,
        "readcut",
    )


def _long_page_no_tldr() -> Case:
    repeats = READ_CUT // len(PROSE) + 1
    page = "docs/harness/HEAD.md"
    files = {page: "# head\n\n## section\n\n" + PROSE * repeats}
    return Case(
        "read-cut-over-with-no-tldr",
        f"{len(PROSE) * repeats} B with no signpost: over the {READ_CUT} B cut and nothing first",
        files,
        {"sweep": "readcut"},
        {"items": (f"{page}:1",), "contains": ("read cut", "no `**TL;DR:**`")},
    )


def _long_page_with_tldr() -> Case:
    repeats = READ_CUT // len(PROSE) + 1
    signpost = "**TL;DR:** one\ntwo\nthree\nfour\nfive\n\n"
    files = {"docs/harness/HEAD.md": "# head\n\n" + signpost + "## section\n\n" + PROSE * repeats}
    return _clean(
        "read-cut-five-line-signpost-is-enough",
        "the same length with a five-line TL;DR: still long, and correctly silent",
        files,
        "readcut",
    )


def _home_path_in_prose() -> Case:
    path = "/Users/alice/notes/x.md"
    files = {"README.md": f"the file at {path} is here\n"}
    return Case(
        "home-path-in-prose",
        f"a tracked README naming {path} is a finding before a public branch",
        files,
        {"sweep": "scrub"},
        {"items": ("README.md:1 [home path]",), "contains": ("personal identifiers",)},
    )


def _home_path_placeholder() -> Case:
    files = {"README.md": "the file at /Users/USER/notes/x.md is here\n"}
    return _clean(
        "home-path-placeholder-is-quiet",
        "`/Users/USER/` is the placeholder the docs teach; it is not somebody's home",
        files,
        "scrub",
        contains=("scrub clean",),
    )


def _home_path_in_url() -> Case:
    files = {"README.md": "see https://example.com/home/alice/x for detail\n"}
    return _clean(
        "home-path-in-a-url-is-quiet",
        "a URL path segment is not a filesystem path, and the scan exempts it by shape",
        files,
        "scrub",
        contains=("scrub clean",),
    )


CASES: tuple[Case, ...] = (
    _phantom_in_docs_harness(),
    _phantom_on_root_page(),
    _root_page_is_report_only(),
    _phantom_in_docstring(),
    _planned_phantom(),
    _struck_phantom(),
    _brief_claim(),
    _brief_not_red(),
    _citation_past_end(),
    _citation_missing_file(),
    _citation_makefile_phantom(),
    _citation_valid(),
    _short_page_no_tldr(),
    _long_page_no_tldr(),
    _long_page_with_tldr(),
    _home_path_in_prose(),
    _home_path_placeholder(),
    _home_path_in_url(),
)
