"""The experiment registry.

An experiment is anything with `NAME`, `LABEL`, `CAVEAT` and `compose(scenario)`.
Registering one here is all it takes for the gallery, the checks and the CLI to
pick it up.
"""

from __future__ import annotations

from . import baseline, dispatch, shapes

EXPERIMENTS = {module.NAME: module for module in (baseline, dispatch, shapes)}

#: Layout names the renderer can draw. A treatment that is not here would render
#: as an unstyled paragraph, so the workbench refuses to run instead.
RENDERED_LAYOUTS = frozenset(
    {
        "solver-story",
        "feature-pair",
        "type-led",
        "quiet-measure",
        "dense-columns",
        "support-brief",
    }
)
