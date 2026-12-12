import socket
import httpx
import pytest
from defusedxml.common import DefusedXmlException

from app.config import Settings
from app.security.ssrf import (
    ResponseLimitError,
    SafeHttpClient,
    SSRFError,
    is_blocked_ip,
    validate_url_and_resolve,
)
from app.services.crawler import parse_sitemap_xml
from tests.fixtures.fixture_sites import LocalFixtureServer, TARGET_PAGES


@pytest.mark.parametrize(
    "ip_str",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.100.100.200",
        "100.64.0.1",
        "::1",
        "fe80::1",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
        "fd00:ec2::254",
    ],
)
def test_blocks_private_and_metadata_ips(ip_str: str) -> None:
    assert is_blocked_ip(ip_str) is True


def test_allows_public_ip() -> None:
    assert is_blocked_ip("93.184.216.34") is False


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/resource",
        "gopher://127.0.0.1:70/",
        "https://user:pass@example.com/",
        "https://example.com:8443/admin",
        "http://example.com:22/",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
    ],
)
def test_validate_url_rejects_unsafe_targets(bad_url: str) -> None:
    settings = Settings(test_allowlist_enabled=False)
    with pytest.raises(SSRFError):
        validate_url_and_resolve(bad_url, settings)


@pytest.mark.asyncio
async def test_redirect_to_metadata_is_blocked() -> None:
    with LocalFixtureServer(TARGET_PAGES) as srv:
        settings = Settings(
            test_allowlist_enabled=True,
            test_allowlist_hosts=[f"127.0.0.1:{srv.port}"],
        )
        client = SafeHttpClient(settings)
        with pytest.raises(SSRFError):
            await client.fetch(f"{srv.base_url}/redirect-to-metadata")


@pytest.mark.asyncio
async def test_dns_rebinding_prevention_pins_validated_ip(monkeypatch) -> None:
    settings = Settings(test_allowlist_enabled=False)
    calls = 0

    def fake_getaddrinfo(host, port, type=0):
        nonlocal calls
        calls += 1
        if calls == 1:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]
        # If a second DNS lookup were ever made, return loopback!
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)

    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(200, stream=httpx.ByteStream(b"<html><body>ok</body></html>"), headers={"Content-Type": "text/html"})

    client = SafeHttpClient(settings, transport=httpx.MockTransport(handler))
    res = await client.fetch("https://rebind.example.com/page")

    assert res.status_code == 200
    assert calls == 1
    assert captured_requests[0].url.host == "93.184.216.34"
    assert captured_requests[0].headers["host"] == "rebind.example.com"
    assert captured_requests[0].extensions.get("sni_hostname") == "rebind.example.com"


@pytest.mark.asyncio
async def test_oversized_and_gzip_bomb_responses_blocked() -> None:
    with LocalFixtureServer(TARGET_PAGES) as srv:
        settings = Settings(
            test_allowlist_enabled=True,
            test_allowlist_hosts=[f"127.0.0.1:{srv.port}"],
            crawler_max_response_bytes=5 * 1024 * 1024,
        )
        client = SafeHttpClient(settings)
        with pytest.raises(ResponseLimitError):
            await client.fetch(f"{srv.base_url}/oversized")
        with pytest.raises(ResponseLimitError):
            await client.fetch(f"{srv.base_url}/gzip-bomb")


def test_malicious_xxe_sitemap_blocked() -> None:
    xxe_xml = b"""<?xml version="1.0"?>
    <!DOCTYPE foo [
      <!ENTITY xxe SYSTEM "file:///etc/passwd">
    ]>
    <urlset><url><loc>&xxe;</loc></url></urlset>"""
    with pytest.raises(DefusedXmlException):
        parse_sitemap_xml(xxe_xml)
