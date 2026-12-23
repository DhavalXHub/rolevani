"""Run searches in the database. Every hard filter is applied here, in SQL, with bound values."""
import math

from .classify import topics
from .places import city_index
from .skills import spellings
from .sources import SOURCES

PAGE_SIZE = 25
MAX_OFFSET = 1000
KM_PER_DEGREE = 111.2
MONTHLY_PAY = "CASE listing.pay_period WHEN 'year' THEN listing.pay_max / 12 ELSE listing.pay_max END"
DISTANCE = """(SELECT min(2 * 6371 * asin(sqrt(
        power(sin(radians(place.lat - %(lat)s) / 2), 2)
        + cos(radians(%(lat)s)) * cos(radians(place.lat)) * power(sin(radians(place.lon - %(lon)s) / 2), 2))))
    FROM listing_places place WHERE place.listing_id = listing.id)"""
OPEN = "listing.closed_at IS NULL AND listing.same_as IS NULL AND (listing.deadline_at IS NULL OR listing.deadline_at > now()) AND (listing.expires_at IS NULL OR listing.expires_at > now())"
BY_DATE = "listing.posted_at DESC NULLS LAST, listing.id DESC"
ORDER = {
    "newest": BY_DATE,
    "oldest": "listing.posted_at ASC NULLS LAST, listing.id",
    "pay": f"{MONTHLY_PAY} DESC NULLS LAST, {BY_DATE}",
    "nearest": f"distance ASC NULLS LAST, {BY_DATE}",
    "match": f"relevance DESC, {BY_DATE}",
}
SUMMARY = """listing.id, listing.title, listing.company, listing.location_text, listing.cities, listing.in_india,
    listing.workplace, listing.level, listing.pay_status, listing.pay_min, listing.pay_max, listing.pay_period,
    listing.pay_quote, listing.duration_months, listing.start_at, listing.graduation_years, listing.posted_at, listing.deadline_at, listing.apply_email,
    jsonb_array_length(listing.warnings) AS warning_count, feed.source, feed.last_checked_at"""


def position(filters):
    if filters.lat is not None and filters.lon is not None:
        return filters.lat, filters.lon
    if filters.city:
        city = city_index()[filters.city.lower()]
        return city.lat, city.lon
    return None


