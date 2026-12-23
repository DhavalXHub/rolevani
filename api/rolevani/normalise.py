"""Convert a raw feed record into the row that is stored."""
import hashlib
import json
from dataclasses import asdict

from .classify import read_apply_email, read_duration_months, read_level, read_topics, read_warnings
from .pay import read_pay
from .places import read_location, read_workplace
from .text import plain_text

# Raise this when a rule changes, so that stored listings are read again on the next check.
RULES_VERSION = 4


def content_hash(raw):
    record = json.dumps([RULES_VERSION, asdict(raw)], default=str, sort_keys=True)
    return hashlib.sha256(record.encode()).hexdigest()[:32]


def suits_india(raw):
    return read_location(raw.locations, raw.country, raw.remote).suits_india


def normalise(raw):
    text = plain_text(raw.description)
    title = " ".join(plain_text(raw.title).split())
    location = read_location(raw.locations, raw.country, raw.remote)
    level = read_level(title, text, raw.employment_type)
    pay = read_pay(text, raw.pay, level == "internship")
    email = read_apply_email(text)
    return {
        "external_id": raw.external_id,
        "company": " ".join(raw.company.split()),
        "title": title,
        "description": text,
        "listing_url": raw.listing_url,
        "apply_url": raw.apply_url,
        "apply_email": email,
        "level": level,
        "topics": read_topics(title),
        "location_text": " / ".join(dict.fromkeys(" ".join(place.split()) for place in raw.locations if place)),
        "cities": sorted(city.name for city in location.cities),
        "in_india": location.in_india,
        "workplace": read_workplace("remote" if raw.remote else raw.workplace, raw.locations),
        "pay_status": pay.status,
        "pay_min": pay.minimum,
        "pay_max": pay.maximum,
        "pay_period": pay.period,
        "pay_quote": pay.quote,
        "duration_months": read_duration_months(text) if level == "internship" else None,
        "warnings": json.dumps(read_warnings(text, email)),
        "posted_at": raw.posted_at,
        "deadline_at": raw.deadline_at,
        "expires_at": raw.expires_at,
    }, location.cities
