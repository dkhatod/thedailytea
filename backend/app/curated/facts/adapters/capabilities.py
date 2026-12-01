"""What a source can state, told to the engine as data instead of a name.

The engine must not learn a source's name (`harness-local/agent-workflow/EXTENSIBILITY-GAPS.md`,
G6, G7, G10): a rule that reads `plugin_id == "youtube"` or `platform == "anilist"` makes every new
source an engine change. A source's adapter declares the behaviours it has here, and the engine
reads the declaration. A new source that states its own channel adds one line in its own module and
no engine line at all (`tests/test_facts_capabilities_10.py` holds that promise).

Two capabilities today, each the answer to a rule that used to name a source:

- `own_channel`: the payload's `video.channel_title` is the publisher's own name, and a channel is
  the maker, not the publication, so a title that repeats it is trimmed as a creator edit
  (`facts/build.py::_source_name`, `trim_title`).
- `group_rows`: a source with many title-only items prints as ONE keyed line on the back page, not a
  column of its titles (`flow/more_entries.py`).

A missing name is not an error: `capabilities` answers a default that declares nothing.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Capabilities:
    """The behaviours a source's adapter declares. Every one is false by default."""

    own_channel: bool = False
    group_rows: bool = False


#: What a source that declares nothing can do.
NONE = Capabilities()


def of(plugin_id: str | None, table: Mapping[str, Capabilities]) -> Capabilities:
    """The capabilities a plugin id declared, else the default that declares nothing."""
    return table.get(plugin_id or "", NONE)