def build(filters):
    """Return (conditions, softer, values).

    `softer` holds pairs of (confirmed, not stated) for pay, level, way of working and the like. A listing that does not state them
    is never counted as a match; it goes to its own section.
    """
    where, softer, values = [OPEN], [], {"lat": None, "lon": None, "words": ""}
    if filters.kind == "internship":
        where.append("listing.level = 'internship'")
    elif filters.kind == "job":
        where.append("listing.level IS DISTINCT FROM 'internship'")
    if filters.level == "fresher" and filters.kind != "internship":
        accepted = "listing.level = 'fresher'" if filters.kind == "job" else "listing.level IN ('fresher', 'internship')"
        softer.append((accepted, "listing.level IS NULL"))
    elif filters.level == "experienced" and filters.kind != "internship":
        softer.append(("listing.level = 'experienced'", "listing.level IS NULL"))
    if filters.topic:
        where.append("listing.topics @> ARRAY[%(topic)s]")
        values["topic"] = filters.topic
    # Used for ranking, and with the words alone for matching. Skills are matched by any of their spellings.
    values["words"] = " ".join([filters.words, *filters.skills]).strip()
    if filters.words:
        where.append("listing.search @@ (plainto_tsquery('english', %(text)s) || plainto_tsquery('simple', %(text)s))")
        values["text"] = filters.words
    for number, skill in enumerate(filters.skills):
        names = [f"skill_{number}_{index}" for index, _ in enumerate(spellings(skill))]
        values |= dict(zip(names, spellings(skill), strict=True))
        where.append("listing.search @@ (" + " || ".join(f"phraseto_tsquery('{language}', %({name})s)" for name in names for language in ("simple", "english")) + ")")
    if filters.min_pay:
        softer.append((f"{MONTHLY_PAY} >= %(min_pay)s", "listing.pay_status <> 'unpaid' AND listing.pay_max IS NULL"))
        values["min_pay"] = filters.min_pay
    elif filters.paid:
        softer.append(("listing.pay_status = 'paid'", "listing.pay_status = 'unstated'"))
    if filters.workplace:
        if filters.workplace == "remote":
            where.append("listing.workplace = %(workplace)s")
        else:
            # Most employers do not say that a job is at the office.
            softer.append(("listing.workplace = %(workplace)s", "listing.workplace IS NULL"))
        values["workplace"] = filters.workplace
    if filters.max_months:
        softer.append(("listing.duration_months <= %(max_months)s", "listing.duration_months IS NULL"))
        values["max_months"] = filters.max_months
    if filters.start_month:
        softer.append(("listing.start_at = %(start_at)s", "listing.start_at IS NULL"))
        values["start_at"] = f"{filters.start_month}-01"
    if filters.graduation_year:
        softer.append(("%(graduation_year)s = ANY(listing.graduation_years)", "listing.graduation_years IS NULL"))
        values["graduation_year"] = filters.graduation_year
    if filters.posted_within_days:
        where.append("listing.posted_at >= now() - make_interval(days => %(days)s)")
        values["days"] = filters.posted_within_days
    or_remote = " OR listing.workplace = 'remote'" if filters.or_remote else ""
    if filters.state and filters.workplace != "remote":
        # Some adverts name only the state, so the text of the place counts too.
        where.append(f"""(EXISTS (SELECT 1 FROM listing_places near WHERE near.listing_id = listing.id AND near.state = %(state)s)
            OR listing.location_text ILIKE '%%' || %(state)s || '%%'{or_remote})""")  # noqa: S608  fixed fragments only
        values["state"] = filters.state
    here = position(filters)
    if here:
        lat, lon = here
        values |= {
            "lat": lat, "lon": lon, "km": filters.km,
            "lat_span": filters.km / KM_PER_DEGREE,
            "lon_span": filters.km / (KM_PER_DEGREE * math.cos(math.radians(lat))),
        }
        # A remote opening can be taken from anywhere, so distance does not apply to it.
        if filters.workplace != "remote":
            where.append(f"""((EXISTS (SELECT 1 FROM listing_places near WHERE near.listing_id = listing.id
                AND near.lat BETWEEN %(lat)s - %(lat_span)s AND %(lat)s + %(lat_span)s
                AND near.lon BETWEEN %(lon)s - %(lon_span)s AND %(lon)s + %(lon_span)s)
                AND {DISTANCE} <= %(km)s){or_remote})""")  # noqa: S608  fixed fragments only
    return where, softer, values


def section_conditions(filters, section):
    where, softer, values = build(filters)
    confirmed = " AND ".join(f"({yes})" for yes, _ in softer) or "true"
    if section == "unstated":
        if not softer:
            return "false", values
        possible = " AND ".join(f"(({yes}) OR ({unknown}))" for yes, unknown in softer)
        return " AND ".join([*where, possible, f"({confirmed}) IS NOT TRUE"]), values
    return " AND ".join([*where, confirmed]), values


def find(connection, filters, section="confirmed", offset=0, upto=None, limit=PAGE_SIZE):
    condition, values = section_conditions(filters, section)
    values |= {"upto": upto, "limit": limit, "offset": min(offset, MAX_OFFSET)}
    distance = DISTANCE if values["lat"] is not None else "NULL::float"
    return connection.execute(
        f"""SELECT {SUMMARY}, {distance} AS distance,
                ts_rank(listing.search, plainto_tsquery('english', %(words)s)) AS relevance,
                (SELECT array_agg(DISTINCT other_feed.source) FROM listings other
                    JOIN feeds other_feed ON other_feed.id = other.feed_id
                    WHERE other.same_as = listing.id AND other.closed_at IS NULL) AS also_on
            FROM listings listing JOIN feeds feed ON feed.id = listing.feed_id
            WHERE {condition} AND (%(upto)s::bigint IS NULL OR listing.id <= %(upto)s)
            ORDER BY {ORDER[filters.sort]} LIMIT %(limit)s OFFSET %(offset)s""",  # noqa: S608  fixed fragments only
        values,
    ).fetchall()


def count(connection, filters, section="confirmed", after=None):
    condition, values = section_conditions(filters, section)
    values["after"] = after
    return connection.execute(
        f"SELECT count(*) AS total FROM listings listing WHERE {condition} AND (%(after)s::bigint IS NULL OR listing.id > %(after)s)",  # noqa: S608
        values,
    ).fetchone()["total"]


