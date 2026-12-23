"""Read when an opening starts and which graduation years it is for, from listings and from requests."""
import re
from datetime import date

MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
YEAR = r"(20[2-3]\d)"
STARTS = re.compile(
    rf"\b(?:start(?:s|ing)?(?: date)?|joining(?: date)?|begin(?:s|ning)?|commenc(?:es|ing))\b\W{{0,3}}(?:in |from |on |by |is )?(?:early |mid[- ]|late )?"
    rf"(?:\d{{1,2}}(?:st|nd|rd|th)? )?{MONTH}\b(?: \d{{1,2}}(?:st|nd|rd|th)?)?,? ?{YEAR}?", re.I)
AT_ONCE = re.compile(r"\b(immediate(ly)? (joiners?|joining|start|availab\w+)|(start|join)(ing)? immediately|can (start|join) immediately)\b", re.I)
# One separator between two years, such as ", " or " and ". Bounded, so no text can make it slow.
YEARS = r"20[2-3]\d(?: ?(?:,|/|&|-|–|and|or|to) ?(?:and |or |& ?)?20[2-3]\d){0,5}"
GRADUATES = re.compile(
    rf"\b(?:batch(?:es)?|class|graduat(?:es?|ing|ion)|passing[- ]?out|pass[- ]?outs?)\b[^.\d]{{0,30}}({YEARS})"
    rf"|\b({YEARS}) (?:batch(?:es)?|graduates?|pass[- ]?outs?|grads?)\b", re.I)
STUDY_YEAR = re.compile(r"\b(pre[- ]?final|penultimate|final|last|fourth|4th|third|3rd|second|2nd|first|1st)[- ]year\b", re.I)
STUDENT = re.compile(r"\b(students?|undergrad\w*|candidates|b\.?\s?tech|b\.?e)\b", re.I)
# How many years are left after this academic year. Third and earlier years assume a four-year course.
YEARS_LEFT = {"final": 0, "last": 0, "fourth": 0, "4th": 0, "third": 1, "3rd": 1, "penultimate": 1, "second": 2, "2nd": 2, "first": 3, "1st": 3}
NEW_YEAR_MONTH = 7


OTHER_CALENDAR = re.compile(r"\b(financial|fiscal|academic|school|calendar) (year|session|term)|\b(quarter|semester|season)\b", re.I)
# "Start date may vary" is not a date in May.
NAMES_MAY = re.compile(r"\b(in|from|on|by|is|early|mid|late)[- ]may\b|[:\-–] ?may\b|\d", re.I)


def _is_start(text, match):
    before = text[max(0, match.start() - 60):match.start()].rsplit("\n", 1)[-1]
    if OTHER_CALENDAR.search(before):
        return False
    return match.group(1).lower() != "may" or bool(NAMES_MAY.search(match.group()))


def next_month(name, today):
    number = MONTHS.index(name[:3].lower()) + 1
    return date(today.year + (number < today.month), number, 1)


def read_start(text, posted):
    """Return the first day of the month in which the opening starts, or None."""
    if match := next((found for found in STARTS.finditer(text) if _is_start(text, found)), None):
        if match.group(2):
            return date(int(match.group(2)), MONTHS.index(match.group(1)[:3].lower()) + 1, 1)
        return next_month(match.group(1), posted) if posted else None
    # "Immediately" was true on the day it was posted.
    return posted.replace(day=1) if posted and AT_ONCE.search(text) else None


def _years(text):
    years = [int(year) for year in re.findall(r"20[2-3]\d", text)]
    is_range = len(years) == 2 and re.search(r"\d\s*(-|–|to)\s*\d", text)
    return list(range(years[0], years[1] + 1)) if is_range else years


def finishing_year(study_year, today):
    """An academic year in India ends in the summer, so a final-year student in December finishes next year."""
    word = "penultimate" if study_year.lower().startswith("pre") else study_year.lower()
    return today.year + (today.month >= NEW_YEAR_MONTH) + YEARS_LEFT[word]


def read_graduation_years(text, posted):
    found = {year for match in GRADUATES.finditer(text) for year in _years(match.group(1) or match.group(2))}
    if posted and not found:
        found = {finishing_year(match.group(1), posted) for match in STUDY_YEAR.finditer(text)
                 if STUDENT.search(text, match.end(), match.end() + 60)}
    return sorted(found) or None
