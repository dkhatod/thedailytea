"""Typed transport scope for the fetch layer.

Content fetches obey robots.txt in safe mode; host-owned provider API/OAuth
directions use the exempt provider API scope but keep every other guard.
"""

from __future__ import annotations

from typing import Literal

TransportScope = Literal["content", "provider_api"]
CONTENT: TransportScope = "content"
PROVIDER_API: TransportScope = "provider_api"
