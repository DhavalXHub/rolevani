"""The profile: facts that the user typed or corrected, and has confirmed."""
import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from .places import city_index, city_label


def _safe_link(value):
    if value and "://" not in value:
        value = f"https://{value}"
    if value and not re.fullmatch(r"https?://[^\s<>\"'@]+\.[^\s<>\"'@]+", value):
        raise ValueError("a link must start with https://")
    return value


def _known_city(value):
    if not value:
        return ""
    city = city_index().get(value.strip().lower())
    if city is None:
        raise ValueError("That place is not in our list. Try the nearest larger city")
    return city_label(city)


Short = Annotated[str, Field(max_length=120)]
Text = Annotated[str, Field(max_length=600)]
Link = Annotated[str, Field(max_length=200), AfterValidator(_safe_link)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Study(Strict):
    course: Short = ""
    school: Short = ""
    end_year: int | None = Field(default=None, ge=1970, le=2040)
    result: Short = ""


class Work(Strict):
    role: Short = ""
    organisation: Short = ""
    dates: Short = ""
    details: Text = ""


class Project(Strict):
    name: Short = ""
    details: Text = ""
    link: Link = ""


class Facts(Strict):
    full_name: Short = ""
    email: Annotated[str, Field(max_length=200, pattern=r"^$|^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$")] = ""
    phone: Annotated[str, Field(max_length=20, pattern=r"^[+\d ()-]*$")] = ""
    city: Annotated[str, Field(max_length=80), AfterValidator(_known_city)] = ""
    linkedin: Link = ""
    github: Link = ""
    website: Link = ""
    skills: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=40)
    studies: list[Study] = Field(default_factory=list, max_length=6)
    work: list[Work] = Field(default_factory=list, max_length=10)
    projects: list[Project] = Field(default_factory=list, max_length=10)
    years_of_experience: float | None = Field(default=None, ge=0, le=50)
    available_from: Short = ""
    level: Literal["student", "fresher", "experienced"] | None = None
    wants_paid_only: bool = False


# Links, addresses and numbers of ten digits or more. "B.Com", "ASP.NET" and "2023 - 2024" are not contact details.
CONTACT = re.compile(
    r"(?:https?://|www\.)\S+|\S{1,64}@\S{1,80}|\b[\w-]{1,60}\.[a-z]{2,6}/\S+|"
    r"\b(?!(?:socket|draw|asp|ado)\.)[\w-]{3,60}\.(?-i:com|in|io|dev|org|net|co|me|app)\b|"
    r"(?<!\d)\+?(?:\d[ -]{0,2}){9,14}\d", re.I)


def citable(facts: Facts) -> dict[str, str]:
    """Return the facts a draft may use, each with an id. Contact details stay out, so no model sees them."""
    entries = {f"skill-{i}": f"Skill: {skill}" for i, skill in enumerate(facts.skills, 1)}
    for i, study in enumerate(facts.studies, 1):
        parts = [study.course, study.school, str(study.end_year or ""), study.result]
        entries[f"study-{i}"] = "Education: " + ", ".join(filter(None, parts))
    for i, work in enumerate(facts.work, 1):
        entries[f"work-{i}"] = "Work: " + ", ".join(filter(None, [work.role, work.organisation, work.dates])) + f". {work.details}"
    for i, project in enumerate(facts.projects, 1):
        entries[f"project-{i}"] = f"Project: {project.name}. {project.details}"
    if facts.city:
        entries["city"] = f"Lives in {facts.city}"
    if facts.available_from:
        entries["available"] = f"Available from {facts.available_from}"
    tidy = {key: " ".join(CONTACT.sub(" ", value).split()) for key, value in entries.items()}
    # An entry that was added and left empty says nothing, such as "Work: .".
    return {key: value for key, value in tidy.items() if re.search(r"\w", value.partition(":")[2] if ":" in value else value)}
