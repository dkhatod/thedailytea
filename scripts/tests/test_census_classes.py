"""The projection census's hand adjudication (`evidence/projection/census_classes.py`).

`census.py` imports the class map after a sys.path insert (`evidence/projection` is no
package), so the import graph cannot see the dependency; this test reads the map directly and
holds it to the criterion `census.py` states: one of the three labels per row, and a reason a
reader can weigh (the map is data, not an algorithm).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_class_map_names_only_the_criterions_classes_and_gives_each_a_reason() -> None:
    sys.path.insert(0, str(ROOT / "evidence" / "projection"))
    import census_classes  # pyrefly: ignore[missing-import]

    labels = {"view", "one-off", "different"}
    assert census_classes.CLASSES, "the class map is empty"
    bad_labels = {mod: cls for mod, (cls, _) in census_classes.CLASSES.items() if cls not in labels}
    assert not bad_labels, f"labels outside the criterion: {bad_labels}"
    no_reason = [mod for mod, (_, why) in census_classes.CLASSES.items() if not why.strip()]
    assert not no_reason, f"rows with no reason: {no_reason}"
