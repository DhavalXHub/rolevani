"""Check job feeds that are due, save what changed, merge repeats and close what was removed.

Usage: python -m rolevani.collect [--all]
"""
import argparse
import asyncio
import json
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path
from zlib import crc32

import httpx
import psycopg
from psycopg.rows import dict_row

from .classify import is_test_posting
from .fetch import FeedError, Fetcher, new_client
from .normalise import RULES_VERSION, content_hash, normalise, suits_india
from .sources import SOURCES

BOARDS_FILE = Path(__file__).parents[2] / "config" / "boards.json"
SEARCH_FEEDS = [
    {"source": "remotive", "slug": "all", "company": "Remotive"},
    {"source": "himalayas", "slug": "india", "company": "Himalayas"},
]
CLAIM_FOR = "10 minutes"
IS_FREE = "(claimed_until IS NULL OR claimed_until < now())"
MAX_FAILURES = 12
# Sources that need one request per listing are loaded in parts, so an interrupted run keeps its progress.
MAX_DETAILS = 250
MAX_RECHECKS = 40
AGGREGATORS = [name for name, source in SOURCES.items() if source.is_aggregator]
BATCH = 40
KEEP_CLOSED_DAYS = 30
LIVE_FEEDS = 5
LIVE_STALE_MINUTES = 10
LIVE_SECONDS = 12
COLUMNS = (
    "external_id", "company", "title", "description", "listing_url", "apply_url", "apply_email", "level", "topics",
    "location_text", "cities", "in_india", "workplace", "pay_status", "pay_min", "pay_max", "pay_period",
    "pay_quote", "duration_months", "start_at", "graduation_years", "warnings", "posted_at", "deadline_at", "expires_at", "content_hash", "feed_id",
)
SAVE = f"""
    INSERT INTO listings ({", ".join(COLUMNS)}) VALUES ({", ".join(f"%({name})s" for name in COLUMNS)})
    ON CONFLICT (feed_id, external_id) DO UPDATE SET
        {", ".join(f"{name} = EXCLUDED.{name}" for name in COLUMNS if name not in ("external_id", "feed_id"))},
        updated_at = now(), closed_at = NULL
    RETURNING id
"""  # noqa: S608  the column names are the constants above

FIND_REPEATS = """
    WITH pairs AS (
        SELECT DISTINCT ON (repeat.id) repeat.id, original.id AS original_id
        FROM listings repeat
        JOIN feeds repeat_feed ON repeat_feed.id = repeat.feed_id
        JOIN listings original ON lower(original.company) = lower(repeat.company)
            AND lower(original.title) = lower(repeat.title) AND original.id <> repeat.id
        JOIN feeds original_feed ON original_feed.id = original.feed_id
        WHERE (repeat.id = ANY(%(ids)s) OR original.id = ANY(%(ids)s))
            AND repeat.closed_at IS NULL AND original.closed_at IS NULL
            AND coalesce(least(original.deadline_at, original.expires_at) > now(), true)
            AND repeat.same_as IS NULL AND original.same_as IS NULL
            AND (original_feed.source = ANY(%(aggregators)s), original.id)
                < (repeat_feed.source = ANY(%(aggregators)s), repeat.id)
            AND (original.apply_url = repeat.apply_url
                OR (original.cities = repeat.cities
                    AND (original.cities <> '{}' OR lower(original.location_text) = lower(repeat.location_text))
                    -- Shops post the same text for each branch, such as "our store in Wakad Pune".
                    AND lower(substring(original.description FROM '[Ss]tores? in ([^.\n]{1,60})'))
                        IS NOT DISTINCT FROM lower(substring(repeat.description FROM '[Ss]tores? in ([^.\n]{1,60})'))
                    AND original.workplace IS NOT DISTINCT FROM repeat.workplace
                    AND length(original.description) > 200
                    AND similarity(left(original.description, 6000), left(repeat.description, 6000)) >= 0.9))
        ORDER BY repeat.id, original_feed.source = ANY(%(aggregators)s), original.id
    )
    UPDATE listings SET same_as = pairs.original_id FROM pairs WHERE listings.id = pairs.id
"""


