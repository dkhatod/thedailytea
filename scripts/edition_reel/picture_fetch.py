"""Fetch missing plan pictures into the warmed cache before a page is drawn.

The cache is keyed by the sha256 of the plan's address and holds `<id>.<ext>` files, exactly the
layout `pictures.mjs` serves. This module fills an address that is not there yet with up to two
bounded HTTP(S) GET attempts, whitelisted by content type, image magic/decode and size, written
atomically; an address already in the cache is never requested again. Every URL host and redirect
target is resolved and its addresses checked against loopback/private/link-local/metadata and other
non-public ranges, and the socket re-resolves and pins one of those addresses when connecting.
Failures are one named cause per distinct URL, never a silent placeholder. No URL is printed or
logged, only its hash.
"""

from __future__ import annotations

import errno
import functools
import hashlib
import http.client
import ipaddress
import os
import socket
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from app.core.image_decode import ImageDecodeError, decode_image  # noqa: E402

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
_BLOCKED_V4 = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.0.0.0/24",
        "192.0.2.0/24",
        "192.168.0.0/16",
        "198.18.0.0/15",
        "198.51.100.0/24",
        "203.0.113.0/24",
        "224.0.0.0/4",
        "240.0.0.0/4",
        "255.255.255.255/32",
    )
)
_BLOCKED_V6 = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "::/128",
        "fc00::/7",
        "fe80::/10",
        "ff00::/8",
        "2001:db8::/32",
    )
)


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


def _numeric_label(label: str) -> bool:
    if not label:
        return False
    lower = label.lower()
    if lower.startswith("0x"):
        digits = lower[2:]
        return bool(digits) and all(one in "0123456789abcdef" for one in digits)
    return label.isascii() and label.isdigit()


def _ipv4_number(label: str) -> int | None:
    if not label:
        return None
    lower = label.lower()
    if lower.startswith("0x"):
        digits = lower[2:]
        if not digits or len(digits) > 8 or not all(one in "0123456789abcdef" for one in digits):
            return None
        return int(digits, 16)
    if len(label) > 1 and label.startswith("0"):
        if len(label) > 12 or not all(one in "01234567" for one in label[1:]):
            return None
        return int(label, 8)
    if not (label.isascii() and label.isdigit()) or len(label) > 10:
        return None
    return int(label, 10)


def _literal_ip(host: str) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address | None, bool]:
    """(address, was numeric) with IPv4 shorthand/octal/hex parsed as a URL user agent does."""
    try:
        return ipaddress.ip_address(host), True
    except ValueError:
        pass
    if ":" in host:
        return None, True
    labels = host.split(".")
    if labels and labels[-1] == "":
        labels.pop()
    if not labels or len(labels) > 4:
        return None, bool(labels) and _numeric_label(labels[-1])
    if not _numeric_label(labels[-1]):
        return None, False
    numbers: list[int] = []
    for label in labels:
        value = _ipv4_number(label)
        if value is None:
            return None, True
        numbers.append(value)
    if any(value > 255 for value in numbers[:-1]):
        return None, True
    if numbers[-1] >= 256 ** (5 - len(numbers)):
        return None, True
    packed = numbers[-1]
    for index, value in enumerate(numbers[:-1]):
        packed += value << (8 * (3 - index))
    return ipaddress.IPv4Address(packed), True


def _address_refusal(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address, allow_loopback: bool
) -> str | None:
    if isinstance(address, ipaddress.IPv6Address):
        embedded = [address.ipv4_mapped, address.sixtofour]
        if address.teredo is not None:
            embedded.extend(address.teredo)
        for one in embedded:
            if one is not None:
                refusal = _address_refusal(one, allow_loopback)
                if refusal is not None:
                    return refusal
    if address.is_loopback:
        return None if allow_loopback else "loopback"
    if str(address) in ("169.254.169.254", "fd00:ec2::254"):
        return "metadata"
    if address.is_link_local:
        return "link-local"
    if address.is_unspecified or address.is_multicast or address.is_reserved:
        return "blocked-address"
    if address.is_private or (isinstance(address, ipaddress.IPv6Address) and address.is_site_local):
        return "blocked-address"
    networks = _BLOCKED_V4 if isinstance(address, ipaddress.IPv4Address) else _BLOCKED_V6
    if any(address in network for network in networks):
        return "blocked-address"
    return None


