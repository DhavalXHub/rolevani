"""Test candidate company names against public job feeds and keep the boards that hire in India or remotely.

Usage: python scripts/discover_boards.py config/board-candidates.txt config/boards.json [source ...]

Name one or more sources to recheck only those. A board already in the output is kept when its
feed fails temporarily, and dropped when the feed is gone or has no suitable openings.
"""
import asyncio
import json
import re
import sys
from collections import Counter
from pathlib import Path

import httpx

INDIA = re.compile(
    r"\b(india|bengaluru|bangalore|mumbai|pune|hyderabad|chennai|delhi|gurgaon|gurugram|noida|"
    r"ahmedabad|gandhinagar|vadodara|surat|kolkata|jaipur|kochi|indore|coimbatore|chandigarh)\b",
    re.IGNORECASE,
)
REMOTE = re.compile(r"\bremote\b", re.IGNORECASE)
CONNECTIONS_PER_HOST = {"recruitee": 2, "workable": 3}
DEFAULT_CONNECTIONS = 8
MAX_ATTEMPTS = 4
GONE = {"missing", "no openings in India or remote"}


def greenhouse(data):
    return [(job.get("location") or {}).get("name", "") for job in data["jobs"]]


def lever(data):
    return [f"{job['categories'].get('location', '')} {job.get('workplaceType', '')} "
            f"{'India' if job.get('country') == 'IN' else ''}" for job in data]


def ashby(data):
    return [f"{job.get('location', '')} {'remote' if job.get('isRemote') else ''}" for job in data["jobs"]]


def smartrecruiters(data):
    return ["India"] * data["totalFound"]


def workable(data):
    return [f"{job.get('city', '')} {job.get('country', '')} {'remote' if job.get('telecommuting') else ''}"
            for job in data["jobs"]]


def recruitee(data):
    return [f"{job.get('location', '')} {'remote' if job.get('remote') else ''}" for job in data["offers"]]


SOURCES = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{}/jobs", greenhouse),
    "lever": ("https://api.lever.co/v0/postings/{}?mode=json", lever),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{}", ashby),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{}/postings?country=in&limit=1", smartrecruiters),
    "workable": ("https://apply.workable.com/api/v1/widget/accounts/{}", workable),
    "recruitee": ("https://{}.recruitee.com/api/offers/", recruitee),
}


async def fetch(client, url):
    for attempt in range(MAX_ATTEMPTS):
        response = await client.get(url)
        if response.status_code != 429 or attempt == MAX_ATTEMPTS - 1:
            return response
        retry_after = response.headers.get("Retry-After", "")
        await asyncio.sleep(min(int(retry_after), 60) if retry_after.isdigit() else 5 * 2**attempt)


async def check(client, limits, source, slug):
    url, read_locations = SOURCES[source]
    async with limits[source]:
        try:
            response = await fetch(client, url.format(slug))
            if response.status_code != 200:
                return ("missing" if response.status_code == 404 else f"http {response.status_code}"), None
            locations = read_locations(response.json())
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
            return type(error).__name__, None
    india = sum(bool(INDIA.search(place)) for place in locations)
    remote = sum(bool(REMOTE.search(place)) and not INDIA.search(place) for place in locations)
    if not india and not remote:
        return "no openings in India or remote", None
    return "kept", {"source": source, "slug": slug, "india": india, "remote": remote}


async def main(candidates_path, output_path, *only):
    sources = only or tuple(SOURCES)
    output = Path(output_path)
    known = {(b["source"], b["slug"]): b for b in json.loads(output.read_text("utf-8"))} if output.exists() else {}
    slugs = sorted(set(Path(candidates_path).read_text(encoding="utf-8").split()))
    limits = {s: asyncio.Semaphore(CONNECTIONS_PER_HOST.get(s, DEFAULT_CONNECTIONS)) for s in sources}
    pairs = [(source, slug) for source in sources for slug in slugs]
    async with httpx.AsyncClient(timeout=20) as client:
        results = await asyncio.gather(*(check(client, limits, *pair) for pair in pairs))

    outcomes = {source: Counter() for source in sources}
    for pair, (outcome, board) in zip(pairs, results, strict=True):
        outcomes[pair[0]][outcome] += 1
        if board:
            known[pair] = board
        elif outcome in GONE:
            known.pop(pair, None)
    boards = [known[key] for key in sorted(known)]
    output.write_text(json.dumps(boards, indent=1) + "\n", encoding="utf-8")

    for source in sources:
        kept = [board for board in boards if board["source"] == source]
        print(f"{source}: {len(kept)} boards, {sum(b['india'] for b in kept)} openings in India, "
              f"{sum(b['remote'] for b in kept)} remote elsewhere. Checks: {dict(outcomes[source])}")
    print(f"total: {len(boards)} boards")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
