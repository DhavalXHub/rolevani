"""Turn a typed or spoken sentence into filters with rules alone."""
import re
from dataclasses import dataclass, field
from datetime import date
from functools import cache

from rapidfuzz import fuzz, process

from .classify import topics
from .filters import Filters
from .places import city_index, find_cities
from .study import AT_ONCE, GRADUATES, MONTH, STUDY_YEAR, finishing_year, next_month

INTERNSHIP = re.compile(r"\b(interns?|internships?|intenships?|internsip|industrial training|summer training)\b")
JOB = re.compile(r"\b(jobs?|full[- ]?time|placements?|naukri|vacanc(y|ies)|openings? for (a )?job)\b")
FRESHER = re.compile(r"\b(freshers?|fresh graduates?|entry[- ]level|no experience|without experience|graduates?|new grads?|beginners?|0 years?)\b")
EXPERIENCED = re.compile(r"\b(experienced|senior|lead|(\d{1,2})\+? years?( of)? experience)\b")
UNPAID = re.compile(r"\b(unpaid|without stipend)\b")
PAID = re.compile(r"\b(paid|stipend|with (a )?(salary|pay)|paise wali|paisa)\b")
MIN_PAY = re.compile(
    r"(?:(?:above|over|more than|at least|minimum|min|atleast|from|stipend of|>) ?)(?:rs\.?|₹|inr)? ?(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa|l)?\b"
    r"|(?:rs\.?|₹|inr) ?(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa|l)? ?(?:\+|or more|and above|plus)?"
    r"|\b(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa) ?(?:\+|or more|and above|plus|per month|stipend|salary|rupees)?"
)
PAY_CONTEXT = re.compile(r"\b(stipend|salary|pay|paid|package|ctc|lpa|rs|inr|rupees|per month|k)\b|₹|\dk\b")
DISTANCE = re.compile(r"\b(?:within|in|under|upto|up to)? {0,3}(\d{1,3}) {0,3}(?:kms?|kilometers?|kilometres?)\b(?: {0,3}(?:of|from|around))?")
REMOTE = re.compile(r"\b(remote|remotely|work from home|wfh|from home|online|virtual|ghar se)\b")
HYBRID = re.compile(r"\bhybrid\b")
OFFICE = re.compile(r"\b(in[- ]office|on[- ]?site|office based|work from office|wfo|in person)\b")
MONTHS = re.compile(r"\b(?:(?:for|of|upto|up to|under|less than|within) {0,3})?(\d{1,2}|one|two|three|four|five|six)[- ]{0,3}(?:months?|mahine|mahina)\b")
POSTED = (
    (re.compile(r"\b(posted )?(today|last 24 hours|past day|aaj)\b"), 1),
    (re.compile(r"\b(posted )?(this week|last week|past week|last 7 days|recent(ly)?( posted)?)\b"), 7),
    (re.compile(r"\b(posted )?(this month|last month|past month|last 30 days)\b"), 30),
)
START = re.compile(rf"\b(?:(?:start(?:ing|s)?|join(?:ing)?|begin(?:ning)?)(?: in| from| by)?|from|in|for) {MONTH}\b")
POSTED_DAYS = re.compile(r"\b(?:in |from )?(?:the )?(?:last|past) (\d{1,3}) days\b")
SORTS = (
    ("oldest", re.compile(r"\boldest( first)?\b")),
    ("pay", re.compile(r"\b(highest|best|most) (paid|paying|stipend|salary|pay)\b")),
    ("nearest", re.compile(r"\b(nearest|closest)( first| to me)?\b")),
    ("match", re.compile(r"\bbest match(es)?\b")),
    ("newest", re.compile(r"\b(newest|latest|new)( first| ones)?\b")),
)
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
SKILLS = {
    "python", "java", "javascript", "typescript", "react", "angular", "vue", "node", "nodejs", "django", "flask",
    "fastapi", "spring", "sql", "mysql", "postgres", "mongodb", "excel", "tableau", "power bi", "figma", "photoshop",
    "tensorflow", "pytorch", "pandas", "aws", "azure", "gcp", "docker", "kubernetes", "linux", "git", "c++", "c#",
    "golang", "rust", "php", "laravel", "wordpress", "autocad", "solidworks", "matlab", "sap", "tally", "canva",
    "flutter", "kotlin", "swift", "selenium", "spark", "hadoop",
}
FILLER = {
    "a", "about", "all", "also", "am", "an", "and", "any", "are", "around", "at", "based", "be", "between", "can",
    "chahiye", "city", "close", "company", "companies", "do", "dhundo", "dikhao", "find", "for", "from", "get", "give",
    "good", "have", "help", "hello", "hey", "hi", "i", "im", "in", "india", "interested", "is", "it", "job", "just",
    "karo", "ka", "ke", "ki", "ko", "kuch", "like", "list", "looking", "ma", "me", "mein", "mujhe", "mere", "my",
    "near", "nearby", "need", "of", "on", "one", "ones", "only", "opening", "openings", "opportunities",
    "opportunity", "or", "paas", "please", "position", "positions", "pass", "role", "roles", "search", "see", "show",
    "some", "student", "students", "that", "the", "their", "there", "these", "to", "vacancy", "wala", "wale", "wali",
    "want", "which", "with", "within", "work", "would", "you", "field", "domain", "related", "month", "per", "year",
    "after", "chhe", "hai", "hu", "hoon", "batao", "se", "pe", "par", "location", "area", "first", "posted", "than",
    "more", "less", "above", "below", "rupees", "stipend", "salary", "pay", "years", "experience", "anywhere",
    "include", "but", "not", "no", "now", "instead", "make", "change", "them", "those", "ek", "aur", "ya", "sirf",
}
RESET = re.compile(r"\b(start over|clear (all|everything|filters)|reset|new search)\b")
FOLLOW_UP = re.compile(r"^\s*(only|just|sirf|also|and|but|now|instead|make it|change|what about|how about|show only|with|within|in|near|remote|paid|sort|no)\b")
FUZZY_CITY_SCORE = 82
FUZZY_WORD_SCORE = 86


