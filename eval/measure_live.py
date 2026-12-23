"""Compare what the site shows as open with the sources, right now, and save the numbers to eval/live.json.

Reads the database and the official feeds; changes neither. Takes about a minute. From api/:
DATABASE_URL=...  PYTHONPATH=.  uv run python ../eval/measure_live.py
"""
import asyncio
import json
import os
import random
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psycopg
from psycopg.rows import dict_row

from rolevani.classify import is_test_posting
from rolevani.fetch import FeedError, Fetcher, new_client
from rolevani.normalise import suits_india

FEEDS_PER_SOURCE = 20
HIMALAYAS_LISTINGS = 25

SHOWN = "listings.closed_at IS NULL AND listings.same_as IS NULL AND (listings.expires_at IS NULL OR listings.expires_at > now())"
COUNTS = f"""
    SELECT feeds.source, count(*) AS openings,
        count(*) FILTER (WHERE level = 'internship') AS internships,
        count(*) FILTER (WHERE level = 'fresher') AS fresher_jobs,
        count(*) FILTER (WHERE level = 'internship' AND pay_status = 'paid') AS paid_internships
    FROM listings JOIN feeds ON feeds.id = feed_id WHERE {SHOWN} GROUP BY 1 ORDER BY 2 DESC"""  # noqa: S608
CITIES = f"""
    SELECT city, count(*) AS openings, count(*) FILTER (WHERE level = 'internship') AS internships
    FROM listing_places JOIN listings ON listings.id = listing_id WHERE {SHOWN}
    GROUP BY city, state ORDER BY 2 DESC LIMIT 15"""  # noqa: S608
NEAR_AHMEDABAD = f"""
    SELECT count(DISTINCT listings.id) AS openings, count(DISTINCT listings.id) FILTER (WHERE level = 'internship') AS internships,
        count(DISTINCT listings.id) FILTER (WHERE level = 'fresher') AS fresher_jobs
    FROM listing_places JOIN listings ON listings.id = listing_id
    WHERE {SHOWN} AND city IN ('Ahmedabad', 'Gandhinagar', 'Sanand')"""  # noqa: S608
# Only openings posted after their feed was first loaded say how long a new one takes to appear.
DELAYS = """
    WITH loaded AS (SELECT feed_id, min(first_seen_at) AS since FROM listings GROUP BY 1)
    SELECT feeds.source, count(*) AS new_openings,
        round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM first_seen_at - posted_at) / 60)::numeric) AS minutes_p50,
        round(percentile_cont(0.95) WITHIN GROUP (ORDER BY extract(epoch FROM first_seen_at - posted_at) / 60)::numeric) AS minutes_p95
    FROM listings JOIN loaded USING (feed_id) JOIN feeds ON feeds.id = feed_id
    WHERE posted_at > since AND first_seen_at > posted_at GROUP BY 1 ORDER BY 2 DESC"""
RUNS = """
    SELECT trigger, started_at, extract(epoch FROM finished_at - started_at)::int AS seconds,
        feeds_checked, feeds_failed, added, changed, closed
    FROM collector_runs WHERE finished_at IS NOT NULL ORDER BY id"""


async def check_feed(fetcher, feed, saved):
    try:
        listings, _ = await fetcher.feed(feed["source"], feed["slug"], feed["company"], None)
    except (FeedError, httpx.HTTPError, ValueError) as error:
        return feed["source"], f"{type(error).__name__}"
    now_open = {raw.external_id for raw in listings if suits_india(raw) and not is_test_posting(raw.title)}
    return feed["source"], (len(saved), len(saved - now_open), len(now_open), len(now_open - saved))


async def main():
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, options="-c default_transaction_read_only=on") as connection:
        rows = {name: connection.execute(query).fetchall() for name, query in  # type: ignore[call-overload]
                (("by_source", COUNTS), ("by_city", CITIES), ("near_ahmedabad", NEAR_AHMEDABAD), ("delay_until_shown", DELAYS), ("refresh_runs", RUNS))}
        feeds = connection.execute("SELECT id, source, slug, company FROM feeds WHERE enabled AND last_checked_at IS NOT NULL").fetchall()
        open_now = defaultdict(set)
        for row in connection.execute("SELECT feed_id, external_id FROM listings WHERE closed_at IS NULL"):
            open_now[row["feed_id"]].add(row["external_id"])
    by_source = defaultdict(list)
    for feed in feeds:
        if open_now[feed["id"]]:
            by_source[feed["source"]].append(feed)
    himalayas = [key for feed in by_source.pop("himalayas", []) for key in open_now[feed["id"]]]
    chosen = [feed for group in by_source.values() for feed in random.sample(group, min(FEEDS_PER_SOURCE, len(group)))]
    asked = random.sample(himalayas, min(HIMALAYAS_LISTINGS, len(himalayas)))
    async with new_client() as client:
        fetcher = Fetcher(client)
        checks, gone = await asyncio.gather(
            asyncio.gather(*(check_feed(fetcher, feed, open_now[feed["id"]]) for feed in chosen)),
            asyncio.gather(*(fetcher.is_gone("himalayas", key) for key in asked), return_exceptions=True))
    totals, unread = defaultdict(Counter), Counter()
    for source, found in checks:
        if isinstance(found, str):
            unread[source] += 1
            continue
        totals[source] += Counter(dict(zip(("shown", "wrongly_open", "at_source", "not_shown_yet"), found, strict=True)), feeds=1)
    answered = [answer for answer in gone if not isinstance(answer, BaseException)]
    totals["himalayas"] += Counter(shown=len(answered), wrongly_open=sum(answered))
    fields = ("feeds", "shown", "wrongly_open", "at_source", "not_shown_yet")
    everything = sum(totals.values(), Counter())
    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        **{name: found[0] if name == "near_ahmedabad" else found for name, found in rows.items()},
        "recheck": {"total": {name: everything[name] for name in fields},
                    "by_source": {source: {name: count[name] for name in fields} for source, count in totals.items()},
                    "feeds_that_did_not_answer": dict(unread) | ({"himalayas": len(gone) - len(answered)} if len(gone) > len(answered) else {})},
    }
    text = json.dumps(result, indent=1, ensure_ascii=False, default=lambda value: value.isoformat() if isinstance(value, datetime) else int(value))
    Path(__file__).with_name("live.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    asyncio.run(main())