def seed_feeds(connection, boards):
    with connection.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO feeds (source, slug, company, check_every) VALUES (%s, %s, %s, make_interval(mins => %s))
               ON CONFLICT (source, slug) DO UPDATE SET company = EXCLUDED.company
               WHERE feeds.company IS DISTINCT FROM EXCLUDED.company""",
            [(b["source"], b["slug"], b.get("company") or b["slug"].replace("-", " ").title(),
              SOURCES[b["source"]].minutes_between_checks) for b in boards],
        )
    connection.commit()


def claim_feeds(connection, limit, feed_ids=None, stale_minutes=None):
    """Take feeds that are due, so that two runs never check the same feed at once."""
    due = "next_check_at <= now()"
    if feed_ids is not None:
        due = "id = ANY(%(ids)s) AND NOT source = ANY(%(aggregators)s) AND failures = 0 AND " \
              "(last_checked_at IS NULL OR last_checked_at < now() - make_interval(mins => %(stale)s))"
    feeds = connection.execute(
        f"""UPDATE feeds SET claimed_until = now() + interval '{CLAIM_FOR}'
            WHERE id IN (SELECT id FROM feeds WHERE enabled AND {IS_FREE} AND {due}
                         ORDER BY next_check_at LIMIT %(limit)s FOR UPDATE SKIP LOCKED)
            RETURNING *""",  # noqa: S608  only constants are inserted
        {"ids": feed_ids, "stale": stale_minutes, "limit": limit, "aggregators": AGGREGATORS},
    ).fetchall()
    connection.commit()
    return feeds


def usable_etag(saved):
    """A feed that has not changed must still be read again after our own reading rules change."""
    version, _, etag = (saved or "").partition(" ")
    return etag if version == str(RULES_VERSION) else None


async def read_feed(fetcher, feed, known):
    """Fetch one feed and prepare its changed rows. `known` maps external ids to (hash, is_closed)."""
    result = await fetcher.feed(feed["source"], feed["slug"], feed["company"], usable_etag(feed["etag"]))
    if result is None:
        return {"unchanged": True}
    listings, etag = result
    wanted = {raw.external_id: raw for raw in listings if suits_india(raw) and not is_test_posting(raw.title)}
    changed = []
    for raw in wanted.values():
        # The list of such a source leaves out the text, so each listing is read again once a week, a seventh each day.
        week = f"-{(int(time.time() // 86_400) + crc32(raw.external_id.encode())) // 7}" if raw.detail_url else ""
        digest = content_hash(raw) + week
        if known.get(raw.external_id) != (digest, False):
            changed.append((raw, digest))
    is_long = sum(bool(raw.detail_url) for raw, _ in changed) > MAX_DETAILS
    if is_long:
        changed = changed[:MAX_DETAILS]
    details = [fetcher.detail(feed["source"], raw) for raw, _ in changed if raw.detail_url]
    problems = [error for error in await asyncio.gather(*details, return_exceptions=True) if error]
    if is_long and len(problems) == len(details):
        # Asking again at once would repeat the same requests for ever.
        raise FeedError(f"no listing could be opened: {problems[0]}")
    rows = []
    for raw, digest in changed:
        if raw.detail_url and not raw.description:
            continue
        row, cities = normalise(raw)
        rows.append(({**row, "content_hash": digest, "feed_id": feed["id"]}, cities))
    removed = [key for key, (_, closed) in known.items() if not closed and key not in wanted]
    if SOURCES[feed["source"]].single_url:
        asked = random.sample(removed, min(MAX_RECHECKS, len(removed)))
        gone = await asyncio.gather(*(fetcher.is_gone(feed["source"], key) for key in asked))
        removed = [key for key, is_gone in zip(asked, gone, strict=True) if is_gone]
    return {"rows": rows, "removed": removed, "etag": None if problems or not etag else f"{RULES_VERSION} {etag}", "total": len(listings),
            "new": sum(row["external_id"] not in known for row, _ in rows), "problems": len(problems),
            "unfinished": is_long}


def save_feed(connection, feed, result):
    """Store one feed's changes in a single transaction and return the ids that were touched."""
    touched = []
    with connection.transaction(), connection.cursor() as cursor:
        rows = result.get("rows", [])
        for start in range(0, len(rows), BATCH):
            batch = rows[start:start + BATCH]
            cursor.executemany(SAVE, [row for row, _ in batch], returning=True)
            ids = []
            while True:
                ids.append(cursor.fetchone()["id"])
                if not cursor.nextset():
                    break
            cursor.execute("DELETE FROM listing_places WHERE listing_id = ANY(%s)", (ids,))
            cursor.executemany(
                "INSERT INTO listing_places (listing_id, city, state, lat, lon) VALUES (%s, %s, %s, %s, %s)",
                [(listing_id, city.name, city.state, city.lat, city.lon)
                 for listing_id, (_, cities) in zip(ids, batch, strict=True) for city in cities],
            )
            touched += ids
        if result.get("removed"):
            cursor.execute(
                "UPDATE listings SET closed_at = now() WHERE feed_id = %s AND external_id = ANY(%s) RETURNING id",
                (feed["id"], result["removed"]),
            )
            touched += [row["id"] for row in cursor.fetchall()]
        changed = bool(touched)
        # Busy feeds are checked more often, quiet ones less often, up to every six hours.
        cursor.execute(
            """UPDATE feeds SET last_checked_at = now(), claimed_until = NULL, failures = 0, last_error = NULL, etag = %(etag)s,
                   last_changed_at = CASE WHEN %(changed)s THEN now() ELSE last_changed_at END,
                   check_every = CASE WHEN source = ANY(%(aggregators)s) THEN check_every
                       WHEN %(changed)s THEN greatest(check_every / 2, interval '30 minutes')
                       ELSE least(check_every * 1.5, interval '6 hours') END,
                   next_check_at = CASE WHEN %(unfinished)s THEN now() ELSE now() + check_every - interval '2 minutes' END
               WHERE id = %(id)s""",
            {"etag": feed["etag"] if result.get("unchanged") else result["etag"], "changed": changed, "id": feed["id"],
             "unfinished": result.get("unfinished", False), "aggregators": AGGREGATORS},
        )
    return touched


