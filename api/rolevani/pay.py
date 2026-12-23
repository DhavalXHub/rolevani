"""Read stipends and salaries from listing text.

An amount counts only when the same sentence uses pay wording, because adverts also mention loans,
sales targets and funding. Amounts in other currencies are kept as text and never converted.
"""
import re
from dataclasses import dataclass

from .text import sentences

PAY_WORD = re.compile(
    r"\b(stipend|salary|ctc|compensation|remuneration|pay range|base pay|fixed pay|in[- ]hand|lpa|package)\b", re.I
)
NOT_PAY = re.compile(
    r"\b(loans?|ticket size|revenue|funding|raised|valuation|insurance|coverage|premium|budgets?|gmv|aum|"
    r"allowance|accident|life cover|gratuity|medical|reimburse\w*|referral|gift|voucher|sales target|deal size|portfolio)\b",
    re.I,
)
UNPAID = re.compile(
    r"\b(unpaid|(no|without) (a |any )?((monthly|fixed|initial) )?(stipend|remuneration)|non[- ]paid|not a paid|"
    r"(internship|role|position) is (not|un)[- ]?paid)\b",
    re.I,
)
# "A paid internship after 3 months" and "potential for a stipend" are promises, not pay.
CONDITIONAL = re.compile(
    r"\b(opportunit(y|ies)|potential|possib\w*|may|might|could|eligible|chance|after|upon|based on performance|"
    r"performance[- ]based|depending|convert\w*|conversion|ppo|pre[- ]placement)\b",
    re.I,
)
AFTER_CONVERSION = re.compile(r"\b(lpa|ctc|per annum|full[- ]time (offer|role|employment|position))\b", re.I)
SAYS_PAID = re.compile(
    r"\b(paid internship|paid intern|stipend (will be|is) (provided|paid|offered)|stipend[- ]based|"
    r"(competitive|attractive|monthly|fixed) stipend|this is a paid)\b",
    re.I,
)
NUMBER = r"(?<!\d)(\d[\d,]{0,14}(?:\.\d{1,2})?)\s*(k|lakhs?|lacs?|l|lpa|crores?|cr)?\b"
RANGE = re.compile(
    rf"(₹|\brs\.?|\binr)?\s*{NUMBER}(?:\s*(?:-|–|—|to)\s*(?:₹|rs\.?|inr)?\s*{NUMBER})?\s*"
    r"(/-)?\s*(lpa|inr|rupees)?",
    re.I,
)
MONTHLY = re.compile(r"(per[- ]month|a month|/ ?-? ?month|/ ?mo\b|\bp\.?m\.?\b|monthly|per mensem)", re.I)
YEARLY = re.compile(r"(per annum|per[- ]year|a year|/ ?year|/ ?yr|\bp\.?a\.?\b|annual|annum|\blpa\b|\bctc\b)", re.I)
SCALE = {"k": 1e3, "l": 1e5, "lakh": 1e5, "lac": 1e5, "lpa": 1e5, "crore": 1e7, "cr": 1e7}
MONTHLY_BOUNDS = (500, 1_000_000)
YEARLY_BOUNDS = (50_000, 50_000_000)
MAX_QUOTE = 240


@dataclass(frozen=True)
class Pay:
    status: str = "unstated"
    minimum: int | None = None
    maximum: int | None = None
    period: str | None = None
    quote: str | None = None


def _amount(number, unit):
    value = float(number.replace(",", ""))
    return value * SCALE.get((unit or "").lower().rstrip("s"), 1)


def _read_sentence(sentence):
    for match in RANGE.finditer(sentence):
        currency, low, low_unit, high, high_unit, dash, tail = match.groups()
        units = {(unit or "").lower() for unit in (low_unit, high_unit, tail)}
        if not (currency or dash or "lpa" in units or {"inr", "rupees"} & units):
            continue
        # In "3-5 LPA" the unit after the range belongs to both numbers.
        shared = high_unit or ("lpa" if "lpa" in units else None)
        minimum = _amount(low, low_unit or shared)
        maximum = _amount(high, shared) if high else minimum
        if "lpa" in units or YEARLY.search(sentence):
            period, bounds = "year", YEARLY_BOUNDS
        elif MONTHLY.search(sentence) or re.search(r"\bstipend\b", sentence, re.I):
            period, bounds = "month", MONTHLY_BOUNDS
        else:
            continue
        if bounds[0] <= minimum <= maximum <= bounds[1]:
            return int(minimum), int(maximum), period
    return None


def read_pay(text, declared=None, internship=False):
    """Return the pay a listing states. `declared` is the pay field of the feed, when it has one."""
    quotes = [declared] if declared else []
    for sentence in sentences(text):
        if not PAY_WORD.search(sentence) or NOT_PAY.search(sentence):
            continue
        # In an internship advert, a yearly package or a later amount describes the job offered afterwards.
        if internship and (AFTER_CONVERSION.search(sentence) or CONDITIONAL.search(sentence)):
            continue
        quotes.append(sentence)
    for quote in quotes:
        found = _read_sentence(quote)
        if found:
            return Pay("paid", *found, quote[:MAX_QUOTE])
    if declared and re.search(r"\d", declared):
        return Pay("paid", quote=declared[:MAX_QUOTE])
    for sentence in sentences(text):
        if UNPAID.search(sentence) and re.search(r"\b(intern(ship)?|role|position|stipend)\b", sentence, re.I):
            return Pay("unpaid", quote=sentence[:MAX_QUOTE])
    for sentence in sentences(text):
        if SAYS_PAID.search(sentence) and not CONDITIONAL.search(sentence):
            return Pay("paid", quote=sentence[:MAX_QUOTE])
    return Pay()
