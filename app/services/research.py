from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
from dataclasses import asdict, dataclass
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SourceRecord:
    source_id: str
    title: str
    url: str
    snippet: str
    extracted_text: str = ""
    retrieval_status: str = "snippet_only"


class ResearchUnavailable(RuntimeError):
    pass


class ResearchService:
    """Keyless SearXNG search + bounded page extraction. No silent made-up sources."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(18),
            headers={"User-Agent": "CreatorFactoryResearch/0.1 (+local educational research)"},
            follow_redirects=False,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def search(self, query: str, limit: int | None = None) -> list[SourceRecord]:
        if not self.settings.searxng_url:
            raise ResearchUnavailable(
                "No search provider configured. Start SearXNG with `docker compose up -d searxng` "
                "or supply official reference URLs in the series request."
            )
        response = await self._client.get(
            f"{self.settings.searxng_url.rstrip('/')}/search",
            params={"q": query, "format": "json", "language": "en"},
        )
        response.raise_for_status()
        raw_results = response.json().get("results", [])
        records: list[SourceRecord] = []
        seen: set[str] = set()
        for index, item in enumerate(raw_results[: limit or self.settings.search_results_per_query], start=1):
            url = item.get("url", "")
            if not url or url in seen:
                continue
            seen.add(url)
            records.append(
                SourceRecord(
                    source_id=f"S{index}",
                    title=(item.get("title") or "Untitled")[:300],
                    url=url,
                    snippet=(item.get("content") or "")[:1200],
                )
            )
        if not records:
            raise ResearchUnavailable(f"Search returned no usable results for: {query}")
        return records

    def _validate_public_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Only public HTTP(S) URLs are permitted")
        host = parsed.hostname.lower()
        if host in {"localhost", "host.docker.internal"} or host.endswith((".local", ".internal")):
            raise ValueError("Private/local hostnames are not permitted in research URLs")
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))}
        except socket.gaierror as exc:
            raise ValueError(f"Could not resolve research host: {host}") from exc
        for address in addresses:
            ip = ipaddress.ip_address(address)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise ValueError("Research URL resolved to a non-public network address")
        allowed = self.settings.allowed_domains
        if allowed and not any(host == d or host.endswith("." + d) for d in allowed):
            raise ValueError(f"Domain {host} is not in RESEARCH_ALLOWED_DOMAINS")

    async def fetch_text(self, url: str, max_chars: int = 5000, max_bytes: int = 2_000_000) -> tuple[str, str]:
        # Resolve and validate off the event loop. DNS pinning is still a production hardening item.
        await asyncio.to_thread(self._validate_public_url, url)
        async with self._client.stream("GET", url) as response:
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return "", "unsupported_content_type"
            content_length = response.headers.get("content-length")
            if content_length and int(content_length) > max_bytes:
                return "", "rejected_oversized_response"
            raw = bytearray()
            async for chunk in response.aiter_bytes():
                raw.extend(chunk)
                if len(raw) > max_bytes:
                    return "", "rejected_oversized_response"
            encoding = response.encoding or "utf-8"
            page_text = bytes(raw).decode(encoding, errors="replace")
        soup = BeautifulSoup(page_text, "html.parser")
        for node in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
            node.decompose()
        text = "\n".join(line.strip() for line in soup.get_text("\n").splitlines() if line.strip())
        return text[:max_chars], "fetched"

    async def gather(self, topic: str, episode_title: str, reference_urls: list[str] | None = None) -> list[dict]:
        records: list[SourceRecord] = []
        if reference_urls:
            for idx, url in enumerate(reference_urls, start=1):
                records.append(SourceRecord(f"U{idx}", url, url, "User-supplied reference"))
        else:
            query = f'"{episode_title}" {topic} official documentation tutorial API'
            records = await self.search(query)

        async def enrich(record: SourceRecord) -> SourceRecord:
            try:
                extracted, status = await self.fetch_text(record.url)
                record.extracted_text = extracted
                record.retrieval_status = status
            except Exception as exc:  # source failures are retained; they are not treated as proof
                logger.info("Could not fetch source %s: %s", record.url, exc)
                record.retrieval_status = f"fetch_failed: {type(exc).__name__}"
            return record

        enriched = await asyncio.gather(*(enrich(item) for item in records[: self.settings.research_fetch_pages]))
        return [asdict(record) for record in enriched]
