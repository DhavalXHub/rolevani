"""Fetch feeds, only from the official hosts in SOURCES."""
import asyncio
import ipaddress
import json
import re
import socket
from collections import defaultdict
from urllib.parse import urlsplit

import httpx

from .sources import SOURCES

MAX_BYTES = 40_000_000
MAX_REDIRECTS = 3
MAX_PAGES = 20
CONNECTIONS = {"api.smartrecruiters.com": 8, "himalayas.app": 1, "apply.workable.com": 2}
# Himalayas allows only a slow pace without a key, and does not say how long to wait after a refusal.
PAUSE_AFTER = {"himalayas.app": 1.2, "apply.workable.com": 0.3}
MAX_WAIT_SECONDS = 30
RETRY_AFTER = 5
DEFAULT_CONNECTIONS = 6
HOSTS = {
    "boards-api.greenhouse.io", "api.lever.co", "api.ashbyhq.com", "api.smartrecruiters.com", "remotive.com",
    "himalayas.app", "apply.workable.com",
}
RECRUITEE_HOST = re.compile(r"[a-z0-9-]+\.recruitee\.com")
SLUG = re.compile(r"[A-Za-z0-9._-]{1,80}")
USER_AGENT = "Rolevani/1.0 (student job search; +https://rolevani.vercel.app)"


class FeedError(Exception):
    pass


BROKEN = re.compile("[\x00\ud800-\udfff]")


def read_json(body):
    """Read a feed without the characters that the database cannot store, such as half of a cut-off emoji."""
    def tidy(value):
        if isinstance(value, str):
            return BROKEN.sub("", value)
        if isinstance(value, list):
            return [tidy(entry) for entry in value]
        if isinstance(value, dict):
            return {key: tidy(entry) for key, entry in value.items()}
        return value
    return tidy(json.loads(body))


def check_url(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or parts.port not in (None, 443) or parts.username:
        raise FeedError("address not allowed")
    if host not in HOSTS and not RECRUITEE_HOST.fullmatch(host):
        raise FeedError(f"host not allowed: {host}")
    return host


async def check_public(host):
    """Refuse names that resolve to private or local addresses."""
    try:
        found = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as error:
        raise FeedError("host not found") from error
    if not all(ipaddress.ip_address(entry[4][0]).is_global for entry in found):
        raise FeedError("host resolves to a private address")


class Fetcher:
    def __init__(self, client):
        self.client = client
        self.limits = defaultdict(lambda: asyncio.Semaphore(DEFAULT_CONNECTIONS))
        for host, count in CONNECTIONS.items():
            self.limits[host] = asyncio.Semaphore(count)
        self.checked_hosts = set()

    async def get(self, url, etag=None):
        """Read an address, trying once more when the connection itself fails."""
        try:
            return await self.read(url, etag)
        except httpx.TransportError:
            await asyncio.sleep(RETRY_AFTER)
            return await self.read(url, etag)

    async def read(self, url, etag=None):
        """Return (body, etag). The body is None when the feed has not changed."""
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if etag:
            headers["If-None-Match"] = etag
        waited = False
        for _ in range(MAX_REDIRECTS + 1):
            host = check_url(url)
            if host not in self.checked_hosts:
                await check_public(host)
                self.checked_hosts.add(host)
            limit = "recruitee" if host.endswith(".recruitee.com") else host
            async with self.limits[limit], self.client.stream("GET", url, headers=headers) as response:
                if response.status_code == 304:
                    return None, etag
                if response.has_redirect_location:
                    url = str(response.url.join(response.headers["Location"]))
                    continue
                wait = response.headers.get("Retry-After", str(MAX_WAIT_SECONDS))
                if response.status_code == 429 and not waited and wait.isdigit() and int(wait) <= MAX_WAIT_SECONDS:
                    waited = True
                    await asyncio.sleep(int(wait))
                    continue
                if response.status_code != 200:
                    raise FeedError(f"HTTP {response.status_code}")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise FeedError("feed too large")
                await asyncio.sleep(PAUSE_AFTER.get(host, 0))
                return bytes(body), response.headers.get("ETag")
        raise FeedError("too many redirects")

    async def feed(self, source_name, slug, company, etag=None):
        """Return (listings, etag), or None when the feed has not changed."""
        source = SOURCES[source_name]
        if not SLUG.fullmatch(slug):
            raise FeedError("bad feed name")
        if source.queries:
            return await self.search_feed(source, company), None
        listings = []
        for page in range(MAX_PAGES if source.page_size else 1):
            url = source.url.format(slug=slug, offset=page * (source.page_size or 0))
            body, new_etag = await self.get(url, None if source.page_size else etag)
            if body is None:
                return None
            data = read_json(body)
            found = source.read(data, company)
            listings += found
            if source.page_size and len(listings) >= data["totalFound"]:
                break
        else:
            if source.page_size:
                raise FeedError("feed has more pages than expected")
        return listings, new_etag

    async def search_feed(self, source, company):
        """Read each query in order of importance. If the source asks us to stop, keep what was read."""
        found = {}
        for query, max_pages in source.queries:
            for page in range(1, max_pages + 1):
                try:
                    body, _ = await self.get(source.url.format(query=query, page=page))
                except (FeedError, httpx.TransportError):
                    if not found:
                        raise
                    return list(found.values())
                listings = source.read(read_json(body), company)
                if not listings:
                    break
                found |= {raw.external_id: raw for raw in listings}
        return list(found.values())

    async def is_gone(self, source_name, external_id):
        """Ask a search source about one listing. Only a clear "gone" answer counts."""
        try:
            await self.get(SOURCES[source_name].single_url.format(external_id=external_id))
        except FeedError as error:
            return str(error) in {"HTTP 404", "HTTP 410"}
        except httpx.TransportError:
            return False
        return False

    async def detail(self, source_name, listing):
        body, _ = await self.get(listing.detail_url)
        SOURCES[source_name].read_detail(read_json(body), listing)


def new_client():
    # Reading a large feed can keep this program busy for seconds, which also uses up the time to connect.
    return httpx.AsyncClient(timeout=httpx.Timeout(45, connect=45), follow_redirects=False)
