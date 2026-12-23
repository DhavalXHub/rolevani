"""Turn a typed or spoken sentence into filters with rules alone."""
import re
from dataclasses import dataclass, field
from datetime import date
from functools import cache

from rapidfuzz import fuzz, process

from .classify import topics
from .filters import MAX_PAY, Filters
from .places import city_index, city_label, find_cities, state_index
from .study import AT_ONCE, GRADUATES, MONTH, STUDY_YEAR, finishing_year, next_month

INTERNSHIP = re.compile(r"\b(interns?|internships?|intenships?|internsip|industrial training|summer training)\b")
JOB = re.compile(r"\b(jobs?|full[- ]?time|placements?|naukri|vacanc(y|ies)|openings? for (a )?job)\b")
FRESHER = re.compile(r"\b(freshers?|fresh graduates?|entry[- ]level|no experience|without experience|graduates?|new grads?|beginners?|0 years?)\b")
LITTLE_EXPERIENCE = re.compile(r"\b(?:[01]|zero|one) ?(?:(?:-|to) ?\d ?)?\+? years?(?: of)? experience\b")
# "Bina" is Hindi for "without", and also a town.
NO_EXPERIENCE = re.compile(r"\b(?:bina|without any|with no) (?:kisi )?(?:experience|anubhav)(?: ke)?\b")
EXPERIENCED = re.compile(r"\b(experienced|senior|lead(?!s? gen)|(\d{1,2})\+? years?( of)? experience)\b")
UNPAID = re.compile(r"\b((?<!not )unpaid|without stipend)\b")
PAID = re.compile(r"\b(not unpaid|paid|stipend|gives? money|pays? money|earn money|with (a )?(salary|pay)|paise wali|paisa)\b")
MIN_PAY = re.compile(
    r"(?:(?:above|over|more than|at least|minimum|min|atleast|from|stipend of|paying|pays|>) ?){1,2}(?:rs\.?|₹|inr)? ?(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa|l)?\b"
    r"|(?:rs\.?|₹|inr) ?(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa|l)? ?(?:\+|or more|and above|plus)?"
    r"|\b(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa) ?(?:\+|or more|and above|plus|per month|stipend|salary|rupees)?"
    # "20000 se zyada" means more than 20,000.
    r"|\b(\d[\d,]{0,11}(?:\.\d{1,2})?) ?(k|thousand|lakhs?|lpa)? ?(?:se (?:zyada|jyada|upar)|or more|and above|plus)\b"
    # "stipend 10000" and "15000 stipend".
    r"|\b(?:stipend|salary|package|pay)(?: is| of)? (\d[\d,]{3,11}) ?(k|thousand|lakhs?|lpa)?\b"
    r"|\b(\d[\d,]{3,11}) ?(k|thousand|lakhs?|lpa)? ?(?:per month|a month|monthly|pm|stipend|salary|rupees|package)\b"
)
# There is no filter for the most someone wants to be paid, so this is only reported as not used.
MOST_PAY = re.compile(r"\b(?:below|under|less than|up ?to|maximum|max) ?(?:rs\.?|₹|inr)? ?(?:\d[\d,]{3,11}|\d{1,3} ?(?:k|thousand|lakhs?|lpa))\b(?: (?:per month|a month))?")
# A large number after "above" is pay even when no pay word is said.
BARE_PAY = re.compile(r"\b(?:above|over|more than|at ?least|minimum|min) ?\d[\d,]{3,}\b")
PER_MONTH = re.compile(r"\b(per month|a month|monthly|every month|p\.?m\.?|mahina|mahine)\b")
PAY_CONTEXT = re.compile(r"\b(stipend|salary|pay|paid|paying|pays|package|ctc|lpa|lakhs?|per annum|rs|inr|rupees|thousand|per month|a month|monthly|k)\b|₹|\dk\b")
DISTANCE = re.compile(r"\b(?:within|in|under|upto|up to)? {0,3}(\d{1,3}) {0,3}(?:kms?|kilometers?|kilometres?)\b(?: {0,3}(?:of|from|around))?")
REMOTE = re.compile(r"\b(remote|remotely|work from home|wfh|from home|online|virtual|ghar se)\b")
# Joins a place and "remote" as two choices: "Ahmedabad or remote", "remote, or else in Ahmedabad", "Ahmedabad and also remote".
EITHER = re.compile(r"\b(?:or|ya|either|otherwise|else)\b|/")
# These may follow "or": "remote or an office job in Ahmedabad". A field may not: "Pune, ML or AI, remote".
CHOICE_NOUNS = re.compile(r"interns?|internships?|jobs?|hybrid|office|on-?site|person|in-?office|else|even|maybe")
JOINERS = {"and", "aur", "also", "plus", "as", "&", ","}
AFTER_JOINER = JOINERS | {"well", "even", "in", "at", "from", "near"}
ALSO = re.compile(r"^\s*(or|also|and|include|including|plus|ya|aur)\b")
HYBRID = re.compile(r"\bhybrid\b")
OFFICE = re.compile(r"\b(in[- ]office|on[- ]?site|office based|work from office|wfo|in person)\b")
MONTHS = re.compile(r"\b(?:(?:for|of|upto|up to|under|less than|within) {0,3})?(\d{1,2}|one|two|three|four|five|six|ek|do|teen|char|chaar|paanch|chhe)[- ]{0,3}(?:months?|mahine|mahina)\b")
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
JS = re.compile(r"\b(react|node|next|vue|angular|express)[ .]?js\b")
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "chhe": 6}
TENS = {"seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty five": 25,
        "thirty": 30, "forty": 40, "fifty": 50, "das": 10, "pandrah": 15, "bees": 20, "pachees": 25, "tees": 30, "pachas": 50}
