import ipaddress
import socket
import time
import zlib
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urljoin, urlparse

import httpx

from app.config import Settings

BLOCKED_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("100.100.100.200"),
    ipaddress.ip_address("fd00:ec2::254"),
}
CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")
NAT64_NETWORK = ipaddress.ip_network("64:ff9b::/96")


class SSRFError(ValueError):
    """Raised when a URL or resolved target violates SSRF policy."""


class ResponseLimitError(ValueError):
    """Raised when a response exceeds size, redirect, or content-type limits."""


@dataclass(frozen=True)
class ValidatedTarget:
    url: str
    scheme: str
    hostname: str
    port: int
    resolved_ip: str
    path_and_query: str


@dataclass(frozen=True)
class SafeFetchResult:
    final_url: str
    status_code: int
    headers: dict[str, str]
    body: bytes
    redirect_chain: list[dict[str, str | int]]
    elapsed_ms: float


def is_blocked_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str.split("%")[0])
    except ValueError:
        return True

    if isinstance(ip, ipaddress.IPv6Address) and ip in NAT64_NETWORK:
        # DNS64/NAT64 (RFC 6052) wraps IPv4 addresses in 64:ff9b::/96; validate the embedded IPv4.
        candidates = [ipaddress.IPv4Address(ip.packed[-4:])]
    else:
        candidates = [ip]
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            candidates.append(ip.ipv4_mapped)

    for addr in candidates:
        if addr in BLOCKED_METADATA_IPS:
            return True
        if (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_multicast
            or addr.is_reserved
            or addr.is_unspecified
            or not addr.is_global
        ):
            return True
        if isinstance(addr, ipaddress.IPv4Address) and addr in CGNAT_NETWORK:
            return True
    return False


def _is_test_allowlisted(hostname: str, port: int, settings: Settings) -> bool:
    if not settings.test_allowlist_enabled:
        return False
    host_lower = hostname.lower()
    host_port = f"{host_lower}:{port}"
    allowed = {h.lower() for h in settings.test_allowlist_hosts}
    return host_port in allowed or host_lower in allowed


def validate_url_and_resolve(url: str, settings: Settings) -> ValidatedTarget:
    if not url or len(url) > 2048:
        raise SSRFError("URL is empty or exceeds maximum length (2048)")

    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in {"http", "https"}:
        raise SSRFError(f"Unsupported URL scheme: {scheme!r}")

    if parsed.username is not None or parsed.password is not None:
        raise SSRFError("URLs containing credentials are not permitted")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFError("URL missing hostname")

    port = parsed.port or (443 if scheme == "https" else 80)
    allowlisted = _is_test_allowlisted(hostname, port, settings)

    if port not in {80, 443} and not allowlisted:
        raise SSRFError(f"Port {port} is not permitted (only 80 and 443 allowed)")

    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SSRFError(f"DNS resolution failed for {hostname}: {exc}") from exc

    resolved_ips: list[str] = []
    for _family, _socktype, _proto, _canonname, sockaddr in addr_info:
        ip_str = sockaddr[0]
        if not allowlisted and is_blocked_ip(ip_str):
            raise SSRFError(f"Blocked IP address resolved for {hostname}: {ip_str}")
        resolved_ips.append(ip_str)

    if not resolved_ips:
        raise SSRFError(f"No IP addresses resolved for {hostname}")

    path = parsed.path or "/"
    path_and_query = f"{path}?{parsed.query}" if parsed.query else path

    return ValidatedTarget(
        url=url,
        scheme=scheme,
        hostname=hostname,
        port=port,
        resolved_ip=resolved_ips[0],
        path_and_query=path_and_query,
    )


def _format_ip_for_url(ip_str: str) -> str:
    if ":" in ip_str and not ip_str.startswith("["):
        return f"[{ip_str}]"
    return ip_str


