"""Fetch missing plan pictures into the warmed cache before a page is drawn.

The cache is keyed by the sha256 of the plan's address and holds `<id>.<ext>` files, exactly the
layout `pictures.mjs` serves. This module fills an address that is not there yet with one bounded
HTTP(S) GET, whitelisted by content type and size, written atomically; an address already in the
cache is never requested again. Failures are one named cause per distinct URL, never a silent
placeholder. No URL is printed or logged, only its hash.
"""

from __future__ import annotations

import hashlib
import http.client
import ipaddress
import os
import socket
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_TIMEOUT = 15.0
DEFAULT_ATTEMPTS = 2
DEFAULT_MAX_BYTES = 32 * 1024 * 1024
DEFAULT_MAX_ITEMS = 600
DEFAULT_CONCURRENCY = 4
TRANSIENT = frozenset({"timeout", "reset", "refused", "fetch-failed", "dns"})
IMAGE_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/avif": "avif",
    "image/svg+xml": "svg",
}


class _Refusal(Exception):
    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


@dataclass(frozen=True)
class FetchFailure:
    id: str
    cause: str


@dataclass(frozen=True)
class FetchReport:
    urls: int
    fetched: int
    reused: int
    failures: tuple[FetchFailure, ...]
    added_bytes: int = 0

    @property
    def unavailable(self) -> int:
        return len(self.failures)

    def counts(self) -> dict[str, int]:
        found: dict[str, int] = {}
        for failure in self.failures:
            found[failure.cause] = found.get(failure.cause, 0) + 1
        return found


def _walk(value: Any) -> Iterable[Any]:
    if isinstance(value, Mapping):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list | tuple):
        for child in value:
            yield from _walk(child)


def _plans(bundle: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    frames = bundle.get("frames")
    if isinstance(frames, list):
        for frame in frames:
            plan = (frame or {}).get("plan") if isinstance(frame, Mapping) else None
            if isinstance(plan, Mapping):
                yield plan
    elif isinstance(bundle.get("pages"), list):
        yield bundle


def _remote_src(src: Any) -> bool:
    return isinstance(src, str) and bool(src) and not src.startswith(("data:", "/"))


def picture_urls(bundle_or_plan: Mapping[str, Any]) -> tuple[str, ...]:
    found: dict[str, None] = {}
    for plan in _plans(bundle_or_plan):
        for item in _walk(plan.get("pages") or []):
            src = item.get("src")
            if _remote_src(src):
                found.setdefault(src, None)
    return tuple(sorted(found))


def picture_names(bundle: Mapping[str, Any]) -> dict[str, str]:
    names: dict[str, str] = {}
    for plan in _plans(bundle):
        for page in plan.get("pages") or []:
            if not isinstance(page, Mapping):
                continue
            for part in _walk(page.get("primitives") or []):
                src = part.get("src")
                if not _remote_src(src):
                    continue
                name = part.get("alt") or part.get("picture_item_id") or part.get("item_id") or ""
                names.setdefault(hashlib.sha256(src.encode()).hexdigest()[:16], name)
    return names


def validate_url(url: str, *, allow_loopback: bool = False) -> str | None:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return "invalid-url"
    if parsed.scheme not in ("http", "https"):
        return "scheme"
    if parsed.username or parsed.password:
        return "credentials"
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        return "invalid-url"
    decoded = urllib.parse.unquote(parsed.path)
    if "\\" in decoded or "\x00" in decoded:
        return "path-traversal"
    if any(segment in (".", "..") for segment in decoded.split("/")):
        return "path-traversal"
    if not allow_loopback:
        if host == "localhost" or host.endswith(".localhost"):
            return "loopback"
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (address.is_loopback or address.is_unspecified):
            return "loopback"
    return None


def _stored_file(cache: Path, digest: str) -> Path | None:
    if not cache.is_dir():
        return None
    for entry in sorted(cache.iterdir()):
        if entry.name.startswith(f"{digest}.") and not entry.is_symlink() and entry.is_file():
            return entry
    return None


def _write_atomically(cache: Path, name: str, data: bytes) -> None:
    target = cache / name
    if target.parent.resolve() != cache.resolve():
        raise _Refusal("path-traversal")
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=cache, prefix=f".{name}.", suffix=".part", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow_loopback: bool) -> None:
        self.allow_loopback = allow_loopback

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        target = urllib.parse.urljoin(req.full_url, newurl)
        bad = validate_url(target, allow_loopback=self.allow_loopback)
        if bad is not None:
            raise _Refusal(bad)
        return super().redirect_request(req, fp, code, msg, headers, target)


def _opener(allow_loopback: bool, proxy: str | None) -> urllib.request.OpenerDirector:
    proxies = {"http": proxy, "https": proxy} if proxy else {}
    return urllib.request.build_opener(
        urllib.request.ProxyHandler(proxies), _SafeRedirect(allow_loopback)
    )


def _cause(error: BaseException) -> str:
    if isinstance(error, _Refusal):
        return error.cause
    if isinstance(error, urllib.error.HTTPError):
        return f"http-{error.code}"
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    if isinstance(reason, TimeoutError | socket.timeout):
        return "timeout"
    if isinstance(reason, ConnectionRefusedError):
        return "refused"
    if isinstance(reason, socket.gaierror):
        return "dns"
    if isinstance(reason, ConnectionResetError):
        return "reset"
    if isinstance(reason, OSError) and reason.errno in (111,):
        return "refused"
    return "fetch-failed"