def relevant_feeds(connection, filters, limit=30):
    """Return the feeds that hold the most openings for this search, best first."""
    where, _, values = build(filters)
    rows = connection.execute(
        f"""SELECT listing.feed_id FROM listings listing WHERE {" AND ".join(where)}
            GROUP BY listing.feed_id ORDER BY count(*) DESC LIMIT %(limit)s""",  # noqa: S608  fixed fragments only
        values | {"limit": limit},
    ).fetchall()
    return [row["feed_id"] for row in rows]


def suggestions(connection, filters):
    """Offer specific changes with the number of results for each. Nothing is widened silently."""
    changes = []
    if position(filters) and filters.workplace != "remote":
        changes += [(f"Search within {km} km", {"km": km}) for km in (100, 200, 500) if km > filters.km][:2]
        if not filters.or_remote:
            changes.append(("Include remote openings", {"or_remote": True}))
        changes.append(("Search all of India", {"city": None, "lat": None, "lon": None}))
    elif filters.state and filters.workplace != "remote":
        if not filters.or_remote:
            changes.append(("Include remote openings", {"or_remote": True}))
        changes.append(("Search all of India", {"state": None}))
    elif filters.workplace:
        changes.append(("Include office and hybrid openings" if filters.workplace == "remote" else "Include every way of working", {"workplace": None}))
    if filters.words or filters.skills:
        left_out = " ".join([filters.words, *filters.skills]).strip()
        changes.append((f"Leave out “{left_out}”", {"words": "", "skills": []}))
    if filters.kind == "internship":
        changes.append(("Look at fresher jobs", {"kind": "job", "level": "fresher"}))
    if filters.posted_within_days:
        changes.append(("Include older listings", {"posted_within_days": None}))
    if filters.topic:
        changes.append((f"Include fields other than {topics()[filters.topic]['label']}", {"topic": None}))
    offers = []
    for label, change in changes:
        changed = type(filters)(**(filters.model_dump() | change))
        total = count(connection, changed) + count(connection, changed, "unstated")
        if total:
            offers.append({"label": label, "filters": changed.model_dump(), "total": total})
    return offers


def one(connection, listing_id):
    listing = connection.execute(
        f"""SELECT {SUMMARY}, listing.description, listing.listing_url, listing.apply_url, listing.topics,
                listing.warnings, listing.closed_at
            FROM listings listing JOIN feeds feed ON feed.id = listing.feed_id
            WHERE listing.id = (SELECT coalesce(same_as, id) FROM listings WHERE id = %s)""",  # noqa: S608
        (listing_id,),
    ).fetchone()
    if listing:
        listing["sources"] = connection.execute(
            """SELECT feed.source, other.listing_url AS url, feed.last_checked_at FROM listings other
               JOIN feeds feed ON feed.id = other.feed_id
               WHERE (other.id = %(id)s OR other.same_as = %(id)s) AND other.closed_at IS NULL ORDER BY other.id = %(id)s DESC""",
            {"id": listing["id"]},
        ).fetchall()
    return listing


def many(connection, listing_ids):
    return connection.execute(
        "SELECT id, title, description, level, workplace, cities, pay_status FROM listings WHERE id = ANY(%s)", (listing_ids,)
    ).fetchall()


def closed_among(connection, listing_ids):
    rows = connection.execute(
        f"SELECT listing.id FROM listings listing WHERE listing.id = ANY(%s) AND NOT ({OPEN})", (listing_ids,)  # noqa: S608
    ).fetchall()
    return [row["id"] for row in rows]


def coverage(connection):
    """Say which sources were searched, when, and which failed."""
    rows = connection.execute(
        """SELECT source, count(*) FILTER (WHERE last_checked_at IS NOT NULL) AS companies,
               count(*) FILTER (WHERE failures > 0) AS failing,
               min(last_checked_at) FILTER (WHERE failures = 0) AS oldest_check, max(last_checked_at) AS latest_check
           FROM feeds WHERE enabled GROUP BY source ORDER BY source"""
    ).fetchall()
    return [row | {"label": SOURCES[row["source"]].label} for row in rows]
