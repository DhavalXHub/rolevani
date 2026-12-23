"""Label a listing's level, topics, duration, application email and warning signs by stated rules."""
import json
import re
from functools import cache
from pathlib import Path

from .text import sentences

INTERN_TITLE = re.compile(r"\bintern(ship)?s?\b", re.I)
RUNS_INTERNSHIPS = re.compile(r"\bintern(ship)?s?\b.{0,12}\b(program|programme) (manager|lead|coordinator)|manager.{0,5}intern", re.I)
FRESHER_TITLE = re.compile(r"\b(trainee|apprentice(ship)?|graduate|fresher|entry[- ]level|campus|new grad|early career)\b", re.I)
SENIOR_TITLE = re.compile(
    r"\b(senior|sr|lead(?!s? gen)|principal|staff|manager|director|head|vp|vice president|chief|architect|president|"
    r"avp|svp|evp|expert|specialist (ii|iii)|(engineer|developer|analyst|scientist) (ii|iii|iv|[2-5]))\b",
    re.I,
)
FRESHER_TEXT = re.compile(r"\b(freshers? (can|may|are|welcome)|recent graduates?|no (prior )?experience (is )?(required|needed)|0 ?(-|–|to) ?[12] ?(years?|yrs?))\b", re.I)
YEARS = re.compile(r"\b(\d{1,2})\s*(?:\+|(?:-|–|to)\s*\d{1,2}\s*\+?)?\s*(?:years?|yrs?)\b", re.I)
EXPERIENCE_WORD = re.compile(r"\bexperience\b|\bexp\b", re.I)
# "We have over 25 years of experience" is about the company, not the applicant.
BOASTS = re.compile(r"\b(we|our|us|founders?|founded|company|legacy|combined|leadership|team (has|with|brings))\b", re.I)
ASKS = re.compile(r"\b(you|your|candidates?|applicants?|require[sd]?|requirements?|must|minimum|looking for|seeking|need|should|at least|preferred|ideal)\b", re.I)
MOST_YEARS_ASKED = 20
DURATION = re.compile(r"\b(\d{1,2})\s*(?:(?:-|–|to)\s*(\d{1,2})\s*)?[- ]?(months?|weeks?)\b", re.I)
DURATION_CONTEXT = re.compile(r"\b(intern(ship)?|duration|tenure|contract|period|program(me)?)\b", re.I)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,5}\b")
APPLY_BY_EMAIL = re.compile(
    r"\b(send|email|mail|share|submit|forward|drop)\b.{0,60}\b(cv|resume|résumé|profile|application|portfolio)\b|"
    r"\b(cv|resume|résumé|application)s?\b.{0,40}\b(to|at)\b|\bto apply\b|\bapply (at|to|by|via)\b",
    re.I,
)
NOT_FOR_APPLYING = re.compile(
    r"\b(accommodat\w*|disabilit\w*|fraud\w*|scam|privacy|unsolicited|agenc(y|ies)|recruitment fee|verify|"
    r"legitima\w*|impersonat\w*|adjustments?|data protection|grievance)\b",
    re.I,
)


def asked_years(text):
    """Return each number of years of experience that the listing asks of the applicant."""
    return [int(match.group(1)) for sentence in sentences(text)
            if EXPERIENCE_WORD.search(sentence) and (ASKS.search(sentence) or not BOASTS.search(sentence))
            for match in YEARS.finditer(sentence) if int(match.group(1)) <= MOST_YEARS_ASKED]


def read_level(title, text, employment_type=""):
    """Return internship, fresher, experienced or None when the listing does not say."""
    if INTERN_TITLE.search(title) and not RUNS_INTERNSHIPS.search(title):
        return "internship"
    # Some feeds mark every posting as an internship, so a senior title wins over that field.
    if re.fullmatch(r"intern(ship)?", employment_type.strip(), re.I) and not SENIOR_TITLE.search(title):
        return "internship"
    if FRESHER_TITLE.search(title) and not SENIOR_TITLE.search(title):
        return "fresher"
    if SENIOR_TITLE.search(title):
        return "experienced"
    years = asked_years(text)
    if years:
        return "experienced" if max(years) >= 2 else "fresher"
    return "fresher" if FRESHER_TEXT.search(text) else None


