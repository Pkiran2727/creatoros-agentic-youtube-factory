from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
import ssl
from dataclasses import asdict, dataclass
from urllib.parse import quote, urlsplit, urlunsplit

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

    def _validate_public_url(self, url: str) -> tuple[str, int, list[str]]:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Only public HTTP(S) URLs are permitted")
        if parsed.username or parsed.password:
            raise ValueError("Credentials in research URLs are not permitted")
        raw_host = parsed.hostname.lower()
        host = raw_host if ":" in raw_host else raw_host.encode("idna").decode("ascii")
        if host in {"localhost", "host.docker.internal"} or host.endswith((".local", ".internal", ".localhost")):
            raise ValueError("Private/local hostnames are not permitted in research URLs")
        try:
            explicit_port = parsed.port
        except ValueError as exc:
            raise ValueError("Invalid research URL port") from exc
        if explicit_port is not None and not 1 <= explicit_port <= 65535:
            raise ValueError("Invalid research URL port")
        port = explicit_port or (443 if parsed.scheme == "https" else 80)
        try:
            addresses = list(dict.fromkeys(str(info[4][0]) for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)))
        except socket.gaierror as exc:
            raise ValueError(f"Could not resolve research host: {host}") from exc
        if not addresses:
            raise ValueError("Research host did not resolve to an address")
        for address in addresses:
            ip = ipaddress.ip_address(address)
            if not ip.is_global:
                raise ValueError("Research URL resolved to a non-public network address")
        allowed = self.settings.allowed_domains
        if allowed and not any(host == d or host.endswith("." + d) for d in allowed):
            raise ValueError(f"Domain {host} is not in RESEARCH_ALLOWED_DOMAINS")
        return host, port, addresses

    async def _read_response_body(self, reader: asyncio.StreamReader, headers: dict[str, str], max_bytes: int) -> bytes:
        transfer_encoding = headers.get("transfer-encoding", "").lower()
        if "chunked" in transfer_encoding:
            body = bytearray()
            while True:
                line = await asyncio.wait_for(reader.readline(), timeout=18)
                if len(line) > 128 or not line.endswith(b"\r\n"):
                    raise ValueError("Invalid chunked research response")
                try:
                    chunk_size = int(line.split(b";", 1)[0].strip(), 16)
                except ValueError as exc:
                    raise ValueError("Invalid chunked research response") from exc
                if chunk_size == 0:
                    # Consume bounded trailer headers through the terminating blank line.
                    for _ in range(100):
                        trailer = await asyncio.wait_for(reader.readline(), timeout=18)
                        if trailer in {b"\r\n", b"\n"}:
                            return bytes(body)
                        if len(trailer) > 8192:
                            break
                    raise ValueError("Invalid chunked research response trailers")
                if len(body) + chunk_size > max_bytes:
                    raise ValueError("Research response exceeds byte limit")
                chunk = await asyncio.wait_for(reader.readexactly(chunk_size + 2), timeout=18)
                if not chunk.endswith(b"\r\n"):
                    raise ValueError("Invalid chunk terminator")
                body.extend(chunk[:-2])
        if "content-length" in headers:
            try:
                length = int(headers["content-length"])
            except ValueError as exc:
                raise ValueError("Invalid research response content length") from exc
            if length < 0 or length > max_bytes:
                raise ValueError("Research response exceeds byte limit")
            return await asyncio.wait_for(reader.readexactly(length), timeout=18)
        body = bytearray()
        while chunk := await asyncio.wait_for(reader.read(min(65536, max_bytes + 1 - len(body))), timeout=18):
            body.extend(chunk)
            if len(body) > max_bytes:
                raise ValueError("Research response exceeds byte limit")
        return bytes(body)

    async def _fetch_pinned(self, url: str, host: str, port: int, address: str, max_bytes: int) -> tuple[bytes, str]:
        parsed = urlsplit(url)
        path = urlunsplit(("", "", quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~"), quote(parsed.query, safe="/?%:@!$&'()*+,;=-._~"), ""))
        host_header = f"[{host}]" if ":" in host else host
        if port != (443 if parsed.scheme == "https" else 80):
            host_header = f"{host_header}:{port}"
        context = ssl.create_default_context() if parsed.scheme == "https" else None
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(
                host=address,
                port=port,
                ssl=context,
                server_hostname=host if context else None,
            ),
            timeout=10,
        )
        try:
            request = (
                f"GET {path} HTTP/1.1\r\nHost: {host_header}\r\n"
                "User-Agent: CreatorFactoryResearch/0.1 (+local educational research)\r\n"
                "Accept: text/html,text/plain;q=0.9\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n"
            )
            writer.write(request.encode("ascii"))
            await asyncio.wait_for(writer.drain(), timeout=10)
            status_line = await asyncio.wait_for(reader.readline(), timeout=18)
            if len(status_line) > 8192 or not status_line.startswith(b"HTTP/"):
                raise ValueError("Invalid research HTTP status line")
            parts = status_line.decode("latin-1").strip().split(" ", 2)
            if len(parts) < 2 or not parts[1].isdigit():
                raise ValueError("Invalid research HTTP status line")
            status = int(parts[1])
            headers: dict[str, str] = {}
            header_bytes = 0
            for _ in range(100):
                line = await asyncio.wait_for(reader.readline(), timeout=18)
                header_bytes += len(line)
                if header_bytes > 65536 or not line:
                    raise ValueError("Research response headers are too large or incomplete")
                if line in {b"\r\n", b"\n"}:
                    break
                if b":" not in line:
                    raise ValueError("Invalid research response header")
                name, value = line.split(b":", 1)
                headers[name.decode("latin-1").strip().lower()] = value.decode("latin-1").strip()
            else:
                raise ValueError("Too many research response headers")
            if status < 200 or status >= 300:
                raise ValueError(f"Research source returned HTTP {status}")
            content_encoding = headers.get("content-encoding", "identity").lower()
            if content_encoding not in {"", "identity"}:
                raise ValueError("Compressed research responses are not supported")
            content_type = headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return b"", "unsupported_content_type"
            return await self._read_response_body(reader, headers, max_bytes), "fetched"
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def fetch_text(self, url: str, max_chars: int = 5000, max_bytes: int = 2_000_000) -> tuple[str, str]:
        # Connect to one of the validated IPs directly; this prevents a second DNS lookup
        # from rebinding the destination between validation and connection.
        host, port, addresses = await asyncio.to_thread(self._validate_public_url, url)
        last_error: Exception | None = None
        raw = b""
        status = "fetched"
        for address in addresses:
            try:
                raw, status = await self._fetch_pinned(url, host, port, address, max_bytes)
                break
            except (TimeoutError, OSError) as exc:
                last_error = exc
        else:
            raise ResearchUnavailable(f"Could not fetch research host {host}: {type(last_error).__name__}") from last_error
        if status != "fetched":
            return "", status
        page_text = raw.decode("utf-8", errors="replace")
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
