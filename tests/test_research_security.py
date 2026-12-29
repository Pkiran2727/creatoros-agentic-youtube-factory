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