@dataclass
class Parsed:
    filters: Filters
    corrections: dict = field(default_factory=dict)
    unexplained: list = field(default_factory=list)
    said: set = field(default_factory=set)


@cache
def _topic_words():
    """Every query word with its topic, longest first, so "machine learning" is read before "learning"."""
    words = {word: name for name, topic in topics().items() for word in topic["query_words"]}
    return sorted(words.items(), key=lambda item: -len(item[0]))


@cache
def _fuzzy_words():
    single = {word for word, _ in _topic_words() if len(word) >= 5 and " " not in word}
    return sorted(single | {"internship", "internships", "remote", "stipend", "fresher", "engineer", "marketing", "machine", "learning"}
                  | {skill for skill in SKILLS if len(skill) >= 5})


@cache
def _city_names():
    return [name for name in city_index() if len(name) >= 5 and "," not in name]


def _amount(number, unit):
    value = float(number.replace(",", ""))
    unit = (unit or "").rstrip("s")
    return int(value * {"k": 1e3, "thousand": 1e3, "lakh": 1e5, "l": 1e5, "lpa": 1e5}.get(unit, 1)), unit


class _Reader:
    """Holds the text not yet explained, and removes each part as it is understood."""

    def __init__(self, text):
        self.text = f" {text} "

    def take(self, pattern):
        match = pattern.search(self.text)
        if match:
            self.text = f"{self.text[:match.start()]} {self.text[match.end():]}"
        return match


def _correct_spelling(text, corrections):
    """Replace close misspellings of cities and known words. Short words are left alone."""
    known = set(_fuzzy_words()) | FILLER | set(_city_names())
    fixed = []
    for token in text.split():
        bare = token.strip(".,!?")
        if len(bare) < 5 or bare in known or not bare.isalpha() or find_cities(bare):
            fixed.append(token)
            continue
        word = process.extractOne(bare, _fuzzy_words(), scorer=fuzz.ratio, score_cutoff=FUZZY_WORD_SCORE)
        city = process.extractOne(bare, _city_names(), scorer=fuzz.ratio, score_cutoff=FUZZY_CITY_SCORE)
        best = max(filter(None, (word, city)), key=lambda found: found[1], default=None)
        if best:
            corrections[bare] = city_index()[best[0]].name if best is city else best[0]
            fixed.append(best[0])
        else:
            fixed.append(token)
    return " ".join(fixed)


