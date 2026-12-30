from types import SimpleNamespace

import pytest

from app.services.research import ResearchService


def test_research_service_rejects_loopback_urls_before_fetch():
    service = ResearchService.__new__(ResearchService)
    with pytest.raises(ValueError, match="Private/local hostnames"):
        service._validate_public_url("http://localhost:8000/health")


def test_research_service_rejects_non_http_schemes():
    service = ResearchService.__new__(ResearchService)
    with pytest.raises(ValueError, match=r"Only public HTTP\(S\) URLs"):
        service._validate_public_url("file:///etc/passwd")


def test_research_service_pins_only_globally_routable_addresses(monkeypatch):
    service = ResearchService.__new__(ResearchService)
    service.settings = SimpleNamespace(allowed_domains=set())
    monkeypatch.setattr(
        "app.services.research.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("8.8.8.8", 443))],
    )
    host, port, addresses = service._validate_public_url("https://example.com/docs")
    assert (host, port, addresses) == ("example.com", 443, ["8.8.8.8"])


@pytest.mark.parametrize("address", ["127.0.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1"])
def test_research_service_rejects_private_dns_answers(monkeypatch, address):
    service = ResearchService.__new__(ResearchService)
    service.settings = SimpleNamespace(allowed_domains=set())
    monkeypatch.setattr(
        "app.services.research.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", (address, 443))],
    )
    with pytest.raises(ValueError, match="non-public"):
        service._validate_public_url("https://example.com/docs")


@pytest.mark.asyncio
async def test_fetch_passes_only_the_validated_address_to_connection(monkeypatch):
    service = ResearchService.__new__(ResearchService)
    service.settings = SimpleNamespace(allowed_domains=set())
    captured = []
    monkeypatch.setattr(
        "app.services.research.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("8.8.8.8", 443))],
    )

    async def inline_to_thread(function, *args, **kwargs):
        return function(*args, **kwargs)

    async def fake_fetch(url, host, port, address, max_bytes):
        captured.append((host, port, address))
        return b"<html><body>verified page</body></html>", "fetched"

    monkeypatch.setattr("app.services.research.asyncio.to_thread", inline_to_thread)
    service._fetch_pinned = fake_fetch
    text, status = await service.fetch_text("https://example.com/docs")
    assert captured == [("example.com", 443, "8.8.8.8")]
    assert text == "verified page"
    assert status == "fetched"


@pytest.mark.asyncio
async def test_pinned_https_connection_keeps_hostname_for_tls(monkeypatch):
    service = ResearchService.__new__(ResearchService)
    captured = {}

    class FakeReader:
        def __init__(self):
            self.lines = iter([b"HTTP/1.1 200 OK\r\n", b"Content-Type: text/plain\r\n", b"Content-Length: 2\r\n", b"\r\n"])

        async def readline(self):
            return next(self.lines)

        async def readexactly(self, size):
            assert size == 2
            return b"ok"

    class FakeWriter:
        def write(self, data):
            assert b"Host: example.com" in data

        async def drain(self):
            return None

        def close(self):
            return None

        async def wait_closed(self):
            return None

    async def fake_open_connection(**kwargs):
        captured.update(kwargs)
        return FakeReader(), FakeWriter()

    monkeypatch.setattr("app.services.research.asyncio.open_connection", fake_open_connection)
    body, status = await service._fetch_pinned("https://example.com/docs", "example.com", 443, "8.8.8.8", 100)
    assert body == b"ok"
    assert status == "fetched"
    assert captured["host"] == "8.8.8.8"
    assert captured["server_hostname"] == "example.com"
    assert captured["ssl"] is not None
