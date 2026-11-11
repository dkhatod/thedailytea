"""The experiment registry.

An experiment is anything with `NAME`, `LABEL`, `CAVEAT` and `compose(scenario)`.
Registering one here is all it takes for the gallery, the checks and the CLI to
pick it up.
"""

from __future__ import annotations

from . import (
    baseline,
    dispatch,
    editions,
    editorial_candidates,
    measured_artist,
    production_default,
    shapes,
)

EXPERIMENTS = {
    module.NAME: module
    for module in (baseline, production_default, dispatch, shapes)
}

# The scored editions are one family of three: each is its own experiment so the
# contact sheet can put them side by side, and each replays the chooser so the
# decision is reproducible.
EXPERIMENTS.update(editions.EXPERIMENTS)
EXPERIMENTS.update(measured_artist.EXPERIMENTS)
EXPERIMENTS.update(editorial_candidates.EXPERIMENTS)

FAMILIES = {
    editions.FAMILY: sorted(editions.EXPERIMENTS),
    editorial_candidates.FAMILY: sorted(editorial_candidates.EXPERIMENTS),
}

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