def close_feed(connection, feed_id):
    """Nobody checks a feed that is switched off, so its openings can no longer be called open."""
    connection.execute("UPDATE listings SET closed_at = now() WHERE feed_id = %s AND closed_at IS NULL", (feed_id,))
    connection.execute("UPDATE feeds SET etag = NULL WHERE id = %s", (feed_id,))


def record_failure(connection, feed, error):
    row = connection.execute(
        """UPDATE feeds SET claimed_until = NULL, failures = failures + 1, last_error = %s, enabled = failures + 1 < %s,
               next_check_at = now() + least(interval '30 minutes' * power(2, failures), interval '1 day')
           WHERE id = %s RETURNING enabled""",
        (str(error)[:200] or type(error).__name__, MAX_FAILURES, feed["id"]),
    ).fetchone()
    if not row["enabled"]:
        close_feed(connection, feed["id"])
    connection.commit()


def merge_repeats(connection, touched):
    if not touched:
        return 0
    with connection.transaction():
        freed = connection.execute(
            "UPDATE listings SET same_as = NULL WHERE same_as IS NOT NULL AND (id = ANY(%(ids)s) OR same_as = ANY(%(ids)s)) RETURNING id",
            {"ids": touched},
        ).fetchall()
        ids = list({*touched, *(row["id"] for row in freed)})
        merged = connection.execute(FIND_REPEATS, {"ids": ids, "aggregators": AGGREGATORS}).rowcount
        connection.execute(
            """UPDATE listings child SET same_as = parent.same_as FROM listings parent
               WHERE child.same_as = parent.id AND parent.same_as IS NOT NULL"""
        )
    return merged


def free_from_expired(connection):
    """An original that has expired is hidden, so a copy that is still open must be shown by itself."""
    connection.execute(
        """UPDATE listings SET same_as = NULL FROM listings original
           WHERE listings.same_as = original.id AND least(original.deadline_at, original.expires_at) <= now()"""
    )


def saved_versions(connection, feeds):
    """For each feed, map its saved listings to (hash, is closed)."""
    known = {feed["id"]: {} for feed in feeds}
    for row in connection.execute(
        "SELECT feed_id, external_id, content_hash, closed_at IS NOT NULL AS closed FROM listings WHERE feed_id = ANY(%s)",
        (list(known),),
    ):
        known[row["feed_id"]][row["external_id"]] = (row["content_hash"], row["closed"])
    connection.commit()
    return known