# Speech gives "ten thousand" and Hindi gives "das hazar". Both become "10 thousand".
SPOKEN_AMOUNT = re.compile(r"\b(" + "|".join(sorted(NUMBER_WORDS | TENS, key=len, reverse=True)) + r"|\d{1,3}) (thousand|hazaar|hazar|hajar|lakhs?)\b")
SKILLS = {
    "python", "java", "javascript", "typescript", "react", "angular", "vue", "node", "node.js", "next.js", "express", "django", "flask",
    "fastapi", "spring", "sql", "mysql", "postgres", "mongodb", "excel", "tableau", "power bi", "figma", "photoshop",
    "tensorflow", "pytorch", "pandas", "aws", "azure", "gcp", "docker", "kubernetes", "linux", "git", "c++", "c#",
    "golang", "rust", "php", "laravel", "wordpress", "autocad", "solidworks", "matlab", "sap", "tally", "canva",
    "kotlin", "swift", "selenium", "spark", "hadoop",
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
    "kaam", "koi", "achhi", "achha", "liye", "nayi", "naya", "naye", "zyada", "jyada", "upar", "kam", "using", "use",
    "learn", "where", "what", "how", "sort", "by", "short", "paying", "pays", "summer", "winter", "systems",
    "annum", "available", "currently", "best", "top", "real", "right", "tell", "if", "has", "will", "should", "could",
    "include", "karna", "karni", "karne", "chahta", "chahte", "chahti", "but", "not", "no", "now", "instead", "make", "change", "them", "those", "ek", "aur", "ya", "sirf",
    # Small talk, mostly from spoken requests.
    "i'm", "i'd", "i'll", "i've", "it's", "that's", "let's", "let", "ok", "okay", "so", "well", "um", "uh", "as", "either", "else",
    "maybe", "must", "located", "situated", "preferred", "preferably", "prefer", "possible", "possibly", "ideally", "suitable",
    "suggest", "recommend", "searching", "seeking", "wanted", "wants", "wanting", "trying", "try", "getting", "got", "offer", "offers",
    "offering", "provide", "provides", "providing", "kindly", "thanks", "thank", "actually", "basically", "really", "very",
    "something", "someone", "somewhere", "anything", "whatever", "whichever", "who", "whose", "when", "then", "even", "may",
    "might", "shall", "been", "being", "was", "were", "had", "did", "does", "doing", "done", "going", "go", "into", "such", "each",
    "every", "other", "both", "this", "they", "we", "us", "our", "your", "its", "he", "she", "his", "her", "because", "since", "while",
    "look", "apply", "applying", "options", "option", "kind", "type", "types", "details",
    "say", "said", "called", "know", "think", "hoping", "hope", "wish", "love", "gives", "giving", "side", "person", "people",
}
# These say nothing more once the field is known: "sales executive", "data entry operator".
ANY_ROLE = {"manager", "executive", "operator", "associate", "assistant", "trainee", "specialist", "officer", "professional", "expert",
            "engineer", "engineering", "designer", "staff"}