@cache
def topics():
    return json.loads((Path(__file__).parent / "data" / "topics.json").read_text(encoding="utf-8"))


@cache
def _topic_patterns():
    return {
        name: re.compile(r"(?<![a-z0-9])(" + "|".join(map(re.escape, topic["title_words"])) + r")(?![a-z0-9])")
        for name, topic in topics().items()
    }


def read_topics(title):
    found = []
    for name, pattern in _topic_patterns().items():
        # "People operations" is recruitment work, so those words are ignored when looking for operations.
        text = title.lower()
        for phrase in topics()[name].get("except", []):
            text = text.replace(phrase, " ")
        if pattern.search(text):
            found.append(name)
    return found


def read_duration_months(text):
    for sentence in sentences(text):
        if DURATION_CONTEXT.search(sentence) and not EXPERIENCE_WORD.search(sentence):
            match = DURATION.search(sentence)
            if match:
                longest = int(match.group(2) or match.group(1))
                months = longest if match.group(3).lower().startswith("month") else round(longest / 4.35, 1)
                if 0 < months <= 24:
                    return months
    return None


def read_apply_email(text):
    """Return an address only when its own sentence asks applicants to write to it."""
    for sentence in sentences(text):
        email = EMAIL.search(sentence)
        if email and APPLY_BY_EMAIL.search(sentence) and not NOT_FOR_APPLYING.search(sentence):
            return email.group(0).lower()
    return None


FREE_MAIL = re.compile(r"@(gmail|yahoo|outlook|hotmail|rediffmail|protonmail|ymail)\.", re.I)
TEST_POSTING = re.compile(r"(test|dummy|sample|do not apply)( (job|posting|role|position|requisition))?( \d+)?", re.I)


def is_test_posting(title):
    return bool(TEST_POSTING.fullmatch(title.strip()))


# Only a denial that is about the request itself counts. "The fee is not refundable" denies nothing.
DENIES = re.compile(
    r"(\b(never|not|no longer)|n['’]t)\b[^,;.]{0,30}\b(charge|ask|require|request|collect|demand|seek|pay|send|share|submit|provide|contact|message|use)|"
    r"\b(no|without|any) (\w+ ){0,2}(fees?|deposits?|charges?|payments?)\b|\b(beware|fraud\w*|fake|scam\w*|imperson\w*)\b", re.I)
WARNING_RULES = (
    ("fee", re.compile(
        r"\b(pay|deposit|transfer|submit|remit|charge[sd]?|require[sd]?|refundable)\b.{0,40}"
        r"\b(registration|processing|training|security|joining|application) (fee|deposit|charge)s?\b|"
        r"\b(registration|joining|training) fees? (of|is|:)|\bpay (a|the) (fee|deposit)\b", re.I),
     "It mentions a fee or deposit. Genuine employers do not charge applicants."),
    ("chat_only", re.compile(
        r"\b(whatsapp|telegram)\b.{0,40}(\+?\d[\d ]{8,}|\bonly\b|@)|"
        r"\b(contact|message|dm|ping|text) (us|me|hr|on|at|via|through)\b.{0,30}\b(whatsapp|telegram)\b", re.I),
     "It asks you to make contact through a chat app."),
    ("documents", re.compile(r"\b(send|share|submit|provide)\b.{0,50}\b(aadhaa?r|pan card|bank (account|details|statement)|passport copy|otp)\b", re.I),
     "It asks for identity or bank documents before an offer."),
)


def read_warnings(text, apply_email=None):
    """Return reasons to be careful. Company notices that say they never charge fees do not count."""
    found = []
    for code, pattern, reason in WARNING_RULES:
        quote = next((s for s in sentences(text) if pattern.search(s) and not DENIES.search(s)), None)
        if quote:
            found.append({"code": code, "reason": reason, "quote": quote[:200]})
    if apply_email and FREE_MAIL.search(apply_email):
        found.append({"code": "free_email", "reason": "Applications go to a free email address, not a company one.", "quote": apply_email})
    return found
