"""Read a resume. The file is treated as hostile: checked, capped, and opened in a separate short-lived process."""
import re
import subprocess
import sys

from pydantic import ValidationError

from .places import find_cities
from .profile import Facts
from .skills import find_skills

MAX_BYTES = 2 * 1024 * 1024
MAX_PAGES = 6
MAX_CHARACTERS = 30_000
SECONDS = 10

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,5}")
PHONE = re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)")
LINK = re.compile(r"(?:https?://)?(?:www\.)?((linkedin\.com/in|github\.com)/[\w%.-]+)", re.I)
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
PERIOD = re.compile(r"\b(?:19|20)\d{2}\s?(?:-|–|to)\s?(?:(?:19|20)?\d{2}|present|now)\b|\b(?:19|20)\d{2}\b", re.I)
RESULT = re.compile(r"\b(?:cgpa|gpa|percentage)\b\D{0,5}\d{1,2}(?:\.\d+)?(?:\s*/\s*\d+)?|\b\d{2}(?:\.\d+)?\s?%", re.I)
SCHOOL = re.compile(r"\b(university|college|institute|school|academy|iit|nit|iiit|vidyalaya|polytechnic)\b", re.I)
COURSE = re.compile(r"\b(b\.?\s?tech|b\.?e\b|m\.?\s?tech|b\.?sc|m\.?sc|bca|mca|bba|mba|b\.?com|m\.?com|b\.?a\b|bachelor|master|diploma|ph\.?d|hsc|ssc|class (?:x|xii|10|12)|1[02]th)", re.I)
HEADINGS = {
    "studies": ("education", "academic details", "academic background", "qualifications", "academics"),
    "work": ("experience", "work experience", "internships", "internship", "professional experience", "employment", "internship experience"),
    "projects": ("projects", "academic projects", "personal projects", "key projects"),
    "skills": ("skills", "technical skills", "key skills", "core skills", "skills and tools"),
    "other": ("certifications", "certificates", "achievements", "awards", "hobbies", "interests", "languages", "summary",
              "objective", "profile", "about me", "publications", "activities", "extracurricular activities", "references",
              "positions of responsibility", "declaration", "contact"),
}
SECTION_OF = {name: section for section, names in HEADINGS.items() for name in names}


class ResumeError(ValueError):
    pass


def extract_text(content: bytes) -> str:
    if len(content) > MAX_BYTES:
        raise ResumeError("The file is larger than 2 MB. Export a smaller PDF and try again.")
    if not content.startswith(b"%PDF-"):
        raise ResumeError("That is not a PDF file. Export your resume as a PDF and try again.")
    try:
        reader = subprocess.run([sys.executable, "-m", "rolevani.pdf_text"], input=content, capture_output=True,
                                timeout=SECONDS, check=False)
    except subprocess.TimeoutExpired as error:
        raise ResumeError("The PDF took too long to read. Export it again as a simple PDF.") from error
    if reader.returncode == 3:
        raise ResumeError(f"The PDF has more than {MAX_PAGES} pages. Upload your resume only.")
    if reader.returncode != 0:
        raise ResumeError("The PDF could not be read. It may be damaged or locked with a password.")
    text = reader.stdout.decode("utf-8", "replace")[:MAX_CHARACTERS]
    if len(text.strip()) < 40:
        raise ResumeError("No text was found in the PDF. It may be a scan. Type your details instead.")
    return text


def suggest_facts(text: str) -> Facts:
    """Suggest profile fields with fixed rules. Nothing here is used until the user has confirmed it."""
    lines = [" ".join(line.split()).strip("•●▪◦-–* ") for line in text.splitlines()]
    lines = [line for line in lines if line]
    sections: dict[str, list[str]] = {"top": []}
    current = "top"
    for line in lines:
        heading = SECTION_OF.get(line.lower().strip(":").replace("&", "and"))
        if heading:
            current = heading
        sections.setdefault(current, []).append(line) if not heading else sections.setdefault(current, [])
    top = " ".join(sections["top"])[:600]
    links = {match.group(2).split(".")[0].lower(): f"https://{match.group(1)}" for match in LINK.finditer(text)}
    email, phone = EMAIL.search(text), PHONE.search(text)
    cities = find_cities(top)
    found = {
        "full_name": _name(sections["top"]),
        "email": email.group() if email else "",
        "phone": phone.group() if phone else "",
        "city": cities[0].name if cities else "",
        "linkedin": links.get("linkedin", ""),
        "github": links.get("github", ""),
        "skills": find_skills(LINK.sub(" ", text))[:40],
        "studies": _studies(sections.get("studies", [])),
        "work": _entries(sections.get("work", []), "role"),
        "projects": _entries(sections.get("projects", []), "name"),
    }
    return _valid(found)


def _valid(found):
    """Drop a suggested field that breaks the profile's own rules, and keep the rest."""
    while True:
        try:
            return Facts.model_validate(found)
        except ValidationError as error:
            bad = {part["loc"][0] for part in error.errors()} & found.keys()
            if not bad:
                raise
            found = {name: value for name, value in found.items() if name not in bad}


def _name(lines):
    for line in lines[:4]:
        words = line.split()
        if 1 < len(words) <= 4 and all(re.fullmatch(r"[A-Za-z.'-]+", word) for word in words):
            return line.title() if line.isupper() else line
    return ""


def _studies(lines):
    studies = []
    for line in lines:
        starts = COURSE.search(line)
        if starts or not studies:
            studies.append({})
        study, years = studies[-1], YEAR.findall(line)
        if starts:
            study.setdefault("course", _without_details(line))
        if SCHOOL.search(line):
            study.setdefault("school", _without_details(line))
        if years:
            study["end_year"] = max(map(int, years))
        if result := RESULT.search(line):
            study.setdefault("result", result.group())
    return [study for study in studies if study.get("course") or study.get("school")][:6]


def _without_details(line):
    """Remove the years and the result, which have their own fields."""
    line = PERIOD.sub(" ", RESULT.sub(" ", line))
    return re.sub(r"\s+", " ", line).strip(" ,;:|()-–")[:120]


def _entries(lines, title):
    """Split a section into entries. A short line without a full stop starts a new one."""
    entries = []
    for line in lines:
        if not entries or (len(line) <= 90 and not line.endswith(".") and entries[-1]["details"]):
            entries.append({title: line[:120], "details": ""})
        else:
            entries[-1]["details"] = f"{entries[-1]['details']} {line}".strip()[:600]
    return entries[:10]