GENERAL_WORDS = {"developer", "programmer", "coding", "engineering"}
# "IT" is a field here, but "it" is also an ordinary word.
IT = re.compile(r"\b(information technology|it(?= (?:jobs?|interns?|internships?|sector|companies|company|field|freshers?|roles?|industry|openings?)\b))\b")
# "3-5 lpa" asks for at least 3.
PAY_RANGE = re.compile(r"\b(\d[\d,.]{0,11}) ?(k|thousand|lakhs?|lpa)? ?(?:-|–|to) ?(?:rs\.?|₹)? ?\d[\d,.]{0,11} ?(k|thousand|lakhs?|lpa)\b")
NEAR_ME = re.compile(r"\b(near ?by|(near|around|close to) me|in my (area|city)|mere paas|near)\s*$|\b(near|around|close to) me\b")
NOT_WANTED = re.compile(r"\b(?:not(?! unpaid)|except|excluding|other than|but not) (?:in |for |from |a |an )?[a-z]+\b")
RESET = re.compile(r"\b(start over|clear (all|everything|filters)|reset|new search)\b")
FOLLOW_UP = re.compile(r"^\s*(only|just|sirf|also|or|ya|aur|include|and|but|now|instead|make it|change|what about|how about|show only|within|sort)\b")
MAYBE_FOLLOW_UP = re.compile(r"^\s*(with|in|near|remote|paid|no)\b")
# Words that look like a small town's name but are not one, such as "manager" and Maner.
JOB_WORDS = {
    "manager", "management", "developer", "designer", "engineer", "engineering", "executive", "associate", "analyst",
    "assistant", "officer", "trainee", "scientist", "mahine", "mahina", "months", "month", "entry", "computer",
    "business", "science", "student", "company", "startup", "startups", "teacher", "teaching", "writer", "writing",
    "driver", "nurse", "doctor", "pharmacy", "banking", "government", "private", "travel", "tourism", "fashion",
    "hotel", "medical", "hospital", "sports", "music", "media", "editor", "editing", "learning", "skills", "without",
    "training", "certificate", "college", "school", "summer", "winter", "after", "before", "starting", "january",
    "february", "march", "april", "august", "september", "october", "november", "december", "final", "third",
}
FUZZY_CITY_SCORE = 82
# Only larger cities are guessed from a misspelling. Smaller ones must be typed correctly.
FUZZY_CITIES = 400
FUZZY_WORD_SCORE = 86


@dataclass
class Parsed:
    filters: Filters
    corrections: dict = field(default_factory=dict)
    unexplained: list = field(default_factory=list)
    # Understood, but there is no filter for it, so a model could not help either.
    unused: list = field(default_factory=list)


@cache
def _topic_words():
    """Every query word with its topic, longest first, so "machine learning" is read before "learning".

    Words that fit several fields come last, so "cloud developer" is read as cloud.
    """
    words = {word: name for name, topic in topics().items() for word in topic["query_words"]}
    return sorted(words.items(), key=lambda item: (item[0] in GENERAL_WORDS, -len(item[0])))