async def try_feed(fetcher, feed, known):
    try:
        return feed, await read_feed(fetcher, feed, known[feed["id"]])
    except (FeedError, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        return feed, error


def store(connection, feed, result, counts):
    """Save what one feed gave, add it to the counts and return the ids that were touched."""
    counts["checked"] += 1
    touched = []
    if not isinstance(result, Exception):
        try:
            touched = save_feed(connection, feed, result)
        except (psycopg.DataError, psycopg.IntegrityError, ValueError) as error:
            # One listing that cannot be stored must not stop the other feeds.
            result = error
    if isinstance(result, Exception):
        record_failure(connection, feed, result)
        counts["failed"] += 1
        print(f"{feed['source']}/{feed['slug']} failed: {type(result).__name__} {str(result)[:120]}", file=sys.stderr)
        return []
    counts["unchanged"] += bool(result.get("unchanged"))
    counts["added"] += result.get("new", 0)
    counts["changed"] += len(result.get("rows", [])) - result.get("new", 0)
    counts["closed"] += len(result.get("removed", []))
    counts["unfinished"] += result.get("unfinished", False)
    return touched


async def check_feeds(connection, feeds, fetcher=None):
    """Check the claimed feeds and return counts of what happened."""
    counts, touched = Counter(), []
    known = saved_versions(connection, feeds)
    async with new_client() as client:
        fetcher = fetcher or Fetcher(client)
        for next_done in asyncio.as_completed([try_feed(fetcher, feed, known) for feed in feeds]):
            touched += store(connection, *await next_done, counts)
    return counts, touched


def clean_up(connection):
    """Delete what we promise not to keep. See web/app/privacy/page.tsx."""
    with connection.transaction():
        connection.execute("DELETE FROM usage_counts WHERE window_start < now() - interval '2 days'")
        connection.execute("""DELETE FROM "user" WHERE last_seen_at < now() - interval '12 months'""")
        connection.execute("""DELETE FROM session WHERE "expiresAt" < now()""")
        connection.execute("""DELETE FROM verification WHERE "expiresAt" < now()""")
        connection.execute(
            """DELETE FROM listings WHERE closed_at < now() - make_interval(days => %s)
               AND NOT EXISTS (SELECT 1 FROM applications WHERE applications.listing_id = listings.id)""", (KEEP_CLOSED_DAYS,))


async def live_check(connect, choose_feeds, fetcher=None):
    """Recheck a few feeds while someone waits. A slow source is left for the background refresh.

    `connect` opens a database connection and `choose_feeds` names the feeds. No connection is held while
    waiting for a source, because a few waiting visitors would otherwise use up the whole pool.
    """
    with connect() as connection:
        feeds = claim_feeds(connection, LIVE_FEEDS, choose_feeds(connection), LIVE_STALE_MINUTES)
        known = saved_versions(connection, feeds)
    if not feeds:
        return {"checked": 0, "failed": 0, "slow": 0}
    async with new_client() as client:
        fetcher = fetcher or Fetcher(client)
        tasks = [asyncio.create_task(try_feed(fetcher, feed, known)) for feed in feeds]
        done, slow = await asyncio.wait(tasks, timeout=LIVE_SECONDS)
        for task in slow:
            task.cancel()
        await asyncio.gather(*slow, return_exceptions=True)
    counts, touched = Counter(), []
    if done:
        with connect() as connection:
            for task in done:
                touched += store(connection, *task.result(), counts)
            merge_repeats(connection, touched)
    return {"checked": counts["checked"], "failed": counts["failed"], "slow": len(slow)}


async def run(url, trigger, limit, everything=False):
    started = time.monotonic()
    with psycopg.connect(url, row_factory=dict_row, prepare_threshold=None) as connection:
        seed_feeds(connection, [*json.loads(BOARDS_FILE.read_text(encoding="utf-8")), *SEARCH_FEEDS])
        if everything:
            connection.execute("UPDATE feeds SET next_check_at = now(), etag = NULL WHERE enabled")
            connection.commit()
        run_id = connection.execute("INSERT INTO collector_runs (trigger) VALUES (%s) RETURNING id", (trigger,)).fetchone()["id"]
        feeds, counts = claim_feeds(connection, limit), Counter()
        while feeds:
            found, _ = await check_feeds(connection, feeds)
            counts += found
            feeds = claim_feeds(connection, limit) if found["unfinished"] else []
        free_from_expired(connection)
        # Start from the last finished run, so that an interrupted run's listings are merged too.
        touched = connection.execute(
            """SELECT id FROM listings WHERE greatest(updated_at, closed_at) >=
               coalesce((SELECT max(started_at) FROM collector_runs WHERE finished_at IS NOT NULL), '-infinity')"""
        ).fetchall()
        counts["merged"] = merge_repeats(connection, [row["id"] for row in touched])
        connection.execute(
            """UPDATE collector_runs SET finished_at = now(), feeds_checked = %s, feeds_failed = %s, added = %s,
                   changed = %s, closed = %s WHERE id = %s""",
            (counts["checked"], counts["failed"], counts["added"], counts["changed"], counts["closed"], run_id),
        )
        clean_up(connection)
        connection.commit()
    print(f"{dict(counts)} in {time.monotonic() - started:.0f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check job feeds that are due.")
    parser.add_argument("--all", action="store_true", help="check every feed now, due or not")
    parser.add_argument("--limit", type=int, default=2000)
    options = parser.parse_args()
    asyncio.run(run(os.environ["DATABASE_URL"], os.environ.get("COLLECT_TRIGGER", "manual"), options.limit, options.all))
