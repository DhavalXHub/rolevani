import time

import pytest

from rolevani.classify import (
    asked_years,
    read_apply_email,
    read_duration_months,
    read_level,
    read_topics,
    read_warnings,
)
from rolevani.pay import read_pay
from rolevani.places import city_index, distance_km, find_cities, read_location, read_workplace
from rolevani.text import plain_text


def names(cities):
    return [city.name for city in cities]


def test_plain_text_reads_escaped_html_and_drops_scripts():
    source = "&lt;p&gt;Hello&amp;nbsp;there&lt;/p&gt;&lt;ul&gt;&lt;li&gt;One&lt;/li&gt;&lt;/ul&gt;&lt;script&gt;bad()&lt;/script&gt;"
    assert plain_text(source) == "Hello there\n\n- One"


def test_plain_text_removes_hidden_characters():
    assert plain_text("a\u200bb\u202ec") == "abc"


@pytest.mark.parametrize("text, expected", [
    ("Bengaluru, KA, India", ["Bengaluru"]),
    ("Bangalore (EcoWorld)", ["Bengaluru"]),
    ("bangalore, , India", ["Bengaluru"]),
    ("India - Hyderabad", ["Hyderabad"]),
    ("Gurugram / Noida, Uttar Pradesh", ["Gurugram", "Noida"]),
    ("Greater Noida", ["Greater Noida"]),
    ("Indianapolis, Indiana", []),
])
def test_find_cities(text, expected):
    assert names(find_cities(text)) == expected


def test_ahmedabad_at_50_km_includes_gandhinagar_but_not_surat():
    index = city_index()
    here = index["ahmedabad"]

    def far(name):
        return distance_km(here.lat, here.lon, index[name].lat, index[name].lon)

    assert index["gandhinagar"].state == "Gujarat"
    assert far("gandhinagar") < 50 < far("surat")


@pytest.mark.parametrize("texts, country, remote, in_india, open_remote", [
    (["Bengaluru"], "", False, True, False),
    (["Remote - India"], "", False, True, False),
    (["Remote"], "", True, False, True),
    (["Remote - US"], "", True, False, False),
    (["Remote, Poland"], "", True, False, False),
    (["Worldwide"], "", True, False, True),
    (["London, United Kingdom"], "", False, False, False),
    (["Salem, Oregon"], "US", False, False, False),
    (["Noida, Uttar Pradesh"], "IN", False, True, False),
    (["Remote", "Boise, Idaho", "Reno, Nevada"], "", True, False, False),
    (["San Francisco", "Remote (Asia)"], "", False, False, True),
    (["Remote", "Anywhere"], "", False, False, True),
    (["Remote", "United States", "India"], "", False, True, False),
])
def test_read_location(texts, country, remote, in_india, open_remote):
    location = read_location(texts, country, remote)
    assert (location.in_india, location.open_remote) == (in_india, open_remote)


@pytest.mark.parametrize("declared, texts, expected", [
    ("OnSite", ["Pune"], "office"),
    ("hybrid", ["Pune"], "hybrid"),
    ("", ["Remote - India"], "remote"),
    (None, ["Pune"], None),
])
def test_read_workplace(declared, texts, expected):
    assert read_workplace(declared, texts) == expected


@pytest.mark.parametrize("text, expected", [
    ("Stipend: ₹15,000 per month", ("paid", 15000, 15000, "month")),
    ("Stipend of Rs. 10,000 - 15,000/month.", ("paid", 10000, 15000, "month")),
    ("Stipend: 20k INR per month", ("paid", 20000, 20000, "month")),
    ("CTC: 3-5 LPA", ("paid", 300000, 500000, "year")),
    ("Salary: ₹6 lakhs per annum", ("paid", 600000, 600000, "year")),
    ("Salary ₹25,000/- per month", ("paid", 25000, 25000, "month")),
    ("This is a paid internship.", ("paid", None, None, None)),
    ("This is an unpaid internship.", ("unpaid", None, None, None)),
    ("With loan offerings ranging from ₹50,000 to ₹5 Lakh, we enable instant personal loans.", ("unstated", None, None, None)),
    ("Sustain an average ticket size of at least ₹15,000 within the salaried segment.", ("unstated", None, None, None)),
    ("Accident & Life: 2x Annual Base Pay (minimum INR 10L, maximum INR 50L).", ("unstated", None, None, None)),
    ("We offer a competitive salary and benefits.", ("unstated", None, None, None)),
    ("You will be paid attention to. 5 years of experience.", ("unstated", None, None, None)),
    ("Compensation team of 12 people per year.", ("unstated", None, None, None)),
])
def test_read_pay(text, expected):
    pay = read_pay(text)
    assert (pay.status, pay.minimum, pay.maximum, pay.period) == expected