@cache
def _fuzzy_words():
    single = {part for word, _ in _topic_words() for part in word.split() if len(part) >= 5}
    return sorted(single | {"internship", "internships", "remote", "stipend", "fresher", "engineer", "marketing", "machine", "learning"}
                  | {skill for skill in SKILLS if len(skill) >= 5})


@cache
def _city_names():
    names = [name for name in city_index() if len(name) >= 5 and "," not in name]
    largest = {city.name for city in sorted(set(city_index().values()), key=lambda city: -city.population)[:FUZZY_CITIES]}
    return [name for name in names if city_index()[name].name in largest]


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
    known = set(_fuzzy_words()) | FILLER | JOB_WORDS | set(_city_names())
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


def _is_either(text, names):
    """Say whether a sentence offers one of these places and remote work as two choices, by the words between them."""
    for remote in REMOTE.finditer(text):
        for name in names:
            for place in re.finditer(rf"(?<![a-z]){re.escape(name)}(?![a-z])", text):
                between = text[place.end():remote.start()] if place.end() <= remote.start() else text[remote.end():place.start()]
                *_, last = EITHER.split(between)
                if EITHER.search(between) and all(word in FILLER or CHOICE_NOUNS.fullmatch(word) for word in re.findall(r"[a-z-]+", last)):
                    return True
                joined = between.replace(",", " , ").split()
                if joined and joined[0] in JOINERS and AFTER_JOINER.issuperset(joined):
                    return True
    return False


def _spoken_amount(match):
    number, unit = match.groups()
    return f"{(NUMBER_WORDS | TENS).get(number, number)} {unit if unit.startswith('lakh') else 'thousand'}"


