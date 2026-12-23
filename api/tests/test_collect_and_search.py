import asyncio
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from rolevani import collect, search
from rolevani.fetch import FeedError
from rolevani.filters import Filters
from rolevani.sources import RawListing

NOW = datetime.now(UTC).replace(microsecond=0)
LONG_TEXT = "Work with a friendly team to train models, clean data and share what you learn every week. " * 5


def job(key, title, place="Ahmedabad, Gujarat, India", days=1, text=LONG_TEXT, **more):
    return RawListing(
        external_id=key, company=more.pop("company", "Acme"), title=title, description=text,
        listing_url=f"https://example.test/{key}", apply_url=more.pop("apply_url", f"https://example.test/{key}/apply"),
        locations=[place], posted_at=None if days is None else NOW - timedelta(days=days), **more,
    )


PAID = f"{LONG_TEXT} Stipend: ₹15,000 per month."
ACME = [
    job("ai-paid", "AI Intern", text=PAID, days=2),
    job("ai-unstated", "Machine Learning Intern", "Gandhinagar, India", days=1),
    job("ai-unpaid", "Data Science Intern", text=f"{LONG_TEXT} This is an unpaid internship.", days=3),
    job("ai-surat", "NLP Intern", "Surat, India", text=PAID.replace("15,000", "30,000"), days=4),
    job("ai-remote", "AI Intern (Remote)", "Remote - India", text=PAID.replace("15,000", "20,000"), days=5, remote=True),
    job("no-date", "Generative AI Intern", text=PAID.replace("15,000", "8,000"), days=None),
    job("senior", "Senior ML Engineer", days=1),
    job("london", "AI Intern", "London, United Kingdom"),
    job("us-remote", "AI Intern", "Remote - US", remote=True),
]


class FakeFetcher:
    def __init__(self):
        self.feeds = {}

    async def feed(self, source, slug, company, etag=None):
        found = self.feeds[slug]
        if isinstance(found, Exception):
            raise found
        return found, None


@pytest.fixture(scope="module")
def world(database):
    fetcher = FakeFetcher()
    fetcher.feeds = {"acme": ACME, "beta": [job("b1", "Marketing Intern", "Pune, India", company="Beta")]}
    collect.seed_feeds(database, [{"source": "lever", "slug": "acme"}, {"source": "ashby", "slug": "beta"},
                                  {"source": "greenhouse", "slug": "acme"}])

    def check(*slugs):
        feeds = database.execute("SELECT * FROM feeds WHERE slug = ANY(%s) AND source <> 'greenhouse' ORDER BY id", (list(slugs),)).fetchall()
        counts, touched = asyncio.run(collect.check_feeds(database, feeds, fetcher))
        counts["merged"] = collect.merge_repeats(database, touched)
        return counts

    check("acme", "beta")
    return database, fetcher, check


def titles(database, section="confirmed", **filters):
    return [row["title"] for row in search.find(database, Filters(**filters), section)]


def test_headline_search_puts_unstated_pay_in_its_own_section(world):
    database, *_ = world
    asked = {"kind": "internship", "topic": "ai", "paid": True, "city": "Ahmedabad"}
    assert titles(database, **asked) == ["AI Intern", "Generative AI Intern"]
    assert titles(database, "unstated", **asked) == ["Machine Learning Intern"]


def test_places_outside_india_are_not_stored(world):
    database, *_ = world
    stored = database.execute("SELECT external_id FROM listings").fetchall()
    assert not {"london", "us-remote"} & {row["external_id"] for row in stored}


@pytest.mark.parametrize("sort, expected", [
    ("newest", ["Machine Learning Intern", "AI Intern", "Data Science Intern", "NLP Intern", "AI Intern (Remote)", "Generative AI Intern"]),
    ("oldest", ["AI Intern (Remote)", "NLP Intern", "Data Science Intern", "AI Intern", "Machine Learning Intern", "Generative AI Intern"]),
    ("pay", ["NLP Intern", "AI Intern (Remote)", "AI Intern", "Generative AI Intern", "Machine Learning Intern", "Data Science Intern"]),
])
def test_sorting_keeps_missing_values_last(world, sort, expected):
    database, *_ = world
    assert titles(database, kind="internship", topic="ai", sort=sort) == expected