@pytest.mark.parametrize("text, status", [
    ("Opportunity for a paid internship after 3 months or permanent employment.", "unstated"),
    ("Potential for a paid stipend based on performance and duration.", "unstated"),
    ("The role begins with a 3-month internship with no monthly stipend, followed by a paid internship.", "unpaid"),
    ("After conversion, CTC: 8.5-9 LPA.", "unstated"),
    ("Stipend: ₹12,000 per month.", "paid"),
    ("This is a paid internship of 6 months.", "paid"),
])
def test_promises_are_not_pay(text, status):
    assert read_pay(text, internship=True).status == status


def test_pay_field_of_a_feed():
    assert read_pay("", "5000000 - 15000000 INR per-year-salary").maximum == 15_000_000
    assert read_pay("", "₹49L – ₹61L per year").minimum == 4_900_000
    assert read_pay("", "20000 - 25000 INR per month").maximum == 25_000


def test_foreign_pay_is_kept_as_text_and_not_converted():
    pay = read_pay("", declared="$120K – $150K")
    assert (pay.status, pay.minimum, pay.quote) == ("paid", None, "$120K – $150K")


@pytest.mark.parametrize("title, text, kind, expected", [
    ("Product Management Intern", "", "", "internship"),
    ("Internal Audit Manager", "", "", "experienced"),
    ("Internship Program Manager", "", "", "experienced"),
    ("Data Analyst", "", "Intern", "internship"),
    ("Senior Business Analyst", "", "Intern", "experienced"),
    ("Trainee - Finance", "", "", "fresher"),
    ("Senior Graduate Recruiter", "", "", "experienced"),
    ("Software Engineer II", "", "", "experienced"),
    ("Software Engineer", "You have 3+ years of experience in Go.", "", "experienced"),
    ("Software Engineer", "0-1 years of experience.", "", "fresher"),
    ("Software Engineer", "Our company has served customers for 20 years.", "", None),
])
def test_read_level(title, text, kind, expected):
    assert read_level(title, text, kind) == expected


def test_ai_topic_covers_related_roles_but_not_letters_inside_words():
    assert "ai" in read_topics("Machine Learning Intern")
    assert "ai" in read_topics("NLP Engineer")
    assert "ai" not in read_topics("Email Marketing Associate")
    assert "design" in read_topics("Design Intern")
    assert "design" not in read_topics("Mechanical Design Engineer")
    assert "ai" not in read_topics("Retail Manager")


@pytest.mark.parametrize("text, expected", [
    ("This is a 6-month internship.", 6),
    ("Duration: 3 to 6 months", 6),
    ("Internship period: 8 weeks", 1.8),
    ("You need 6 months of experience as an intern.", None),
    ("We grew 3x in 6 months.", None),
])
def test_read_duration(text, expected):
    assert read_duration_months(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Send your resume to jobs@acme.in with the subject Intern.", "jobs@acme.in"),
    ("To apply, write to Careers@acme.in", "careers@acme.in"),
    ("If you need an accommodation to apply, email help@acme.in with your application.", None),
    ("Agencies should not send resumes to jobs@acme.in", None),
    ("Our founder is reachable at ceo@acme.in", None),
])
def test_read_apply_email(text, expected):
    assert read_apply_email(text) == expected


@pytest.mark.parametrize("text, email, codes", [
    ("Pay a registration fee of Rs 500 to confirm.", None, ["fee"]),
    ("Contact on WhatsApp 9876543210 for details.", None, ["chat_only"]),
    ("Share your Aadhaar and bank details with HR.", None, ["documents"]),
    ("Send your CV.", "acmehiring@gmail.com", ["free_email"]),
    ("Maintain trackers for lease expiries, security deposits and lock-in periods.", None, []),
    ("Model processing fee yields and collection costs.", None, []),
    ("Define data exchange requirements, and telegram/message structures.", None, []),
    ("We never ask candidates for a registration fee.", None, []),
    ("You will build our WhatsApp integration.", None, []),
    ("Work with a kind team on search.", "jobs@acme.in", []),
])
def test_read_warnings(text, email, codes):
    assert [warning["code"] for warning in read_warnings(text, email)] == codes