def parse(text, previous=None):
    """Read a sentence. With `previous`, a follow-up such as "only remote ones" changes that search."""
    lowered = re.sub(r"[“”\"!?]", " ", text.lower()).replace("’", "'")
    lowered = SPOKEN_AMOUNT.sub(_spoken_amount, lowered)
    lowered = PAY_RANGE.sub(lambda match: f"{match.group(1)} {match.group(2) or match.group(3)}", IT.sub("software", lowered))
    # Speech often spells it out.
    lowered = re.sub(r"\ba\.? ?i\.?(?= |$)", "ai", lowered)
    corrections = {}
    lowered = JS.sub(lambda match: match.group(1) + (".js" if match.group(1) in {"node", "next"} else ""), lowered)
    reader = _Reader(_correct_spelling(re.sub(r"[ \t\n]+", " ", lowered), corrections))
    found = {}
    sentence = reader.text

    starts_over = bool(reader.take(RESET))
    refused = reader.take(NOT_WANTED)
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
    if reader.take(NO_EXPERIENCE) or reader.take(LITTLE_EXPERIENCE):
        found["level"] = "fresher"
    elif reader.take(EXPERIENCED):
        found["level"] = "experienced"
    most_pay = reader.take(MOST_PAY)
    if (PAY_CONTEXT.search(reader.text) or BARE_PAY.search(reader.text)) and (match := reader.take(MIN_PAY)):
        number, unit = next((match.group(i), match.group(i + 1)) for i in range(1, 13, 2) if match.group(i))
        amount, unit = _amount(number, unit)
        yearly = (unit in {"lakh", "lpa", "l"} or amount >= 100_000) and not PER_MONTH.search(lowered)
        # The filter is monthly, so a yearly figure is divided by twelve.
        found["min_pay"] = min(amount // 12 if yearly else amount, MAX_PAY)
        found["paid"] = True
    unpaid = reader.take(UNPAID)
    while reader.take(PAID):
        found["paid"] = not unpaid
    if unpaid:
        found |= {"paid": False, "min_pay": None}
    other_ways = []
    for name, pattern in (("remote", REMOTE), ("hybrid", HYBRID), ("office", OFFICE)):
        while reader.take(pattern):
            if found.setdefault("workplace", name) != name:
                other_ways.append(name)
    while reader.take(INTERNSHIP):
        found["kind"] = "internship"
    while reader.take(JOB):
        found.setdefault("kind", "job")
    if reader.take(FRESHER):
        found["level"] = "fresher"

    near_me = reader.take(NEAR_ME)
    cities = find_cities(reader.text)
    if cities:
        found["city"] = city_label(cities[0])
        for name, city in city_index().items():
            if city in cities:
                reader.take(re.compile(rf"(?<![a-z]){re.escape(name)}(?![a-z])"))
    for name, state in state_index().items():
        if reader.take(re.compile(rf"(?<![a-z]){re.escape(name)}(?![a-z])")) and not cities:
            found["state"] = state
    places = [name for name, city in city_index().items() if city in cities] + list(state_index())
    if found.get("workplace") == "remote" and (cities or "state" in found) and _is_either(sentence, places):
        del found["workplace"]
        found["or_remote"] = True
    skills = [skill for skill in sorted(SKILLS, key=len, reverse=True)
              if reader.take(re.compile(rf"(?<![a-z0-9+#]){re.escape(skill)}(?![a-z0-9+#])"))]
    if skills:
        found["skills"] = skills[:8]
    for word, name in _topic_words():
        if word == "engineering" and not FILLER.issuperset(reader.text.partition(" engineering")[0].split()[-1:]):
            continue  # "Chemical engineering" is not software, so the words are searched for.
        if reader.take(re.compile(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])")):
            found.setdefault("topic", name)

    if found.get("kind") == "internship" and found.get("level") == "experienced":
        del found["level"]  # "Sales lead intern" is still an internship.

    left = [word for word in re.findall(r"[a-z0-9+#.]+(?:'[a-z]+)?", reader.text)
            if word.strip(".") not in FILLER and len(word.strip(".")) > 1 and not word.isdigit()]
    left = [word.strip(".") for word in left if not ("topic" in found and word.strip(".") in ANY_ROLE)]
    if left:
        found["words"] = " ".join(left)[:120]

    names_role = any(name in found for name in ("topic", "words", "skills", "kind"))
    # "Remote software internships" is a new search, but "remote ones" and "with python" change this one.
    is_change = FOLLOW_UP.search(lowered) or (MAYBE_FOLLOW_UP.search(lowered) and not {"topic", "words", "kind"} & found.keys())
    if previous and not starts_over and (is_change or not names_role):
        has_place = previous.city or previous.state or previous.lat is not None
        if found.get("workplace") == "remote" and has_place and ALSO.search(lowered):
            found |= {"workplace": None, "or_remote": True, "city": previous.city, "state": previous.state,
                      "lat": previous.lat, "lon": previous.lon}
        elif "workplace" in found:
            found["or_remote"] = False
        elif previous.workplace == "remote" and (found.get("city") or found.get("state")) and ALSO.search(lowered):
            found |= {"workplace": None, "or_remote": True}
        merged = previous.model_dump() | found
        if found.get("state"):
            merged |= {"city": None, "lat": None, "lon": None}
        if found.get("workplace") == "remote" and "city" not in found:
            merged |= {"city": None, "state": None, "lat": None, "lon": None}
        if found.get("city"):
            merged |= {"state": None, "lat": None, "lon": None}
        if ("city" in found or "state" in found) and "workplace" not in found and merged["workplace"] == "remote":
            merged["workplace"] = None
        filters = Filters(**merged)
    else:
        filters = Filters(**found)
    # Say what was left out: there is no filter for "not" or for the most pay, and a stray number has no meaning here.
    numbers = re.findall(r"\b\d[\d,]{3,}\b", reader.text)
    unused = [part.group().strip() for part in (refused, most_pay, unpaid) if part] + [city_label(city) for city in cities[1:]] + numbers
    if not found.get("or_remote"):
        unused += other_ways
    if near_me and not cities and "state" not in found and filters.lat is None:
        unused.append("near me")
    return Parsed(filters, corrections, left, unused)
