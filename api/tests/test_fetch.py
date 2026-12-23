"""The fetcher against a pretend network."""
import asyncio

import httpx
import pytest

from rolevani import collect, fetch
from rolevani.normalise import RULES_VERSION

URL = "https://api.lever.co/v0/postings/acme?mode=json"


def read(monkeypatch, answer, etag=None):
    async def public(host):
        return None

    monkeypatch.setattr(fetch, "check_public", public)
    monkeypatch.setattr(fetch, "RETRY_AFTER", 0)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
            return await fetch.Fetcher(client).get(URL, etag)
    return asyncio.run(go())


def test_a_feed_that_has_not_changed(monkeypatch):
    def answer(request):
        return httpx.Response(304 if request.headers.get("If-None-Match") == 'W/"1"' else 200, content=b"[]")
    assert read(monkeypatch, answer, 'W/"1"') == (None, 'W/"1"')
    assert read(monkeypatch, answer, 'W/"0"')[0] == b"[]"


def test_redirects_are_followed_only_to_allowed_hosts(monkeypatch):
    def to(place):
        return lambda request: httpx.Response(200, content=b"ok") if "moved" in str(request.url) else httpx.Response(302, headers={"Location": place})
    assert read(monkeypatch, to("/moved"))[0] == b"ok"
    for place in ("https://evil.test/moved", "http://api.lever.co/moved", "https://127.0.0.1/moved", "https://api.lever.co@evil.test/moved"):
        with pytest.raises(fetch.FeedError):
            read(monkeypatch, to(place))


def test_a_dropped_connection_is_tried_once_more(monkeypatch):
    calls = []

    def answer(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectTimeout("slow")
        return httpx.Response(200, content=b"[]")
    assert read(monkeypatch, answer)[0] == b"[]"

    def always_down(request):
        raise httpx.ConnectTimeout("slow")
    with pytest.raises(httpx.ConnectTimeout):
        read(monkeypatch, always_down)


def test_new_reading_rules_ignore_the_saved_version_of_a_feed():
    assert collect.usable_etag(f'{RULES_VERSION} W/"1"') == 'W/"1"'
    assert collect.usable_etag(f'{RULES_VERSION - 1} W/"1"') is None
    assert collect.usable_etag('W/"1"') is None
    assert collect.usable_etag(None) is None


def test_characters_that_cannot_be_stored_are_removed():
    assert fetch.read_json(b'{"jobs": [{"title": "Intern \\ud83d", "company": "A\\u0000cme", "id": 5}]}') == {
        "jobs": [{"title": "Intern ", "company": "Acme", "id": 5}]}