@pytest.mark.parametrize("text, amounts", [
    ("Stipend\nINR 30,000/month + food", (30_000, 30_000, "month")),
    ("Salary Range\n₹3,000,000—₹3,570,000 INR", (3_000_000, 3_570_000, "year")),
])
def test_pay_below_a_heading(text, amounts):
    pay = read_pay(text)
    assert (pay.minimum, pay.maximum, pay.period) == amounts


@pytest.mark.parametrize("text, status", [
    ("Compensation: $5 per hour", "paid"),
    ("- Singapore: USD $100,000 - $175,000", "paid"),
    ("We've raised $194m from top investors.", "unstated"),
    ("- A USD$500 home office setup per year", "unstated"),
    ("Monthly Stipend: USD $150 per month via a Brex Card", "unstated"),
])
def test_foreign_amounts_that_are_pay(text, status):
    assert read_pay(text).status == status


@pytest.mark.parametrize("title, expected", [
    ("People Operations Specialist", ["hr"]),
    ("Customer Success Specialist", ["support"]),
    ("Procurement & SCM Lead", ["supply"]),
    ("Billing Analyst", []),
    ("Content Writer", ["writing"]),
    ("BIM Specialist (Structures)", ["civil"]),
])
def test_topics_do_not_mix_different_work(title, expected):
    assert [topic for topic in read_topics(title) if topic != "marketing"] == expected


@pytest.mark.parametrize("text, amounts", [
    ("Salary: ₹60,000 per month plus annual bonus.", (60_000, 60_000, "month")),
    ("CTC: ₹80,000 per month", (80_000, 80_000, "month")),
    ("Monthly stipend ₹15,000 with annual bonus", (15_000, 15_000, "month")),
    ("Stipend: ₹30,000 for the entire internship.", (None, None, None)),
    ("Stipend: Rs 20,000 (one-time)", (None, None, None)),
])
def test_the_period_is_the_one_named_beside_the_amount(text, amounts):
    pay = read_pay(text)
    assert (pay.status, pay.minimum, pay.maximum, pay.period) == ("paid", *amounts)
    assert pay.quote == text


@pytest.mark.parametrize("text, codes", [
    ("Pay a registration fee of ₹999, which is not refundable.", ["fee"]),
    ("Registration fee of ₹999 is not refundable.", ["fee"]),
    ("No interview needed, pay a registration fee of Rs 500.", ["fee"]),
    ("There is no registration fee.", []),
    ("We do not ask candidates to pay any registration fee.", []),
    ("Beware of anyone asking you to pay a registration fee.", []),
])
def test_only_a_denial_about_the_fee_counts(text, codes):
    assert [warning["code"] for warning in read_warnings(text, None)] == codes


@pytest.mark.parametrize("text", [
    "<a " * 100_000, "</a " * 80_000, "<!--" * 80_000, "<a" + " b=" * 80_000 + ">", '<a b="' * 50_000 + ">", "<![" * 80_000,
    ("5" + "\u2003" * 3000) * 6, "<script>" * 40_000,
])
def test_no_listing_makes_reading_slow(text):
    started = time.perf_counter()
    asked_years(plain_text(text))
    assert time.perf_counter() - started < 1


def test_a_comparison_is_not_a_tag():
    assert plain_text("<p>Score 5 < 6 and up</p><!-- <b>old</b> --><p>Next</p>") == "Score 5 < 6 and up\n\nNext"


@pytest.mark.parametrize("text", ["Stipend: ₹3,000 per week", "Stipend: ₹1,000/day", "Salary: ₹500 an hour, paid hourly"])
def test_pay_by_the_day_or_week_is_quoted_and_not_called_monthly(text):
    pay = read_pay(text)
    assert (pay.status, pay.maximum, pay.period, pay.quote) == ("paid", None, None, text)


@pytest.mark.parametrize("text, low, high", [
    ("Stipend: 15000 per month", 15_000, 15_000),
    ("Stipend: 10k per month", 10_000, 10_000),
    ("Stipend - 8000 to 12000 per month", 8_000, 12_000),
    ("Salary: 20,000 to 25,000 per month", 20_000, 25_000),
    ("Stipend: ₹10,000 per month plus travel allowance", 10_000, 10_000),
    ("Salary: ₹25,000 per month and medical insurance", 25_000, 25_000),
])
def test_pay_without_a_rupee_sign_or_with_a_benefit_after_it(text, low, high):
    pay = read_pay(text)
    assert (pay.status, pay.minimum, pay.maximum, pay.period) == ("paid", low, high, "month")