def _decompress_stream_limited(
    chunks: Iterable[bytes], encoding: str, max_bytes: int
) -> bytes:
    encoding = encoding.lower().strip()
    if encoding in {"", "identity"}:
        out = bytearray()
        for chunk in chunks:
            out.extend(chunk)
            if len(out) > max_bytes:
                raise ResponseLimitError(
                    f"Response body exceeded max size of {max_bytes} bytes"
                )
        return bytes(out)

    if encoding == "gzip":
        decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    elif encoding == "deflate":
        decompressor = zlib.decompressobj(zlib.MAX_WBITS)
    else:
        raise ResponseLimitError(f"Unsupported Content-Encoding: {encoding}")

    raw_total = 0
    out = bytearray()
    for chunk in chunks:
        raw_total += len(chunk)
        if raw_total > max_bytes:
            raise ResponseLimitError(
                f"Compressed response exceeded max size of {max_bytes} bytes"
            )
        decompressed = decompressor.decompress(chunk, max_bytes - len(out) + 1)
        out.extend(decompressed)
        if len(out) > max_bytes or decompressor.unconsumed_tail:
            raise ResponseLimitError(
                f"Decompressed response exceeded max size of {max_bytes} bytes"
            )
    tail = decompressor.flush(max_bytes - len(out) + 1)
    out.extend(tail)
    if len(out) > max_bytes:
        raise ResponseLimitError(
            f"Decompressed response exceeded max size of {max_bytes} bytes"
        )
    return bytes(out)


class SafeHttpClient:
    """SSRF-hardened async HTTP client with DNS pinning, redirect re-validation, and streaming size caps."""

    def __init__(
        self,
        settings: Settings,
        timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.timeout = httpx.Timeout(
            connect=5.0, read=10.0, write=5.0, pool=timeout_seconds
        )
        self._transport = transport

    async def fetch(
        self,
        url: str,
        *,
        allowed_content_types: set[str] | None = None,
        method: str = "GET",
    ) -> SafeFetchResult:
        current_url = url
        redirect_chain: list[dict[str, str | int]] = []
        max_bytes = self.settings.crawler_max_response_bytes
        start = time.monotonic()

        async with httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=False,
            transport=self._transport,
        ) as client:
            for _hop in range(self.settings.crawler_max_redirects + 1):
                target = validate_url_and_resolve(current_url, self.settings)
                ip_host = _format_ip_for_url(target.resolved_ip)
                pinned_url = f"{target.scheme}://{ip_host}:{target.port}{target.path_and_query}"

                host_header = (
                    target.hostname
                    if target.port in {80, 443}
                    else f"{target.hostname}:{target.port}"
                )
                headers = {
                    "Host": host_header,
                    "User-Agent": self.settings.crawler_user_agent,
                    "Accept-Encoding": "gzip, deflate",
                }
                extensions = (
                    {"sni_hostname": target.hostname}
                    if target.scheme == "https"
                    else {}
                )

                async with client.stream(
                    method, pinned_url, headers=headers, extensions=extensions
                ) as resp:
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("location")
                        if not location:
                            break
                        next_url = urljoin(current_url, location)
                        redirect_chain.append(
                            {
                                "from": current_url,
                                "to": next_url,
                                "status_code": resp.status_code,
                            }
                        )
                        current_url = next_url
                        if len(redirect_chain) > self.settings.crawler_max_redirects:
                            raise ResponseLimitError("Exceeded maximum redirects (5)")
                        continue

                    if allowed_content_types is not None and resp.status_code < 400:
                        ctype = (
                            resp.headers.get("content-type", "")
                            .split(";")[0]
                            .strip()
                            .lower()
                        )
                        if ctype and ctype not in allowed_content_types:
                            raise ResponseLimitError(
                                f"Disallowed content-type: {ctype}"
                            )

                    content_length = resp.headers.get("content-length")
                    if content_length and content_length.isdigit():
                        if int(content_length) > max_bytes:
                            raise ResponseLimitError(
                                f"Content-Length {content_length} exceeds {max_bytes} bytes"
                            )

                    raw_chunks: list[bytes] = []
                    raw_size = 0
                    async for chunk in resp.aiter_raw():
                        raw_size += len(chunk)
                        if raw_size > max_bytes:
                            raise ResponseLimitError(
                                f"Streamed response exceeded {max_bytes} bytes"
                            )
                        raw_chunks.append(chunk)

                    encoding = resp.headers.get("content-encoding", "identity")
                    body = _decompress_stream_limited(raw_chunks, encoding, max_bytes)
                    elapsed_ms = (time.monotonic() - start) * 1000.0
                    lower_headers = {k.lower(): v for k, v in resp.headers.items()}
                    return SafeFetchResult(
                        final_url=current_url,
                        status_code=resp.status_code,
                        headers=lower_headers,
                        body=body,
                        redirect_chain=redirect_chain,
                        elapsed_ms=round(elapsed_ms, 2),
                    )

        raise ResponseLimitError("Exceeded maximum redirects (5)")