def _fetch_once(
    url: str, opener: urllib.request.OpenerDirector, *, timeout: float, max_bytes: int
) -> tuple[bytes, str]:
    request = urllib.request.Request(  # noqa: S310
        url,
        method="GET",
        headers={"Accept": "image/*", "User-Agent": "thedailytea-picture-fetch/1"},
    )
    with opener.open(request, timeout=timeout) as response:
        status = int(getattr(response, "status", 200))
        if not 200 <= status < 300:
            raise _Refusal(f"http-{status}")
        header = response.headers.get("Content-Type", "")
        content_type = header.split(";", 1)[0].strip().lower()
        extension = IMAGE_TYPES.get(content_type)
        if extension is None:
            raise _Refusal("content-type")
        length = response.headers.get("Content-Length")
        if length is not None:
            try:
                stated = int(length)
            except ValueError:
                stated = 0
            if stated > max_bytes:
                raise _Refusal("too-large")
        body = bytearray()
        while True:
            chunk = response.read(min(65536, max_bytes + 1 - len(body)))
            if not chunk:
                break
            body.extend(chunk)
            if len(body) > max_bytes:
                raise _Refusal("too-large")
        if not body:
            raise _Refusal("empty")
        return bytes(body), extension


def _retryable(cause: str) -> bool:
    return cause in TRANSIENT or cause.startswith("http-5")


def _download(
    url: str,
    *,
    timeout: float,
    attempts: int,
    max_bytes: int,
    allow_loopback: bool,
    proxy: str | None,
    opener: urllib.request.OpenerDirector,
) -> tuple[bytes | None, str | None, str | None]:
    stated = "fetch-failed"
    for attempt in range(max(1, attempts)):
        try:
            data, extension = _fetch_once(url, opener, timeout=timeout, max_bytes=max_bytes)
            return data, extension, None
        except (urllib.error.URLError, OSError, http.client.HTTPException, _Refusal) as error:
            stated = _cause(error)
            if not _retryable(stated) or attempt + 1 >= max(1, attempts):
                break
    return None, None, stated


def fetch_missing(
    urls: Iterable[str],
    cache: Path,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    attempts: int = DEFAULT_ATTEMPTS,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_items: int = DEFAULT_MAX_ITEMS,
    concurrency: int = DEFAULT_CONCURRENCY,
    allow_loopback: bool = False,
    proxy: str | None = None,
) -> FetchReport:
    unique = list(dict.fromkeys(urls))
    cache = Path(cache)
    if cache.exists() and not cache.is_dir():
        raise ValueError(f"picture cache is not a directory: {cache}")
    failures: list[tuple[int, FetchFailure]] = []
    pending: list[tuple[int, str, str]] = []
    reused = 0
    seen_urls: set[str] = set()
    for index, url in enumerate(unique):
        bad = validate_url(url, allow_loopback=allow_loopback)
        digest = hashlib.sha256(url.encode()).hexdigest()
        if bad is not None:
            failures.append((index, FetchFailure(digest[:16], bad)))
            continue
        if _stored_file(cache, digest) is not None:
            reused += 1
            continue
        if len(pending) >= max_items and url not in seen_urls:
            failures.append((index, FetchFailure(digest[:16], "budget")))
            continue
        seen_urls.add(url)
        pending.append((index, url, digest))
    fetched = 0
    added_bytes = 0
    if pending:
        cache.mkdir(parents=True, exist_ok=True)
        opener = _opener(allow_loopback, proxy)

        def work(
            item: tuple[int, str, str],
        ) -> tuple[int, str, str, bytes | None, str | None, str | None]:
            index, url, digest = item
            data, extension, cause = _download(
                url,
                timeout=timeout,
                attempts=attempts,
                max_bytes=max_bytes,
                allow_loopback=allow_loopback,
                proxy=proxy,
                opener=opener,
            )
            if cause is not None or data is None or extension is None:
                return index, url, digest, None, None, cause or "fetch-failed"
            _write_atomically(cache, f"{digest}.{extension}", data)
            return index, url, digest, data, extension, None

        with ThreadPoolExecutor(max_workers=max(1, min(concurrency, len(pending)))) as pool:
            results = list(pool.map(work, pending))
        for index, _url, digest, data, _extension, cause in results:
            if cause is not None or data is None:
                failures.append((index, FetchFailure(digest[:16], cause or "fetch-failed")))
            else:
                fetched += 1
                added_bytes += len(data)
    failures.sort(key=lambda one: one[0])
    return FetchReport(
        urls=len(unique),
        fetched=fetched,
        reused=reused,
        failures=tuple(failure for _index, failure in failures),
        added_bytes=added_bytes,
    )


def prefetch_pictures(
    bundle_or_urls: Mapping[str, Any] | Sequence[str], cache: Path, **kwargs: Any
) -> FetchReport:
    urls = (
        picture_urls(bundle_or_urls)
        if isinstance(bundle_or_urls, Mapping)
        else tuple(bundle_or_urls)
    )
    return fetch_missing(urls, cache, **kwargs)


def report_lines(report: FetchReport, names: Mapping[str, str] | None = None) -> list[str]:
    names = names or {}
    lines = [
        f"pictures fetched {report.fetched}, reused {report.reused}, "
        f"unavailable {len(report.failures)}"
    ]
    for failure in report.failures:
        name = names.get(failure.id) or "(no name)"
        lines.append(f"        unavailable picture {name}  {failure.id}  {failure.cause}")
    return lines
