# ruff: noqa: E501 - the pages below are captured bytes, not code to reflow
"""Two real `make selftest` pages, captured whole, for the ops verdict reader to classify.

Not a paste of one line. The bug these guard is a bug of *position*: `selftest` prints its verdict
last, after four rows (`NOT ON THIS TREE`, three `EXCLUDED`) that cost 336 characters, so a reader
that slices `" / ".join(tail(4))[:300]` cuts the verdict *off the end* and never sees
`selftest: exit 0 — all green` at all. `tail_cut_drops_the_verdict()` below is the measurement.

Provenance: `make selftest ARGS=--allow-dirty` in a worktree of `land/final5` @ `49db40b0c`, stdout
captured separately from stderr, because that is how `ops.run` hands a page to `status_of`
(`Ran.out` then `Ran.err`). `GREEN` is the clean run of the seven instruments that tree carries.
`RED` is a run carrying one instrument whose refusal could not be triggered -- a red page is the one
the loop halts on, so it is the page worth having. Both were produced by the real registry
(`harness/selftest.toml`); the extra row was reverted after the capture and only the page kept.

What this cannot see: whether a green number is *right* (only that the page said so), or what the
page looks like on a tree with more `EXCLUDED` rows -- the shape is guarded here, the length is not.
"""

GREEN = """\
uv run python -m harness.core.selftest --allow-dirty
selftest: 7 instruments · 7 answer · 7 refuse (2 manual, reasons printed) · 5 invoked · 3.4 s · 35 registered, not judged
  capacity-report     0.2 s  answer ✓  refuse ✓  invoked: Makefile
  find                1.0 s  answer ✓  refuse ✓  invoked: manual: the first question on `make help` and the row every brief carries — a lane's first grep. The reader is the lane, in its first ten minutes
  explain             0.1 s  answer ✓  refuse ✓  invoked: manual: the page a person opens when a gate is red; `make verdict` and the briefs cite it, no recipe runs it
  claims              0.1 s  answer ✓  refuse ✓  invoked: Makefile
  reviews             0.5 s  answer ✓  refuse ✓  invoked: Makefile
  facts               0.1 s  answer ✓  refuse ✓  invoked: Makefile
  life                1.4 s  answer ✓  refuse ✓  invoked: Makefile
  NOT ON THIS TREE (2):
    census — no make target on any of 60 local branch tips
    who — **retired, not unlanded** — the row here used to be an `[[instrument]]` naming `scripts/who.py`
      and `make who`; neither is on this tree, and nothing compared the two, so `make selftest` ran a
      registry row for a script that did not exist. `git show 330aa53fd:Makefile` keeps the retirement
      note at `# --- Who owns this fact: DEMOTED to one line (audit 14 Dec)` and `scripts/who.py` has no
      blob there: the target mapped one fact across six indexes, nothing invoked it, nothing consumed it,
      and its 519-line test was maintained for a habit rather than a reader. The one line it stood for is
      `git grep -n '<fact>'` plus `make search TERM=<fact>`. This row prints as NOT ON THIS TREE so the
      absence is visible, and `validate_registry` now refuses to let a phantom come back as an instrument.
      It stays here rather than being deleted: a reader who remembers `make who` should find out why it
      cannot run, not find nothing.
  EXCLUDED (3): scripts/check_doc_*.py — scripts/check_doc_citations.py, scripts/check_doc_freshness.py, scripts/check_doc_headings.py
  EXCLUDED (2): scripts/check_sizes*.py — scripts/check_sizes.py, scripts/check_sizes_delta.py
  EXCLUDED (3): scripts/verify_*.py — scripts/verify_commit.py, scripts/verify_stages.py, scripts/verify_tally.py
  EXCLUDED (3): scripts/test*.py — scripts/test_health.py, scripts/test_value.py, scripts/tests_cmd.py
selftest: exit 0 — all green
"""

RED = """\
uv run python -m harness.core.selftest --allow-dirty
selftest: 8 instruments · 8 answer · 7 refuse (3 manual, reasons printed) · 5 invoked · 2.8 s · 35 registered, not judged
  capacity-report     0.2 s  answer ✓  refuse ✓  invoked: Makefile
  find                0.9 s  answer ✓  refuse ✓  invoked: manual: the first question on `make help` and the row every brief carries — a lane's first grep. The reader is the lane, in its first ten minutes
  explain             0.1 s  answer ✓  refuse ✓  invoked: manual: the page a person opens when a gate is red; `make verdict` and the briefs cite it, no recipe runs it
  claims              0.1 s  answer ✓  refuse ✓  invoked: Makefile
  reviews             0.5 s  answer ✓  refuse ✓  invoked: Makefile
  facts               0.1 s  answer ✓  refuse ✓  invoked: Makefile
  life                0.8 s  answer ✓  refuse ✓  invoked: Makefile
  probe               0.0 s  answer ✓  refuse ✗  invoked: manual: a row captured once for the ops verdict fixtures, then reverted; the page it produced is harness/tests/selftestfix.py  <-- refuse ✗ exit 0 when the input was meant to be refused: 1
  NOT ON THIS TREE (2):
    census — no make target on any of 60 local branch tips
    who — **retired, not unlanded** — the row here used to be an `[[instrument]]` naming `scripts/who.py`
      and `make who`; neither is on this tree, and nothing compared the two, so `make selftest` ran a
      registry row for a script that did not exist. `git show 330aa53fd:Makefile` keeps the retirement
      note at `# --- Who owns this fact: DEMOTED to one line (audit 14 Dec)` and `scripts/who.py` has no
      blob there: the target mapped one fact across six indexes, nothing invoked it, nothing consumed it,
      and its 519-line test was maintained for a habit rather than a reader. The one line it stood for is
      `git grep -n '<fact>'` plus `make search TERM=<fact>`. This row prints as NOT ON THIS TREE so the
      absence is visible, and `validate_registry` now refuses to let a phantom come back as an instrument.
      It stays here rather than being deleted: a reader who remembers `make who` should find out why it
      cannot run, not find nothing.
  EXCLUDED (3): scripts/check_doc_*.py — scripts/check_doc_citations.py, scripts/check_doc_freshness.py, scripts/check_doc_headings.py
  EXCLUDED (2): scripts/check_sizes*.py — scripts/check_sizes.py, scripts/check_sizes_delta.py
  EXCLUDED (3): scripts/verify_*.py — scripts/verify_commit.py, scripts/verify_stages.py, scripts/verify_tally.py
  EXCLUDED (3): scripts/test*.py — scripts/test_health.py, scripts/test_value.py, scripts/tests_cmd.py
selftest: exit 1 — 1 red(s)
"""


def tail_cut_drops_the_verdict() -> tuple[str, str]:
    """(the page's verdict line, the `tail(4)[:300]` a reader used to classify by).

    The second is what `status_of` sliced before this fixture existed; the caller asserts the first
    is *not* in it, which is the whole reason the line has to be read where it is printed.
    """
    rows = [row for row in GREEN.strip().splitlines() if row.strip()]
    return rows[-1], " / ".join(rows[-4:])[:300]
