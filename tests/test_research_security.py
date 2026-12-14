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
