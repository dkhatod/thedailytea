"""The harness: one package, so `import harness` can never mean the CLI script beside it.

`harness/bin/` goes on `sys.path` for the observer plugins, and `harness/bin/harness.py` is a
*module* there -- so under that path `from harness.core import proc` failed with "`harness` is not
a package" (measured 14 Dec: every `scripts/tests` file was uncollectable under `observe run`, and
`make test-visible` could never write a lake row for a `scripts/` module). PEP 420 resolves a
namespace portion only when no regular package is found anywhere on the path; this file makes
`harness` regular, so the one at the repository root wins by being a package at all.
"""
