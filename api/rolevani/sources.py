"""One adapter per job source. Each turns a feed into RawListing records."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class RawListing:
    external_id: str
    company: str
    title: str
    description: str
    listing_url: str
    apply_url: str
    locations: list[str] = field(default_factory=list)
    country: str = ""
    remote: bool = False
    workplace: str = ""
    employment_type: str = ""
    pay: str | None = None
    posted_at: datetime | None = None
    deadline_at: datetime | None = None
    expires_at: datetime | None = None
    detail_url: str | None = None


@dataclass(frozen=True)
class Source:
    url: str
    read: Callable[[object, str], list[RawListing]]
    label: str
    minutes_between_checks: int = 60
    page_size: int | None = None
    read_detail: Callable[[dict, RawListing], None] | None = None
    # Search feeds: each query is read page by page up to its limit, and may miss listings that are
    # still open. A missing listing is therefore asked for by itself before it is closed.
    queries: tuple[tuple[str, int], ...] = ()
    single_url: str | None = None
    is_aggregator: bool = False


def parse_time(value):
    if not value:
        return None
    if isinstance(value, int | float):
        return datetime.fromtimestamp(value / 1000, UTC)
    parsed = datetime.fromisoformat(value.replace(" UTC", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def read_greenhouse(data, company):
    listings = []
    for job in data["jobs"]:
        ranges = [
            f"{pay.get('title') or 'Pay'}: {pay['min_cents'] / 100:,.0f} - {pay['max_cents'] / 100:,.0f} "
            f"{pay['currency_type']}"  # The feed does not say for which period.
            for pay in job.get("pay_input_ranges") or []
        ]
        listings.append(RawListing(
            external_id=str(job["id"]),
            company=job.get("company_name") or company,
            title=job["title"],
            description=job.get("content") or "",
            listing_url=job["absolute_url"],
            apply_url=job["absolute_url"],
            locations=[(job.get("location") or {}).get("name") or ""],
            pay=ranges[0] if ranges else None,
            posted_at=parse_time(job.get("first_published")),
            deadline_at=parse_time(job.get("application_deadline")),
        ))
    return listings


def read_lever(data, company):
    listings = []
    for job in data:
        categories = job.get("categories") or {}
        lists = "".join(f"<h3>{part['text']}</h3><ul>{part['content']}</ul>" for part in job.get("lists") or [])
        salary = job.get("salaryRange") or {}
        listings.append(RawListing(
            external_id=job["id"],
            company=company,
            title=job["text"],
            description=f"{job.get('description') or ''}{lists}{job.get('additional') or ''}",
            listing_url=job["hostedUrl"],
            apply_url=job["applyUrl"],
            locations=categories.get("allLocations") or [categories.get("location") or ""],
            country=job.get("country") or "",
            remote=job.get("workplaceType") == "remote",
            workplace=job.get("workplaceType") or "",
            employment_type=categories.get("commitment") or "",
            pay=f"{salary['min']} - {salary['max']} {salary['currency']} {salary.get('interval', '')}" if salary else None,
            posted_at=parse_time(job.get("createdAt")),
        ))
    return listings


def read_ashby(data, company):
    listings = []
    for job in data["jobs"]:
        if not job.get("isListed", True):
            continue
        address = (job.get("address") or {}).get("postalAddress") or {}
        country = address.get("addressCountry") or ""
        others = [place.get("location") or "" for place in job.get("secondaryLocations") or []]
        listings.append(RawListing(
            external_id=job["id"],
            company=company,
            title=job["title"],
            description=job.get("descriptionHtml") or "",
            listing_url=job["jobUrl"],
            apply_url=job.get("applyUrl") or job["jobUrl"],
            locations=[job.get("location") or "", *others],
            # For a remote job this is the office's address, which does not say where the person must be.
            country="" if job.get("isRemote") and country not in {"IN", "India"} else country,
            remote=bool(job.get("isRemote")),
            workplace=job.get("workplaceType") or "",
            employment_type=job.get("employmentType") or "",
            pay=(job.get("compensation") or {}).get("compensationTierSummary"),
            posted_at=parse_time(job.get("publishedAt")),
        ))
    return listings


def read_smartrecruiters(data, company):
    listings = []
    for job in data["content"]:
        place = job.get("location") or {}
        url = f"https://jobs.smartrecruiters.com/{job['company']['identifier']}/{job['id']}"
        listings.append(RawListing(
            external_id=job["id"],
            company=job["company"].get("name") or company,
            title=job["name"],
            description="",
            listing_url=url,
            apply_url=url,
            locations=[place.get("fullLocation") or ", ".join(filter(None, [place.get("city"), place.get("region")]))],
            country=place.get("country") or "",
            remote=bool(place.get("remote")),
            workplace="remote" if place.get("remote") else "hybrid" if place.get("hybrid") else "",
            employment_type=(job.get("typeOfEmployment") or {}).get("label") or "",
            posted_at=parse_time(job.get("releasedDate")),
            detail_url=f"https://api.smartrecruiters.com/v1/companies/{job['company']['identifier']}/postings/{job['id']}",
        ))
    return listings


def read_smartrecruiters_detail(data, listing):
    sections = (data.get("jobAd") or {}).get("sections") or {}
    listing.description = "".join(
        f"<h3>{part.get('title') or ''}</h3>{part['text']}" for part in sections.values() if part.get("text")
    )
    listing.listing_url = data.get("postingUrl") or listing.listing_url
    listing.apply_url = data.get("applyUrl") or listing.apply_url


def read_workable(data, company):
    listings = []
    for job in data["jobs"]:
        places = job.get("locations") or [job]
        listings.append(RawListing(
            external_id=job["shortcode"],
            company=data.get("name") or company,
            title=job["title"],
            description=job.get("description") or "",
            listing_url=job["url"],
            apply_url=job.get("application_url") or job["url"],
            locations=[", ".join(filter(None, [place.get("city"), place.get("region"), place.get("country")]))
                       for place in places],
            country="IN" if any(place.get("countryCode") == "IN" for place in places) else places[0].get("countryCode") or "",
            remote=bool(job.get("telecommuting")),
            workplace="remote" if job.get("telecommuting") else "",
            employment_type=job.get("employment_type") or "",
            posted_at=parse_time(job.get("published_on")),
        ))
    return listings


def read_recruitee(data, company):
    return [
        RawListing(
            external_id=str(job["id"]),
            company=job.get("company_name") or company,
            title=job["title"],
            description=f"{job.get('description') or ''}{job.get('requirements') or ''}",
            listing_url=job["careers_url"],
            apply_url=job.get("careers_apply_url") or job["careers_url"],
            locations=[job.get("location") or ""],
            country=job.get("country_code") or "",
            remote=bool(job.get("remote")),
            workplace="remote" if job.get("remote") else "hybrid" if job.get("hybrid") else "",
            employment_type=job.get("employment_type_code") or "",
            posted_at=parse_time(job.get("published_at")),
        )
        for job in data["offers"] if job.get("status", "published") == "published"
    ]


def read_remotive(data, company):
    return [
        RawListing(
            external_id=str(job["id"]),
            company=job["company_name"],
            title=job["title"],
            description=job.get("description") or "",
            listing_url=job["url"],
            apply_url=job["url"],
            locations=[job.get("candidate_required_location") or ""],
            remote=True,
            workplace="remote",
            employment_type=(job.get("job_type") or "").replace("_", " "),
            pay=job.get("salary") or None,
            posted_at=parse_time(job.get("publication_date")),
        )
        for job in data["jobs"]
    ]


HIMALAYAS_PERIODS = {"annual": "per year", "monthly": "per month", "hourly": "per hour", "weekly": "per week"}


def read_himalayas(data, company):
    listings = []
    for job in data["jobs"]:
        pay = None
        if job.get("minSalary"):
            high = job.get("maxSalary") or job["minSalary"]
            period = HIMALAYAS_PERIODS.get(job.get("salaryPeriod"), "")
            pay = f"{job['minSalary']:,} - {high:,} {job.get('currency') or ''} {period}".strip()
        listings.append(RawListing(
            external_id=job["guid"].removeprefix("https://himalayas.app/companies/"),
            company=job["companyName"],
            title=job["title"],
            description=job.get("description") or "",
            listing_url=job["guid"],
            # Its terms require this link to be used unchanged.
            apply_url=job["applicationLink"],
            locations=["Remote - India" if "India" in (job.get("locationRestrictions") or []) else "Remote"],
            remote=True,
            workplace="remote",
            employment_type=job.get("employmentType") or "",
            pay=pay,
            posted_at=parse_time(job["pubDate"] * 1000 if job.get("pubDate") else None),
            expires_at=parse_time(job["expiryDate"] * 1000 if job.get("expiryDate") else None),
        ))
    return listings


HIMALAYAS_SEARCH = "https://himalayas.app/jobs/api/search?country=IN&sort=recent&{query}&page={page}"

SOURCES = {
    "greenhouse": Source("https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true&pay_transparency=true",
                         read_greenhouse, "Greenhouse"),
    "lever": Source("https://api.lever.co/v0/postings/{slug}?mode=json", read_lever, "Lever"),
    "ashby": Source("https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true",
                    read_ashby, "Ashby"),
    "smartrecruiters": Source(
        "https://api.smartrecruiters.com/v1/companies/{slug}/postings?country=in&limit=100&offset={offset}",
        read_smartrecruiters, "SmartRecruiters", page_size=100, read_detail=read_smartrecruiters_detail),
    "workable": Source("https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true", read_workable, "Workable"),
    "recruitee": Source("https://{slug}.recruitee.com/api/offers/", read_recruitee, "Recruitee"),
    # Remotive asks for about four requests a day.
    "remotive": Source("https://remotive.com/api/remote-jobs", read_remotive, "Remotive", minutes_between_checks=360,
                       is_aggregator=True),
    "himalayas": Source(
        HIMALAYAS_SEARCH, read_himalayas, "Himalayas", minutes_between_checks=180, is_aggregator=True,
        queries=(("employment_type=Intern", 20), ("seniority=Entry-level", 45), ("exclude_worldwide=true", 25)),
        single_url="https://himalayas.app/jobs/api/companies/{external_id}"),
}
