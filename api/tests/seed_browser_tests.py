"""Fill the browser-test database with fixed listings. Usage: python -m tests.seed_browser_tests"""
import os
from datetime import UTC, datetime, timedelta

import psycopg
from psycopg.rows import dict_row

from migrate import migrate
from rolevani import collect
from rolevani.normalise import normalise
from rolevani.sources import RawListing

TEXT = "Join a small team, learn from people who care about their work, and use Python and SQL every week. " * 4
PAID = f"{TEXT} Stipend: ₹15,000 per month. Duration: 3 months."
JOBS = [
    ("lever", "ai-paid", "AI Intern", "Ahmedabad, India", 1, PAID),
    ("lever", "ai-near", "Machine Learning Intern", "Gandhinagar, India", 2, PAID.replace("15,000", "22,000")),
    ("lever", "ai-unstated", "Data Science Intern", "Ahmedabad, India", 3, TEXT),
    ("lever", "ai-far", "NLP Intern", "Surat, India", 4, PAID),
    ("lever", "ai-remote", "Computer Vision Intern", "Remote - India", 5, PAID),
    ("recruitee", "by-email", "Marketing Intern", "Pune, India", 6, f"{PAID} To apply, send your resume to jobs@acme.test."),
    ("recruitee", "on-site", "Design Intern", "Mumbai, India", 7, TEXT),
    ("recruitee", "scam", "Data Entry Intern", "Delhi, India", 8, f"{TEXT} Pay a refundable registration fee of ₹999 before joining."),
    ("recruitee", "no-date", "Finance Intern", "Pune, India", None, PAID),
    *[("lever", f"more-{number}", f"Software Engineer {number}", "Bengaluru, India", 10 + number, f"{TEXT} 3+ years of experience.") for number in range(30)],
]


def main():
    owner_url = os.environ["TEST_MIGRATION_DATABASE_URL"]
    migrate(owner_url)
    now = datetime.now(UTC)
    with psycopg.connect(owner_url, row_factory=dict_row) as connection:
        assert "test" in connection.info.dbname, "refusing to empty a database that is not for tests"
        connection.execute('TRUNCATE feeds, listings, listing_places, "user", verification, usage_counts, audit_log RESTART IDENTITY CASCADE')
        collect.seed_feeds(connection, [{"source": "lever", "slug": "acme"}, {"source": "recruitee", "slug": "acme"}])
        connection.execute("UPDATE feeds SET last_checked_at = now(), next_check_at = now() + interval '1 day'")
        for feed in connection.execute("SELECT * FROM feeds").fetchall():
            rows = []
            for source, key, title, place, days, text in JOBS:
                if source != feed["source"]:
                    continue
                site = f"https://jobs.lever.co/acme/{key}" if source == "lever" else f"https://acme.recruitee.com/o/{key}"
                row, cities = normalise(RawListing(
                    external_id=key, company="Acme", title=title, description=text, listing_url=site, apply_url=site, locations=[place],
                    posted_at=None if days is None else now - timedelta(days=days)))
                rows.append(({**row, "content_hash": key, "feed_id": feed["id"]}, cities))
            collect.save_feed(connection, feed, {"rows": rows, "etag": None})
        total = connection.execute("SELECT count(*) AS n FROM listings").fetchone()["n"]
    print(f"{total} listings")


if __name__ == "__main__":
    main()
