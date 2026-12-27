"""One adapter per plugin: what that source can state, and what it cannot.

This table is the answer to design §5.3 ("a new source fits the engine without a
change to the engine"). A new source adds one module that returns a `Draft` and
one line here; the contracts, the editor, the typesetter and the composer do not
change. Measured on the store, 20,911 versions, 15 November 2026:

- **substack** (19,670 versions) — article; `author` on all; minutes counted from
  the body; a picture on 18,241, its size in the CDN path on 16,549; no series,
  no episode, no stated runtime.
- **rss** (150) — article; `author` on all; minutes counted; a picture on 17 and
  **no size on any of them**; no series, no episode.
- **youtube** (281) — video; `author` = the channel; `video.duration_s` on 211;
  a still on 281 with its size; no series, no episode.
- **anilist** (208) — episode when the address names one, else article; **no
  maker, ever**; no stated length; the series and the episode from the address,
  the total only from exact prose; a picture on 205 with no size on any.

What no source states: a publication name (the outlet is the owner's label for
the source — the paper has printed "…, feeds"), a picture's kind (only a video
names its picture, by storing `thumbnails`), an episode's runtime, and a language
(only YouTube's `video.default_language`, absent on every stored version).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from ..adapter_types import Draft, StoredVersion
from . import all_events, anilist, music_releases, rss, substack, taizen, web_recipe, youtube
from . import capabilities as declared_capabilities
from .capabilities import Capabilities

#: An adapter: one stored version in, one source's stated facts out.
type Adapter = Callable[[StoredVersion], Draft]

#: What a source can do, declared by its own module: the engine reads these, never a name.
CAPABILITIES: Mapping[str, Capabilities] = {
    youtube.PLUGIN: youtube.CAPABILITIES,
    anilist.PLUGIN: anilist.CAPABILITIES,
}


def capabilities(plugin_id: str | None) -> Capabilities:
    """The behaviours a source declared, else the default that declares nothing."""
    return declared_capabilities.of(plugin_id, CAPABILITIES)


#: The plugin id a version carries, and the adapter that reads its payload.
ADAPTERS: Mapping[str, Adapter] = {
    substack.PLUGIN: substack.draft,
    rss.PLUGIN: rss.draft,
    youtube.PLUGIN: youtube.draft,
    anilist.PLUGIN: anilist.draft,
    taizen.PLUGIN: taizen.draft,
    all_events.PLUGIN: all_events.draft,
    web_recipe.PLUGIN: web_recipe.draft,
    music_releases.PLUGIN: music_releases.draft,
}