def _address_list(
    host: str, port: int
) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, ...]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError, UnicodeError) as error:
        raise _Refusal("dns") from error
    found: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    for family, _kind, _proto, _canon, sockaddr in infos:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        raw = str(sockaddr[0]).split("%", 1)[0]
        try:
            address = ipaddress.ip_address(raw)
        except ValueError as error:
            raise _Refusal("invalid-url") from error
        if address not in found:
            found.append(address)
    if not found:
        raise _Refusal("dns")
    return tuple(found)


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
    if not host or any(ord(one) < 33 or one.isspace() for one in host):
        return "invalid-url"
    if not host.isascii():
        return "invalid-url"
    decoded = urllib.parse.unquote(parsed.path)
    if "\\" in decoded or "\x00" in decoded:
        return "path-traversal"
    if any(segment in (".", "..") for segment in decoded.split("/")):
        return "path-traversal"
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return "invalid-url"
    address, numeric = _literal_ip(host)
    if numeric:
        if address is None:
            return "invalid-url"
        return _address_refusal(address, allow_loopback)
    if host == "localhost" or host.endswith(".localhost"):
        return None if allow_loopback else "loopback"
    try:
        resolved = _address_list(host, port)
    except _Refusal as error:
        return error.cause
    for one in resolved:
        refusal = _address_refusal(one, allow_loopback)
        if refusal is not None:
            return refusal
    return None


def _sniff_image(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if (
        len(data) >= 12
        and data[4:8] == b"ftyp"
        and any(brand in data[:64] for brand in (b"avif", b"avis"))
    ):
        return "avif"
    head = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in head):
        return "svg"
    return None


def _valid_svg(data: bytes) -> bool:
    if len(data) > DEFAULT_MAX_BYTES:
        return False
    lowered = data.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        return False
    try:
        root = ET.fromstring(data)  # noqa: S314
    except Exception:
        return False
    return root.tag in ("svg", "{http://www.w3.org/2000/svg}svg")


def _valid_image(data: bytes, extension: str) -> bool:
    kind = _sniff_image(data)
    if kind is None or kind != extension:
        return False
    if kind == "svg":
        return _valid_svg(data)
    try:
        with decode_image(data) as image:
            image.verify()
    except (ImageDecodeError, ImportError):
        return False
    return True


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


def _pinned_addresses(host: str, port: int, allow_loopback: bool) -> tuple[str, ...]:
    name = host.strip("[]")
    addresses = _address_list(name, port)
    allowed: list[str] = []
    for address in addresses:
        refusal = _address_refusal(address, allow_loopback)
        if refusal is not None:
            raise _Refusal(refusal)
        allowed.append(str(address))
    return tuple(allowed)


def _connect_pinned(connection: Any) -> None:
    port = connection.port or 80
    last: OSError | None = None
    for address in _pinned_addresses(connection.host, port, connection._allow_loopback):
        try:
            connection.sock = connection._create_connection(
                (address, connection.port), connection.timeout, connection.source_address
            )
            break
        except OSError as error:
            last = error
            if connection.sock is not None:
                connection.sock.close()
                connection.sock = None
    if connection.sock is None:
        if last is not None:
            raise last
        raise _Refusal("fetch-failed")
    try:
        connection.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    except OSError as error:
        if error.errno != errno.ENOPROTOOPT:
            raise
    if connection._tunnel_host:
        connection._tunnel()


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, *args: Any, allow_loopback: bool = False, **kwargs: Any) -> None:
        super().__init__(host, *args, **kwargs)
        self._allow_loopback = allow_loopback

    def connect(self) -> None:
        _connect_pinned(self)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, *args: Any, allow_loopback: bool = False, **kwargs: Any) -> None:
        super().__init__(host, *args, **kwargs)
        self._allow_loopback = allow_loopback

    def connect(self) -> None:
        connection: Any = self
        _connect_pinned(connection)
        server_hostname = connection._tunnel_host or self.host
        self.sock = connection._context.wrap_socket(self.sock, server_hostname=server_hostname)


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, allow_loopback: bool) -> None:
        super().__init__()
        self.allow_loopback = allow_loopback

    def http_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(
            functools.partial(_PinnedHTTPConnection, allow_loopback=self.allow_loopback), req
        )


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, allow_loopback: bool) -> None:
        super().__init__()
        self.allow_loopback = allow_loopback

    def https_open(self, req: urllib.request.Request) -> Any:
        handler: Any = self
        return self.do_open(
            functools.partial(_PinnedHTTPSConnection, allow_loopback=self.allow_loopback),
            req,
            context=handler._context,
        )


def _opener(allow_loopback: bool, proxy: str | None) -> urllib.request.OpenerDirector:
    proxies = {"http": proxy, "https": proxy} if proxy else {}
    return urllib.request.build_opener(
        urllib.request.ProxyHandler(proxies),
        _SafeRedirect(allow_loopback),
        _PinnedHTTPHandler(allow_loopback),
        _PinnedHTTPSHandler(allow_loopback),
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
        data = bytes(body)
        if not _valid_image(data, extension):
            raise _Refusal("invalid-image")
        return data, extension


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
        if bad == "dns":
            # why: connect re-resolves, retries and refuses before opening a socket · page-png-picture-fetch-1-pass2
            bad = None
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
