"""The public API. Every route is under /api/py."""
import asyncio
import json
import logging
import time
import uuid
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from rolevani import search
from rolevani.classify import topics
from rolevani.collect import live_check
from rolevani.db import connect
from rolevani.filters import Filters
from rolevani.parse import parse
from rolevani.places import city_index

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
log = logging.getLogger("rolevani")
logging.basicConfig(level=logging.INFO, format="%(message)s")

SHARED_CACHE = "public, max-age=0, s-maxage=60, stale-while-revalidate=120"


@app.middleware("http")
async def record_request(request: Request, call_next):
    request_id, started = uuid.uuid4().hex[:12], time.monotonic()
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except Exception:
        log.exception(json.dumps({"request": request_id, "path": request.url.path, "status": 500}))
        response = JSONResponse({"detail": "Something went wrong on our side. Please try again.", "request_id": request_id}, 500)
    response.headers["X-Request-Id"] = request_id
    response.headers.setdefault("Cache-Control", "no-store")
    # The query is left out because searches can be personal.
    log.info(json.dumps({"request": request_id, "method": request.method, "path": request.url.path,
                         "status": response.status_code, "ms": round((time.monotonic() - started) * 1000)}))
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    fields = sorted({str(part["loc"][-1]) for part in error.errors()})
    return JSONResponse({"detail": f"Check these values: {', '.join(fields)}.", "request_id": request.state.request_id}, 422)


def read_filters(filters: Annotated[str, Query(max_length=2000)] = "{}"):
    try:
        return Filters.model_validate_json(filters)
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


@app.post("/api/py/understand")
def understand(sentence: Sentence):
    parsed = parse(sentence.text, sentence.previous)
    topic = parsed.filters.topic
    return {
        "filters": parsed.filters,
        "corrections": parsed.corrections,
        "unexplained": parsed.unexplained,
        "topic_includes": topics()[topic]["title_words"] if topic else [],
    }


@app.get("/api/py/topics")
def list_topics():
    return JSONResponse([{"id": name, "label": topic["label"]} for name, topic in topics().items()],
                        headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/py/cities")
def list_cities():
    return JSONResponse(sorted({city.name for city in city_index().values()}),
                        headers={"Cache-Control": "public, max-age=86400"})


@app.post("/api/py/listings/check")
def check_sources(filters: Filters):
    """Recheck the sources behind this search that were last read more than ten minutes ago."""
    with connect() as connection:
        return asyncio.run(live_check(connection, search.relevant_feeds(connection, filters)))


@app.get("/api/py/listings")
def list_listings(
    filters: SearchFilters,
    section: Annotated[str, Query(pattern="^(confirmed|unstated)$")] = "confirmed",
    offset: Annotated[int, Query(ge=0, le=search.MAX_OFFSET)] = 0,
    upto: Annotated[int | None, Query(ge=1)] = None,
):
    with connect() as connection:
        if upto is None:
            upto = connection.execute("SELECT coalesce(max(id), 1) AS newest FROM listings").fetchone()["newest"]
        items = search.find(connection, filters, section, offset, upto)
        if offset:
            return {"items": items, "upto": upto}
        totals = {name: search.count(connection, filters, name) for name in ("confirmed", "unstated")}
        return {
            "items": items, "upto": upto, "totals": totals,
            "suggestions": [] if totals["confirmed"] else search.suggestions(connection, filters),
            "coverage": search.coverage(connection),
        }


@app.get("/api/py/listings/new")
def count_new(filters: SearchFilters, after: Annotated[int, Query(ge=1)]):
    with connect() as connection:
        total = search.count(connection, filters, after=after)
    return JSONResponse({"total": total}, headers={"Cache-Control": SHARED_CACHE})


@app.get("/api/py/listings/{listing_id}")
def show_listing(listing_id: int):
    with connect() as connection:
        listing = search.one(connection, listing_id)
    if listing is None:
        raise HTTPException(404, "This listing is no longer available.")
    return listing
