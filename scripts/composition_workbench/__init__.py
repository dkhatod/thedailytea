"""The composition workbench: a testing framework for edition layouts.

`Scenario` is the input, an *experiment* is one way to compose it, and
`ExperimentResult` is the output. Nothing in this package writes an edition, a
database row, or a reader-facing route: it composes in memory and renders local
HTML so a layout idea can be compared, measured and argued with.

Start with `run.py`.
"""