def test_nearest_first(world):
    database, *_ = world
    found = search.find(database, Filters(kind="internship", topic="ai", city="Gandhinagar", km=300, sort="nearest"))
    assert found[0]["title"] == "Machine Learning Intern" and found[-1]["title"] == "NLP Intern"
    assert [row["distance"] for row in found] == sorted(row["distance"] for row in found)


def test_minimum_pay_and_remote(world):
    database, *_ = world
    assert titles(database, topic="ai", min_pay=20000) == ["NLP Intern", "AI Intern (Remote)"]
    assert titles(database, topic="ai", workplace="remote", city="Ahmedabad") == ["AI Intern (Remote)"]


def test_a_place_or_remote_finds_both(world):
    database, *_ = world
    asked = {"kind": "internship", "topic": "ai"}
    near, remote = (set(titles(database, **asked, **place)) for place in ({"city": "Ahmedabad"}, {"workplace": "remote"}))
    assert near and remote and not near & remote
    assert set(titles(database, city="Ahmedabad", or_remote=True, **asked)) == near | remote
    assert set(titles(database, state="Gujarat", or_remote=True, **asked)) >= near | remote
    offered = [offer["label"] for offer in search.suggestions(database, Filters(topic="legal", city="Ahmedabad", or_remote=True))]
    assert "Include remote openings" not in offered


def test_office_openings_that_do_not_say_so_are_offered(world):
    database, *_ = world
    asked = {"kind": "internship", "topic": "ai", "city": "Ahmedabad"}
    silent = {row["title"] for row in search.find(database, Filters(**asked)) if row["workplace"] is None}
    assert silent and silent <= set(titles(database, "unstated", workplace="office", **asked))
    assert not silent & set(titles(database, workplace="office", **asked))


def test_a_copy_is_shown_when_its_original_has_expired(world):
    database, *_ = world
    database.execute("BEGIN")
    first, second = [row["id"] for row in database.execute(
        "SELECT id FROM listings WHERE closed_at IS NULL AND same_as IS NULL ORDER BY id LIMIT 2").fetchall()]
    database.execute("UPDATE listings SET expires_at = now() - interval '1 day' WHERE id = %s", (first,))
    database.execute("UPDATE listings SET same_as = %s WHERE id = %s", (first, second))
    collect.free_from_expired(database)
    assert database.execute("SELECT same_as FROM listings WHERE id = %s", (second,)).fetchone()["same_as"] is None
    database.rollback()


def test_the_position_is_read_from_a_header_and_never_shared(world):
    from main import app
    client = TestClient(app, headers={"Origin": "http://testserver"})
    reply = client.get("/api/py/listings/new", params={"filters": "{}", "after": 1}, headers={"X-Position": "23.03,72.59"})
    assert reply.status_code == 200 and reply.headers["cache-control"] == "no-store"
    assert "public" in client.get("/api/py/listings/new", params={"filters": "{}", "after": 1}).headers["cache-control"]
    assert client.get("/api/py/listings", headers={"X-Position": "1;2"}).status_code == 422


def test_internships_ignore_a_level_left_from_an_earlier_search(world):
    database, *_ = world
    assert titles(database, kind="internship", topic="ai", level="experienced") == titles(database, kind="internship", topic="ai")


def test_no_results_offers_changes_with_true_counts(world):
    database, *_ = world
    nothing = Filters(kind="internship", topic="ai", city="Mumbai", km=5)
    assert search.count(database, nothing) == 0
    offers = search.suggestions(database, nothing)
    assert offers
    for offer in offers:
        changed = Filters(**offer["filters"])
        assert offer["total"] == search.count(database, changed) + search.count(database, changed, "unstated") > 0