@pytest.mark.parametrize("text", [
    "Stipend 2027 batch", "Compensation includes ₹5,00,000 health insurance", "Salary and ₹5,00,000 accident insurance",
    "Salary depends on closing 5000 calls per quarter", "Compensation, ₹5,00,000 medical cover",
    "Base salary: 120,000 to 150,000 per year",
])
def test_other_numbers_near_a_pay_word_are_not_pay(text):
    assert read_pay(text).status == "unstated"


@pytest.mark.parametrize("title, text, level", [
    ("Software Engineer", "We have over 25 years of experience in logistics.\nFreshers can apply.", "fresher"),
    ("Software Engineer", "0-1 years of experience required.\nOur founders have 20 years of experience.", "fresher"),
    ("Lead Generation Executive", "Freshers welcome", "fresher"),
    ("Software Engineer", "We are looking for someone with 4 years of experience.", "experienced"),
    ("Software Engineer", "Our ideal candidate has 5+ years of experience.", "experienced"),
    ("Lead Engineer", "", "experienced"),
])
def test_years_a_company_boasts_of_are_not_asked_of_the_applicant(title, text, level):
    assert read_level(title, text) == level


@pytest.mark.parametrize("text", [
    "The base salary range for this role is $98,000 - $115,000 per year.", "Compensation: $150K–$300K per year",
    "Estimated annual salary is between €116,000 - €182,000.", "Salary: we give a $800/month remote work stipend",
])
def test_other_currencies_are_never_read_as_rupees(text):
    pay = read_pay(text)
    assert (pay.minimum, pay.maximum) == (None, None)


def test_a_bare_remote_with_another_country_is_not_open_to_india():
    assert not read_location(["Remote"], "US", True).suits_india
    assert read_location(["Remote - Global"], "US", True).open_remote
    assert read_location(["Remote"], "", True).open_remote
    assert read_location(["Remote"], "IN", True).in_india


@pytest.mark.parametrize(("text", "expected"), [
    ("Stipend: ₹15,000 per month + PPO opportunity", ("paid", 15000)),
    ("Stipend: ₹5,000-10,000 per month based on performance", ("paid", 10000)),
    ("You may earn a stipend of ₹10,000 per month based on performance", ("unstated", None)),
    ("After conversion the salary is ₹50,000 per month", ("unstated", None)),
    ("Stipend is ₹25,000 per month with a possibility of a PPO.", ("paid", 25000)),
    ("You will receive a stipend of ₹20,000 per month and may get a PPO.", ("paid", 20000)),
    ("A stipend of ₹20,000 per month after 3 months", ("unstated", None)),
    ("Pay: ₹15,000.00 - ₹20,000.00 per month", ("paid", 20000)),
    ("Stipend: possible after 2 months, ₹5,000 per month", ("unstated", None)),
])
def test_a_stated_stipend_beside_a_later_promise(text, expected):
    pay = read_pay(text, None, True)
    assert (pay.status, pay.maximum) == expected
    assert pay.quote is None or pay.quote == text


def test_pay_as_a_heading():
    assert read_pay("Pay\n₹20,000 per month", None, True).maximum == 20000
    assert read_pay("Pay\nWe pay suppliers ₹20,000 per month", None, True).status == "unstated"


@pytest.mark.parametrize(("texts", "country", "cities", "suits"), [
    (["Salem, Oregon, United States"], "", [], False),
    (["Surat Thani, Thailand"], "", [], False),
    (["Hyderabad, Pakistan"], "", [], False),
    (["Hyderabad, Telangana"], "", ["Hyderabad"], True),
    (["Bangalore; London, UK"], "", ["Bengaluru"], True),
    (["San Francisco", "Bangalore"], "US", ["Bengaluru"], True),
    (["Karnataka"], "", [], True),
    (["Karnataka"], "US", [], False),
])
def test_places_that_share_a_name_with_one_abroad(texts, country, cities, suits):
    location = read_location(texts, country)
    assert ([city.name for city in location.cities], location.suits_india) == (cities, suits)
