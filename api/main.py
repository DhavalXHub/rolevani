"""The public API. Every route is under /api/py."""
import asyncio
import json
import logging
import time
import uuid
from typing import Annotated

import httpx
import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from account_routes import router as account_routes
from account_routes import saved_facts, switch_is_on
from admin_routes import router as admin_routes
from rolevani import search
from rolevani.classify import topics
from rolevani.collect import live_check
from rolevani.db import connect
from rolevani.filters import Filters
from rolevani.guard import User, is_same_site, limit, optional_user, spend, visitor
from rolevani.llm import transcribe
from rolevani.match import match
from rolevani.parse import parse
from rolevani.places import city_index, city_label, state_index
from rolevani.understand import improve

# Replies are data. Nothing in them may run, and other sites may not read them.
API_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
    "X-Content-Type-Options": "nosniff",
}

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(account_routes)
app.include_router(admin_routes)
log = logging.getLogger("rolevani")
logging.basicConfig(level=logging.INFO, format="%(message)s")

AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/mpeg"}
MAX_AUDIO_BYTES = 2 * 1024 * 1024
VOICE_IS_OFF = "Voice search is not available right now. Type your search instead."
MATCHED_RESULTS = 200
SHARED_CACHE = "public, max-age=0, s-maxage=60, stale-while-revalidate=120"


@app.middleware("http")
async def record_request(request: Request, call_next):
    request_id, started = uuid.uuid4().hex[:12], time.monotonic()
    request.state.request_id = request_id
    try:
        if is_same_site(request):
            response = await call_next(request)
        else:
            response = JSONResponse({"detail": "This request did not come from Rolevani."}, 403)
    except Exception:
        log.exception(json.dumps({"request": request_id, "path": request.url.path, "status": 500}))
        response = JSONResponse({"detail": "Something went wrong on our side. Please try again.", "request_id": request_id}, 500)
    response.headers["X-Request-Id"] = request_id
    response.headers.update(API_HEADERS)
    response.headers.setdefault("Cache-Control", "no-store")
    # The query is left out because searches can be personal.
    log.info(json.dumps({"request": request_id, "method": request.method, "path": request.url.path,
                         "status": response.status_code, "ms": round((time.monotonic() - started) * 1000)}))
    return response


def _explain(part):
    """Say what is wrong when it is a length or one of our own rules. The refused value is never repeated."""
    if part["type"] == "string_too_long":
        return f"at most {part['ctx']['max_length']} characters"
    if part["type"] == "value_error":
        return str(part["ctx"]["error"])
    return ""


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    # The last name in the path; a number there is only a place in a list.
    problems = {}
    for part in error.errors():
        name = next((step for step in reversed(part["loc"]) if isinstance(step, str)), "input").replace("_", " ")
        problems[name] = _explain(part)
    listed = "; ".join(f"{name} ({reason})" if reason else name for name, reason in sorted(problems.items()))
    return JSONResponse({"detail": f"Check these values: {listed}.", "request_id": request.state.request_id}, 422)


@app.exception_handler(psycopg.DataError)
@app.exception_handler(UnicodeEncodeError)
async def text_that_cannot_be_stored(request: Request, error: Exception):
    return JSONResponse({"detail": "That text has a character that cannot be stored. Remove it and try again.",
                         "request_id": request.state.request_id}, 422)


def best_matches(connection, facts, filters, section, offset, upto):
    """Rank the newest results against the profile. Openings that rule the user out come last."""
    newest = search.find(connection, filters, section, 0, upto, MATCHED_RESULTS)
    scores = {row["id"]: match(facts, row) for row in search.many(connection, [item["id"] for item in newest])}
    newest.sort(key=lambda item: (bool(scores[item["id"]]["blockers"]), -(scores[item["id"]]["score"] or 0)))
    if offset >= len(newest):
        return search.find(connection, filters, section, offset, upto)
    return newest[offset:offset + search.PAGE_SIZE]


def read_filters(
    filters: Annotated[str, Query(max_length=2000)] = "{}",
    # Where the visitor is comes in a header, because hosts write addresses to their logs.
    x_position: Annotated[str | None, Header(max_length=20, pattern=r"^-?\d{1,2}(\.\d{1,2})?,-?\d{1,3}(\.\d{1,2})?$")] = None,
):
    try:
        found = Filters.model_validate_json(filters)
        if x_position:
            lat, lon = map(float, x_position.split(","))
            found = Filters.model_validate(found.model_dump() | {"lat": lat, "lon": lon})
        return found
    except ValidationError as error:
        fields = sorted({str(part["loc"][-1]) if part["loc"] else "filters" for part in error.errors()})
        raise HTTPException(422, f"Check these filters: {', '.join(fields)}.") from error


SearchFilters = Annotated[Filters, Depends(read_filters)]


class Sentence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=300)
    previous: Filters | None = None


@app.get("/api/py/health")
def health():
    with connect() as connection:
        connection.execute("SELECT 1")
    return {"status": "ok"}


@app.post("/api/py/understand", dependencies=[limit("search")])
def understand(sentence: Sentence, request: Request, user: Annotated[User | None, Depends(optional_user)]):
    parsed = parse(sentence.text, sentence.previous)
    filters = parsed.filters
    if parsed.unexplained and _may_ask_model(request, user):
        filters = improve(sentence.text, parsed)
    topic = filters.topic
    # Words that are searched for in the text of openings were used. When the model answered, it read the rest.
    searched = (filters.words or "").split()
    left = [part for part in parsed.unexplained if part not in searched] if filters == parsed.filters else []
    return {
        "filters": filters,
        "corrections": parsed.corrections,
        "unexplained": [*left, *parsed.unused],
        "topic_includes": topics()[topic]["title_words"] if topic else [],
    }