def test_a_failed_feed_closes_nothing_and_does_not_stop_others(world):
    database, fetcher, check = world
    before = search.count(database, Filters())
    working = fetcher.feeds["beta"]
    fetcher.feeds["beta"] = FeedError("HTTP 500")
    counts = check("acme", "beta")
    assert counts["failed"] == 1 and counts["checked"] == 2 and counts["closed"] == 0
    assert search.count(database, Filters()) == before
    fetcher.feeds["beta"] = working
    check("beta")


def test_new_listing_appears_and_removed_listing_disappears(world):
    database, fetcher, check = world
    newest = database.execute("SELECT max(id) AS id FROM listings").fetchone()["id"]
    fetcher.feeds["beta"] = [job("b2", "SEO Intern", "Pune, India", company="Beta")]
    counts = check("beta")
    assert (counts["added"], counts["closed"]) == (1, 1)
    assert titles(database, city="Pune") == ["SEO Intern"]
    assert search.count(database, Filters(city="Pune"), after=newest) == 1
    fetcher.feeds["beta"] = [job("b1", "Marketing Intern", "Pune, India", company="Beta")]
    check("beta")
    assert titles(database, city="Pune") == ["Marketing Intern"]


def test_unchanged_listings_are_not_written_again(world):
    _, _, check = world
    counts = check("acme")
    assert (counts["added"], counts["changed"], counts["closed"]) == (0, 0, 0)


def test_the_same_opening_from_two_feeds_shows_once_with_both_links(world):
    database, fetcher, check = world
    fetcher.feeds["beta"] = [
        job("copy", "AI Intern", text=PAID, days=2),
        job("other-text", "Senior ML Engineer", text="A quite different job about payments and ledgers. " * 8),
    ]
    assert check("beta")["merged"] == 1
    assert titles(database, topic="ai", city="Ahmedabad").count("AI Intern") == 1
    assert titles(database, topic="ai", city="Ahmedabad").count("Senior ML Engineer") == 2
    original = next(row for row in search.find(database, Filters(topic="ai")) if row["title"] == "AI Intern")
    assert {source["source"] for source in search.one(database, original["id"])["sources"]} == {"lever", "ashby"}

    fetcher.feeds["acme"] = [listing for listing in ACME if listing.external_id != "ai-paid"]
    check("acme")
    assert titles(database, topic="ai", city="Ahmedabad").count("AI Intern") == 1, "the copy takes over when the original closes"


def test_shops_with_the_same_text_stay_separate(world):
    database, fetcher, check = world
    text = "This is a full-time position for our store in {}. You help customers and keep the shop tidy. " + "We are a welcoming company. " * 20
    fetcher.feeds["beta"] = [
        job("wakad", "Sales Advisor", "Pune, India", text=text.format("Wakad Pune"), company="Beta"),
        job("viman", "Sales Advisor", "Pune, India", text=text.format("Viman Nagar Pune"), company="Beta"),
        job("again", "Sales Advisor", "Pune, India", text=text.format("Wakad Pune"), company="Beta"),
        job("town-a", "Sales Advisor", "Unknowntown, India", text="Help customers every day in our shop. " * 20, company="Beta"),
        job("town-b", "Sales Advisor", "Otherplace, India", text="Help customers every day in our shop. " * 20, company="Beta"),
    ]
    assert check("beta")["merged"] == 1
    assert titles(database, city="Pune").count("Sales Advisor") == 2