def parse(text, previous=None):
    """Read a sentence. With `previous`, a follow-up such as "only remote ones" changes that search."""
    lowered = re.sub(r"[“”\"!?]", " ", text.lower()).replace("’", "'")
    corrections = {}
    reader = _Reader(_correct_spelling(re.sub(r"[ \t\n]+", " ", lowered), corrections))
    found = {}

    starts_over = bool(reader.take(RESET))
    if match := reader.take(DISTANCE):
        found["km"] = min(500, max(5, int(match.group(1))))
    if match := reader.take(MONTHS):
        found["max_months"] = NUMBER_WORDS.get(match.group(1)) or min(24, max(1, int(match.group(1))))
    today = date.today()
    if match := reader.take(START):
        found["start_month"] = f"{next_month(match.group(1), today):%Y-%m}"
    elif reader.take(AT_ONCE):
        found["start_month"] = f"{today:%Y-%m}"
    if match := reader.take(GRADUATES):
        found["graduation_year"] = int(re.findall(r"20[2-3]\d", match.group())[0])
    elif match := reader.take(STUDY_YEAR):
        found["graduation_year"] = finishing_year(match.group(1), today)
    if match := reader.take(POSTED_DAYS):
        found["posted_within_days"] = min(365, max(1, int(match.group(1))))
    for pattern, days in POSTED:
        if reader.take(pattern):
            found.setdefault("posted_within_days", days)
    for name, pattern in SORTS:
        if reader.take(pattern):
            found.setdefault("sort", name)
    if reader.take(EXPERIENCED):
        found["level"] = "experienced"
    if PAY_CONTEXT.search(reader.text) and (match := reader.take(MIN_PAY)):
        number, unit = next((match.group(i), match.group(i + 1)) for i in (1, 3, 5) if match.group(i))
        amount, unit = _amount(number, unit)
        yearly = unit in {"lakh", "lpa", "l"} or amount >= 100_000
        # The filter is monthly, so a yearly figure is divided by twelve.
        found["min_pay"] = amount // 12 if yearly else amount
        found["paid"] = True
    unpaid = reader.take(UNPAID)
    while reader.take(PAID):
        found["paid"] = not unpaid
    for name, pattern in (("remote", REMOTE), ("hybrid", HYBRID), ("office", OFFICE)):
        while reader.take(pattern):
            found.setdefault("workplace", name)
    while reader.take(INTERNSHIP):
        found["kind"] = "internship"
    while reader.take(JOB):
        found.setdefault("kind", "job")
    if reader.take(FRESHER):
        found["level"] = "fresher"

    cities = find_cities(reader.text)
    if cities:
        found["city"] = cities[0].name
        for name, city in city_index().items():
            if city in cities:
                reader.take(re.compile(rf"(?<![a-z]){re.escape(name)}(?![a-z])"))
    skills = [skill for skill in sorted(SKILLS, key=len, reverse=True)
              if reader.take(re.compile(rf"(?<![a-z0-9+#]){re.escape(skill)}(?![a-z0-9+#])"))]
    if skills:
        found["skills"] = skills[:8]
    for word, name in _topic_words():
        if reader.take(re.compile(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])")):
            found.setdefault("topic", name)

    left = [word for word in re.findall(r"[a-z0-9+#.]+(?:'[a-z]+)?", reader.text)
            if word.strip(".") not in FILLER and len(word.strip(".")) > 1 and not word.isdigit()]
    left = [word.strip(".") for word in left]
    if left:
        found["words"] = " ".join(left)[:120]

    names_role = any(name in found for name in ("topic", "words", "skills", "kind"))
    if previous and not starts_over and (FOLLOW_UP.search(lowered) or not names_role):
        merged = previous.model_dump() | found
        if found.get("workplace") == "remote" and "city" not in found:
            merged |= {"city": None, "lat": None, "lon": None}
        if "city" in found:
            merged |= {"lat": None, "lon": None}
            if "workplace" not in found and merged["workplace"] == "remote":
                merged["workplace"] = None
        filters = Filters(**merged)
    else:
        filters = Filters(**found)
    return Parsed(filters, corrections, left, set(found))