def _may_ask_model(request, user):
    """Past the daily limit, or with models switched off, the rules answer alone."""
    try:
        with connect() as connection:
            if not switch_is_on(connection, "ai_enabled"):
                return False
            spend(connection, visitor(request, user), "read")
    except HTTPException:
        return False
    return True


@app.post("/api/py/transcribe", dependencies=[limit("voice")])
async def transcribe_speech(request: Request):
    """Turn a short recording into text. The audio is passed on and never stored."""
    content_type = request.headers.get("content-type", "").split(";")[0].strip()
    if content_type not in AUDIO_TYPES:
        raise HTTPException(415, "That recording format is not supported. Type your search instead.")
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "The recording is too long. Keep it under 15 seconds.")
    return {"text": await run_in_threadpool(_hear, bytes(audio), content_type)}


def _hear(audio, content_type):
    with connect() as connection:
        if not switch_is_on(connection, "ai_enabled"):
            raise HTTPException(503, VOICE_IS_OFF)
    try:
        return transcribe(audio, content_type)[:300]
    except (httpx.HTTPError, KeyError, ValueError) as error:
        log.warning(json.dumps({"provider": "groq speech", "problem": type(error).__name__}))
        raise HTTPException(503, VOICE_IS_OFF) from error


@app.get("/api/py/topics")
def list_topics():
    return JSONResponse([{"id": name, "label": topic["label"]} for name, topic in topics().items()],
                        headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/py/places")
def list_places():
    """Every name that the place filter accepts, with older names such as Bombay and Gurgaon."""
    cities = {name.title(): city_label(city) for name, city in city_index().items() if "," not in name}
    cities |= {name: name for name in map(city_label, city_index().values())}
    return JSONResponse({"cities": dict(sorted(cities.items())), "states": sorted(set(state_index().values()))},
                        headers={"Cache-Control": "public, max-age=86400"})


@app.post("/api/py/listings/check", dependencies=[limit("check")])
def check_sources(filters: Filters):
    """Recheck the sources behind this search that were last read more than ten minutes ago."""
    return asyncio.run(live_check(connect, lambda connection: search.relevant_feeds(connection, filters)))


@app.get("/api/py/listings", dependencies=[limit("search")])
def list_listings(
    filters: SearchFilters,
    user: Annotated[User | None, Depends(optional_user)],
    section: Annotated[str, Query(pattern="^(confirmed|unstated)$")] = "confirmed",
    offset: Annotated[int, Query(ge=0, le=search.MAX_OFFSET)] = 0,
    upto: Annotated[int | None, Query(ge=1)] = None,
):
    with connect() as connection:
        if upto is None:
            upto = connection.execute("SELECT coalesce(max(id), 1) AS newest FROM listings").fetchone()["newest"]
        facts = saved_facts(connection, user) if user and filters.sort == "match" else None
        if facts:
            items = best_matches(connection, facts, filters, section, offset, upto)
        else:
            items = search.find(connection, filters, section, offset, upto)
        if offset:
            return {"items": items, "upto": upto}
        totals = {name: search.count(connection, filters, name) for name in ("confirmed", "unstated")}
        return {
            "items": items, "upto": upto, "totals": totals,
            "suggestions": [] if totals["confirmed"] else search.suggestions(connection, filters),
            "coverage": search.coverage(connection),
        }


@app.get("/api/py/listings/first")
def list_first():
    """The newest openings, the same for everyone, so that the home page can hold them from the start.

    A saved copy may be up to an hour old. The open page then asks at once for new and closed openings.
    """
    with connect() as connection:
        reply = list_newest(connection)
    return JSONResponse(jsonable_encoder(reply), headers={"Cache-Control": "public, s-maxage=60, stale-while-revalidate=3600"})


def list_newest(connection):
    """The start page opens on internships and fresher jobs. See START_FILTERS in web/lib/types.ts."""
    filters = Filters(level="fresher")
    upto = connection.execute("SELECT coalesce(max(id), 1) AS newest FROM listings").fetchone()["newest"]
    return {
        "items": search.find(connection, filters, upto=upto), "upto": upto,
        "unstated": search.find(connection, filters, "unstated", upto=upto),
        "totals": {name: search.count(connection, filters, name) for name in ("confirmed", "unstated")},
        "suggestions": [], "coverage": search.coverage(connection),
    }


@app.get("/api/py/listings/new", dependencies=[limit("search")])
def look_for_changes(
    filters: SearchFilters,
    after: Annotated[int, Query(ge=1)],
    shown: Annotated[str, Query(max_length=1500, pattern=r"^(\d{1,12}(,\d{1,12}){0,99})?$")] = "",
):
    """Tell an open results page how many openings are new, and which of those it shows have closed."""
    with connect() as connection:
        total = search.count(connection, filters, after=after)
        closed = search.closed_among(connection, [int(number) for number in shown.split(",") if number])
    return JSONResponse({"total": total, "closed": closed}, headers={"Cache-Control": SHARED_CACHE if filters.lat is None else "no-store"})


@app.get("/api/py/listings/{listing_id}")
def show_listing(listing_id: int):
    with connect() as connection:
        listing = search.one(connection, listing_id)
    if listing is None:
        raise HTTPException(404, "This listing is no longer available.")
    return listing
