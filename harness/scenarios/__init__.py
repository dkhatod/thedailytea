"""A labelled, adversarial corpus: the instrument's judgement as a number.

Every instrument in this harness was tested against the inputs a lane happened to think of, and
three of them answered wrongly for hours: `impact` attributed 0 of 15 real commits and nobody knew
the rate, a spawn counter counted `subprocess.CompletedProcess` -- a result -- as a spawn, and a doc
sweep never opened the repository root's pages. `scripts/sabotage.py` proves a *guard* can fail;
this package proves an *instrument* is right often enough to be believed.

The shape, and why each half exists:

* **one generator** (`generate`) builds a temp tree per case -- a git repo for `impact`, a page tree
  for the doc sweeps, a file for the counter -- from a small known-good baseline, then applies one
  mutation to it. The mutation returns its own label, so the expected answer is derived from what
  was written and never typed beside it.
* **a labels file per instrument** (`labels/<instrument>.jsonl`): the rows the run judges. Written
  before the judgement, readable on its own, one line per case.
* **one runner** (`run`): prints `instrument · cases · recall · precision · fallback-correct`, exits
  non-zero when an instrument falls below its declared floor (`Floor` in `run.py`, with the reason
  for the number).

The corpus is a *floor*, not a ceiling: it names the cases tonight actually bit on (conftest, a
deletion, a dynamic import, a module loaded by path, an unimported module, a consumer past the
depth cap, a planted phantom target, a citation past the end of a file, a home path in prose, a
page over the read cut, and the `Popen`/`CompletedProcess` pair). A mutation not in here has not
been measured, and the runner says so on its last line (`N cases`) rather than implying coverage.
"""