def test_api(world):
    from main import app

    client = TestClient(app, headers={"Origin": "http://testserver"})
    understood = client.post("/api/py/understand", json={"text": "paid ai internships near ahmedebad"}).json()
    assert understood["filters"]["city"] == "Ahmedabad" and understood["corrections"] == {"ahmedebad": "Ahmedabad"}
    reply = client.get("/api/py/listings", params={"filters": '{"topic": "ai"}'})
    assert reply.status_code == 200 and reply.json()["totals"]["confirmed"] == len(reply.json()["items"])
    assert reply.json()["coverage"] and reply.headers["X-Request-Id"]
    assert reply.headers["X-Content-Type-Options"] == "nosniff"
    first = client.get("/api/py/listings/first").json()
    everything = client.get("/api/py/listings", params={"filters": '{"level": "fresher"}'}).json()
    assert (first["items"], first["upto"], first["totals"]) == (everything["items"], everything["upto"], everything["totals"])
    unstated = client.get("/api/py/listings", params={"filters": '{"level": "fresher"}', "section": "unstated"}).json()
    assert first["unstated"] == unstated["items"] and len(first["unstated"]) == first["totals"]["unstated"] > 0
    assert client.post("/api/py/understand", json={"text": "jobs with salary above 999999999"}).status_code == 200
    # Words that are looked for in the text of openings are not reported as left out.
    searched = client.post("/api/py/understand", json={"text": "zorp internships"}).json()
    assert (searched["filters"]["words"], searched["unexplained"]) == ("zorp", [])
    listing = client.get(f"/api/py/listings/{reply.json()['items'][0]['id']}").json()
    assert listing["description"] and listing["sources"]
    assert client.get("/api/py/listings/999999").status_code == 404
    for bad in ('{"city": "Atlantis"}', '{"km": 9999}', '{"extra": 1}', "nonsense", '{"sort": "id; DROP TABLE listings"}'):
        assert client.get("/api/py/listings", params={"filters": bad}).status_code == 422


def lend(database):
    """Lend the test connection the way the pool does, and count how many are out."""
    @contextmanager
    def connect():
        lend.out += 1
        yield database
        lend.out -= 1
    lend.out = 0
    return connect


def test_live_check_holds_no_connection_while_it_waits(world):
    database, _, _ = world

    class WatchingFetcher:
        async def feed(self, *_):
            assert lend.out == 0

    database.execute("UPDATE feeds SET last_checked_at = now() - interval '11 minutes', failures = 0")
    feeds = search.relevant_feeds(database, Filters())
    counts = asyncio.run(collect.live_check(lend(database), lambda _: feeds, WatchingFetcher()))
    assert counts["checked"] == len(feeds) > 0


def test_live_check_reads_only_stale_sources_behind_the_search(world):
    database, fetcher, check = world
    fetcher.feeds = {"acme": ACME, "beta": [job("b1", "Marketing Intern", "Pune, India", company="Beta")]}
    check("acme", "beta")
    feeds = search.relevant_feeds(database, Filters(city="Pune"))
    assert len(feeds) == 1
    assert asyncio.run(collect.live_check(lend(database), lambda _: feeds, fetcher))["checked"] == 0, "it was read moments ago"

    database.execute("UPDATE feeds SET last_checked_at = now() - interval '11 minutes'")
    fetcher.feeds["beta"].append(job("b9", "Design Intern", "Pune, India", company="Beta"))
    assert asyncio.run(collect.live_check(lend(database), lambda _: feeds, fetcher))["checked"] == 1
    assert set(titles(database, city="Pune")) == {"Marketing Intern", "Design Intern"}


def test_live_check_gives_up_on_a_slow_source(world, monkeypatch):
    database, _, _ = world

    class SlowFetcher:
        async def feed(self, *_):
            await asyncio.sleep(5)

    monkeypatch.setattr(collect, "LIVE_SECONDS", 0.05)
    before = search.count(database, Filters())
    database.execute("UPDATE feeds SET last_checked_at = now() - interval '11 minutes'")
    feeds = search.relevant_feeds(database, Filters())
    assert asyncio.run(collect.live_check(lend(database), lambda _: feeds, SlowFetcher()))["slow"] == len(feeds)
    assert search.count(database, Filters()) == before


def add_feed(database, slug):
    collect.seed_feeds(database, [{"source": "lever", "slug": slug}])
    return database.execute("SELECT * FROM feeds WHERE slug = %s", (slug,)).fetchone()


