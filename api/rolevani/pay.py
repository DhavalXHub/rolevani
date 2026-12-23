"""Read stipends and salaries from listing text.

An amount counts only when the same sentence uses pay wording, because adverts also mention loans,
sales targets and funding. Amounts in other currencies are kept as text and never converted.
"""
import re
from dataclasses import dataclass
from itertools import zip_longest

from .text import sentences

PAY_WORD = re.compile(
    r"\b(stipend|salary|ctc|compensation|remuneration|pay range|base pay|fixed pay|in[- ]hand|lpa|package)\b"
    # A line such as "Pay: ₹15,000 per month", or the heading "Pay" above it.
    r"|^\W*pay\W*$|^\W*pay\s*[:–-]", re.I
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
# "Stipend: ₹15,000 per month + PPO" states the stipend first and what may follow after it.
LABELLED = re.compile(r"^\W*(\w+ ){0,2}(stipend|remuneration|pay|salary)\W{0,2}[:–-]", re.I)
PROMISE_APART = re.compile(r",|;|\+|&|\(|\b(plus|and|with)\b", re.I)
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
YEARLY = re.compile(
    r"(per annum|per[- ]year|a year|/ ?year|/ ?yr|\bp\.?a\.?\b|yearly|annual(ly)?(?! (bonus|leave|increment|hike|incentive|review))|annum)", re.I)
IS_YEARLY = re.compile(r"\b(lpa|ctc)\b", re.I)
OTHER_PERIOD = re.compile(r"(per[- ](day|week|hour|fortnight)|(a|every|each) (day|week|hour|fortnight)|/ ?-? ?(day|week|hour|hr|fortnight)\b|\b(daily|weekly|hourly)\b)", re.I)
IN_TOTAL = re.compile(r"\b(one[- ]time|lump ?sum|(entire|whole|full|complete) (internship|duration|period|programme?|term)|in total|total stipend)\b", re.I)
SCALE = {"k": 1e3, "l": 1e5, "lakh": 1e5, "lac": 1e5, "lpa": 1e5, "crore": 1e7, "cr": 1e7}
FOREIGN = re.compile(r"(?:[$€£]|\b(?:usd|eur|gbp|cad|aud|sgd|aed)\b)\s?\$?\s?\d[\d,.]*\s?k?", re.I)
FOREIGN_PAY = re.compile(
    r"\b(salary|compensation|base pay|pay range|pay rate|pay|ote)\b|\bper (hour|month|year|annum)\b|/ ?(hr|hour|year|yr|month)\b", re.I)
PERK = re.compile(
    r"\b(wellness|learning|training|home[- ]office|card|set-?up|meal|equity grant|donations?|quota|annual targets?|matching|"
    r"customers?|commission on|processes|investors?|industry|series [a-h]|market)\b", re.I)
# A short line such as "- Singapore: USD $100,000 - $175,000" is a pay range even without a pay word.
FOREIGN_RANGE = re.compile(r"^.{0,60}:\s*(usd |eur |sgd )?[$€£]\d{2,3},\d{3}\s?[-–—]\s?[$€£]\d{2,3},\d{3}.{0,20}$", re.I)
STARTS_WITH_AMOUNT = re.compile(r"^\W{0,3}(₹|rs\.?|inr|usd|[$€£])\s?\d", re.I)
NAMES_AMOUNT = re.compile(r"\b(stipend|salary|ctc|remuneration|in[- ]hand)\W{1,4}((of|is|range|up ?to|will be|between)\W{1,3}){0,2}$", re.I)
OTHER_CURRENCY = re.compile(r"[$€£]|\b(usd|eur|gbp|cad|aud|sgd|aed)\b", re.I)
PERIOD_FOLLOWS = re.compile(r"\W{0,3}(per[- ]month|a month|/ ?month|p\.?m\b|per annum|per[- ]year|p\.?a\b)", re.I)
JOINT = re.compile(r"\s*(,(?!\d)|;|\+|&|\b(plus|and|with|along with|as well as)\b)", re.I)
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


def _statements(text):
    """Yield each sentence, joining a heading such as "Stipend" to an amount on the line below it."""
    parts = sentences(text)
    for sentence, following in zip_longest(parts, parts[1:], fillvalue=""):
        is_heading = PAY_WORD.search(sentence) and not re.search(r"\d", sentence)
        yield f"{sentence.rstrip(':')}: {following}" if is_heading and STARTS_WITH_AMOUNT.search(following) else sentence


def _period(sentence, start, end):
    """Return the period named nearest to the amount, or the one its pay word implies, or None."""
    named = [(max(start - word.end(), word.start() - end, 0), period)
             for period, pattern in (("month", MONTHLY), ("year", YEARLY), ("other", OTHER_PERIOD)) for word in pattern.finditer(sentence)]
    if named:
        nearest = min(named)[1]
        # A day or a week of pay is quoted, because the number of days worked is not known.
        return None if nearest == "other" else nearest
    if IN_TOTAL.search(sentence):
        return None
    if IS_YEARLY.search(sentence):
        return "year"
    return "month" if re.search(r"\bstipend\b", sentence, re.I) else None


def _is_plainly_pay(sentence, match):
    """An amount without a rupee sign counts right after "Stipend:" or right before "per month"."""
    if OTHER_CURRENCY.search(sentence) or (re.fullmatch(r"20[2-3]\d", match.group(2)) and not match.group(4)):
        return False
    return bool(NAMES_AMOUNT.search(sentence, 0, match.start(2)) or PERIOD_FOLLOWS.match(sentence, match.end()))


def _before_benefits(sentence):
    """Drop a benefit that follows the pay: "Stipend: ₹10,000 per month plus travel allowance"."""
    benefit = NOT_PAY.search(sentence)
    if not benefit:
        return sentence
    joints = [joint.start() for joint in JOINT.finditer(sentence, 0, benefit.start())]
    head = sentence[:joints[-1]] if joints else ""
    return head if PAY_WORD.search(head) and _read_sentence(head) else ""


def _read_sentence(sentence):
    for match in RANGE.finditer(sentence):
        currency, low, low_unit, high, high_unit, dash, tail = match.groups()
        units = {(unit or "").lower() for unit in (low_unit, high_unit, tail)}
        is_rupees = currency or dash or "lpa" in units or {"inr", "rupees"} & units
        if not is_rupees and not _is_plainly_pay(sentence, match):
            continue
        # In "3-5 LPA" the unit after the range belongs to both numbers.
        shared = high_unit or ("lpa" if "lpa" in units else None)
        minimum = _amount(low, low_unit or shared)
        maximum = _amount(high, shared) if high else minimum
        period = "year" if "lpa" in units else _period(sentence, *match.span())
        if not period and minimum >= MONTHLY_BOUNDS[1] and re.search(r"\b(salary|pay)\b", sentence, re.I):
            # No one is paid ten lakh or more a month here, so a salary this large is a yearly one.
            period = "year"
        if not period or (not is_rupees and period == "year" and not re.search(r"\bctc\b", sentence, re.I)):
            # A yearly figure without a currency may well be in dollars.
            continue
        bounds = YEARLY_BOUNDS if period == "year" else MONTHLY_BOUNDS
        if bounds[0] <= minimum <= maximum <= bounds[1]:
            return int(minimum), int(maximum), period
    return None


def read_pay(text, declared=None, internship=False):
    """Return the pay a listing states. `declared` is the pay field of the feed, when it has one."""
    quotes, whole = [declared] if declared else [], {}
    for sentence in _statements(text):
        sentence = _before_benefits(sentence)
        if not PAY_WORD.search(sentence):
            continue
        # In an internship advert, a yearly package or a later amount describes the job offered afterwards.
        later = [found.start() for found in (AFTER_CONVERSION.search(sentence), CONDITIONAL.search(sentence)) if found]
        if internship and later:
            head = sentence[:min(later)]
            # In "₹20,000 per month and may get a PPO" the promise is a separate thing, but in
            # "₹20,000 per month after 3 months" it is about the pay.
            amount = max((found.end() for found in RANGE.finditer(head)), default=0)
            if not (LABELLED.search(head) or PROMISE_APART.search(head, amount)) or not _read_sentence(head):
                continue
            whole[head] = sentence
            sentence = head
        quotes.append(sentence)
    for quote in quotes:
        found = _read_sentence(quote)
        if found:
            return Pay("paid", *found, whole.get(quote, quote)[:MAX_QUOTE])
    if declared and re.search(r"\d", declared):
        return Pay("paid", quote=declared[:MAX_QUOTE])
    # An amount without a clear period is quoted as it stands.
    for quote in quotes:
        if any(currency or dash for currency, *_, dash, _ in RANGE.findall(quote)) and not CONDITIONAL.search(quote):
            return Pay("paid", quote=quote[:MAX_QUOTE])
    for sentence in sentences(text):
        if UNPAID.search(sentence) and re.search(r"\b(intern(ship)?|role|position|stipend)\b", sentence, re.I):
            return Pay("unpaid", quote=sentence[:MAX_QUOTE])
    for sentence in sentences(text):
        if SAYS_PAID.search(sentence) and not CONDITIONAL.search(sentence) and not PERK.search(sentence):
            return Pay("paid", quote=sentence[:MAX_QUOTE])
    # An amount in another currency is quoted, never converted.
    for sentence in _statements(text):
        if FOREIGN.search(sentence) and (FOREIGN_PAY.search(sentence) or FOREIGN_RANGE.search(sentence)) and not NOT_PAY.search(sentence) and not PERK.search(sentence):
            return Pay("paid", quote=sentence[:MAX_QUOTE])
    return Pay()
