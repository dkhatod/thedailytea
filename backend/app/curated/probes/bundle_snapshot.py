"""The house snapshot's two boundaries: one read-only view, one copy per editor.

One full corpus compose per process: the tests and the station read the same bundles many
times. `reader()` freezes the nested documents once for callers that only look. Callers that
edit still take a `deepcopy` in `review.build_real_bundles`, so a mutation cannot corrupt a
peer (the fixture loaders hand out copies for the same reason). With the house style the
command and every reader share that one snapshot; an explicit style composes again.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import cache
from types import MappingProxyType
from typing import Any, Protocol, cast


class CachedReader(Protocol):
    """A reader over the whole snapshot, or over the days a caller names."""

    def __call__(self, names: tuple[str, ...] = ...) -> Mapping[str, Any]: ...

    def cache_clear(self) -> None: ...


def _readonly(value: Any) -> Any:
    """A read-only view of a bundle's JSON-shaped data: mappings stay, lists become tuples."""
    if isinstance(value, dict):
        return MappingProxyType({key: _readonly(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_readonly(item) for item in value)
    return value


def reader(source: Callable[..., Mapping[str, Any]]) -> CachedReader:
    """A cached read function over one process-lived snapshot source.

    `names` states the days a caller reads, so a reader that inspects one frame of one kind of
    day composes that kind of day and not the corpus (7 December 2026: the opener test composed
    all thirty captured days to read six, and the per-test timeout expired before it could).
    Every name still comes from the source, so a subset and the whole agree.
    """

    @cache
    def read(names: tuple[str, ...] = ()) -> Mapping[str, Any]:
        bundles = source(names=names) if names else source()
        return MappingProxyType({name: _readonly(bundle) for name, bundle in bundles.items()})

    return cast(CachedReader, read)