def open_titles(database, feed):
    rows = database.execute("SELECT title FROM listings WHERE feed_id = %s AND closed_at IS NULL", (feed["id"],)).fetchall()
    return [row["title"] for row in rows]


def test_a_listing_that_cannot_be_stored_stops_only_its_own_feed(world):
    database, fetcher, _ = world
    feeds = [add_feed(database, "broken"), add_feed(database, "sound")]
    fetcher.feeds["broken"] = [job("bad", "Intern", company="Bro\x00ken")]
    fetcher.feeds["sound"] = [job("good", "Quality Intern", "Indore, India", company="Sound")]
    counts, _ = asyncio.run(collect.check_feeds(database, feeds, fetcher))
    assert (counts["checked"], counts["failed"]) == (2, 1)
    assert open_titles(database, feeds[1]) == ["Quality Intern"]
    assert database.execute("SELECT failures FROM feeds WHERE slug = 'broken'").fetchone()["failures"] == 1


def test_a_board_that_is_gone_does_not_leave_openings_behind(world):
    database, fetcher, _ = world
    feed = add_feed(database, "leaver")
    fetcher.feeds["leaver"] = [job("left", "Leaving Intern", "Indore, India", company="Leaver")]
    asyncio.run(collect.check_feeds(database, [feed], fetcher))
    fetcher.feeds["leaver"] = FeedError("HTTP 404")
    for _ in range(collect.MAX_FAILURES - 1):
        asyncio.run(collect.check_feeds(database, [feed], fetcher))
    assert open_titles(database, feed) == ["Leaving Intern"], "a short outage closes nothing"
    asyncio.run(collect.check_feeds(database, [feed], fetcher))
    assert open_titles(database, feed) == []


def test_a_claimed_feed_is_not_checked_twice(world):
    database, *_ = world
    feed = add_feed(database, "busy")
    assert [row["slug"] for row in collect.claim_feeds(database, 5, [feed["id"]], 10)] == ["busy"]
    assert collect.claim_feeds(database, 5, [feed["id"]], 10) == []
    assert "busy" not in [row["slug"] for row in collect.claim_feeds(database, 50)]


def test_a_long_feed_whose_listings_cannot_be_opened_counts_as_failed(world):
    class NoDetails(FakeFetcher):
        async def detail(self, source, raw):
            raise FeedError("HTTP 429")
    fetcher = NoDetails()
    fetcher.feeds["long"] = [job(str(n), "Intern", text="", detail_url="https://example.test") for n in range(collect.MAX_DETAILS + 1)]
    feed = {"id": 1, "source": "smartrecruiters", "slug": "long", "company": "Long", "etag": None}
    with pytest.raises(FeedError):
        asyncio.run(collect.read_feed(fetcher, feed, {}))


def test_a_state_and_every_spelling_of_a_skill_are_found(world):
    database, fetcher, check = world
    fetcher.feeds["stack"] = [
        job("s1", "Backend Intern", "Surat, Gujarat, India", text=f"{LONG_TEXT} You will use Node.js.", company="Stack"),
        job("s2", "API Intern", "Gujarat, India", text=f"{LONG_TEXT} You will use NodeJS.", company="Stack"),
        job("s3", "Server Intern", "Pune, India", text=f"{LONG_TEXT} You will use Node js.", company="Stack"),
    ]
    collect.seed_feeds(database, [{"source": "lever", "slug": "stack"}])
    check("stack")
    assert set(titles(database, skills=["node.js"])) == {"Backend Intern", "API Intern", "Server Intern"}
    assert set(titles(database, skills=["node.js"], state="Gujarat")) == {"Backend Intern", "API Intern"}
    offers = search.suggestions(database, Filters(skills=["node.js"], state="Kerala"))
    assert {"label": "Search all of India", "total": 3}.items() <= next(o for o in offers if "India" in o["label"]).items()
