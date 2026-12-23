import time

import pytest

from rolevani.parse import parse


def read(text, previous=None):
    return parse(text, previous).filters.model_dump(exclude_defaults=True)


@pytest.mark.parametrize("text, expected", [
    ("Find paid AI internships near Ahmedabad", {"paid": True, "topic": "ai", "kind": "internship", "city": "Ahmedabad"}),
    ("paid ai intership near ahmedebad", {"paid": True, "topic": "ai", "kind": "internship", "city": "Ahmedabad"}),
    ("python developer jobs in bangalore", {"skills": ["python"], "topic": "software", "kind": "job", "city": "Bengaluru"}),
    ("remote content writing internship for 3 months", {"workplace": "remote", "topic": "writing", "kind": "internship", "max_months": 3}),
    ("work from home data analyst jobs for freshers", {"workplace": "remote", "topic": "data", "kind": "job", "level": "fresher"}),
    ("internship with stipend above 10k in pune", {"paid": True, "min_pay": 10000, "kind": "internship", "city": "Pune"}),
    ("jobs above 6 lpa in Hyderabad", {"paid": True, "min_pay": 50000, "kind": "job", "city": "Hyderabad"}),
    ("mechanical internships within 100 km of Vadodara", {"topic": "mechanical", "kind": "internship", "km": 100, "city": "Vadodara"}),
    ("marketing jobs posted this week", {"topic": "marketing", "kind": "job", "posted_within_days": 7}),
    ("mujhe delhi mein paid internship chahiye", {"paid": True, "kind": "internship", "city": "New Delhi"}),
    ("highest paying software internships", {"topic": "software", "kind": "internship", "sort": "pay"}),
    ("razorpay jobs", {"words": "razorpay", "kind": "job"}),
    ("unpaid internship", {"kind": "internship"}),
    ("", {}),
])
def test_parse(text, expected):
    assert read(text) == expected


def test_follow_up_changes_only_the_place():
    first = parse("paid AI internships near Ahmedabad").filters
    assert read("only remote ones", first) == {
        "paid": True, "topic": "ai", "kind": "internship", "workplace": "remote",
    }
    assert read("within 20 km", first)["km"] == 20


def test_a_new_request_replaces_the_old_search():
    first = parse("paid AI internships near Ahmedabad").filters
    assert read("marketing jobs in Mumbai", first) == {"topic": "marketing", "kind": "job", "city": "Mumbai"}


def test_corrections_are_reported():
    assert parse("jobs in ahmedebad").corrections == {"ahmedebad": "Ahmedabad"}


@pytest.mark.parametrize("text", ["9" * 300, ">" + " " * 299, "rs " * 100, "a, " * 100, "1,1," * 75])
def test_hostile_text_is_read_quickly(text):
    started = time.perf_counter()
    parse(text)
    assert time.perf_counter() - started < 0.5


def test_hostile_text_stays_text():
    found = parse("'; DROP TABLE listings; -- <script>alert(1)</script>").filters
    assert found.city is None and len(found.words) <= 120


@pytest.mark.parametrize("text, amount", [
    ("internships with at least ten thousand rupees stipend", 10_000),
    ("das hazar se zyada stipend wali internship", 10_000),
    ("internships paying at least 20000", 20_000),
    ("jobs with a salary of six lakh", 50_000),
])
def test_amounts_said_in_words(text, amount):
    assert parse(text).filters.min_pay == amount


@pytest.mark.parametrize("text, expected", [
    ("jobs above 1 lakh per month", {"min_pay": 100_000}),
    ("jobs paying 150000 per month", {"min_pay": 150_000}),
    ("6 lakh per annum jobs", {"min_pay": 50_000, "words": ""}),
    ("jobs with 0 years experience", {"level": "fresher"}),
    ("0 to 1 years experience jobs", {"level": "fresher"}),
    ("jobs with 5 years experience", {"level": "experienced"}),
    ("lead generation internship", {"kind": "internship", "level": None}),
    ("sales lead intern", {"kind": "internship", "level": None}),
    ("jobs in aurangabad, bihar", {"city": "Aurangabad, Bihar"}),
    ("jobs in aurangabad", {"city": "Aurangabad"}),
])
def test_requests_that_were_once_misread(text, expected):
    found = parse(text).filters.model_dump()
    assert {name: found[name] for name in expected} == expected


@pytest.mark.parametrize("text, expected", [
    ("internship above 10000", {"min_pay": 10_000}),
    ("internship 10000 per month", {"min_pay": 10_000}),
    ("internship with 15000 stipend", {"min_pay": 15_000}),
    ("jobs with salary 25000", {"min_pay": 25_000}),
    ("experienced java jobs in mumbai above 50000", {"min_pay": 50_000, "skills": ["java"], "city": "Mumbai"}),
    ("marketing job 20 hazar", {"min_pay": 20_000, "words": ""}),
    ("jobs in Gujarat", {"state": "Gujarat", "city": None, "words": ""}),
    ("internships in tamilnadu", {"state": "Tamil Nadu", "words": ""}),
    ("jobs in surat gujarat", {"state": None, "city": "Surat"}),
    ("jobs in delhi", {"state": None, "city": "New Delhi"}),
    ("react js internship", {"skills": ["react"], "words": ""}),
    ("node js developer internship", {"skills": ["node.js"], "words": ""}),
    ("bina experience wali job ahmedabad mein", {"kind": "job", "level": "fresher", "city": "Ahmedabad"}),
    ("flutter developer jobs", {"topic": "mobile"}),
    ("cloud developer jobs", {"topic": "cloud"}),
    ("embedded developer jobs", {"topic": "hardware"}),
    ("it jobs in pune", {"topic": "software", "city": "Pune"}),
    ("information technology internships", {"topic": "software", "words": ""}),
    ("is it possible to find marketing jobs", {"topic": "marketing"}),
    ("software testing internship", {"topic": "testing"}),
    ("chemical engineering internship", {"topic": None, "words": "chemical engineering"}),
    ("engineering internships", {"topic": "software"}),
    ("jobs 3-5 lpa", {"min_pay": 25000}),
    ("stipend 10k-15k internship pune", {"min_pay": 10000, "words": ""}),
    ("internships for 3-6 months", {"min_pay": None}),
    ("mujhe internship karna hai", {"kind": "internship", "city": None, "words": ""}),
    ("next.js jobs", {"skills": ["next.js"], "words": ""}),
])
def test_pay_places_and_frameworks_in_ordinary_words(text, expected):
    found = parse(text).filters.model_dump()
    assert {name: found[name] for name in expected} == expected


def test_what_cannot_be_used_is_reported():
    assert parse("internship with stipend below 10000").unused == ["below 10000"]
    assert parse("internship 20272").unused == ["20272"]
    assert parse("internships near me").unused == ["near me"]
    assert parse("internship in mumbai or pune").unused == ["Pune"]
    assert parse("internships near pune").unused == []
    assert parse("jobs in delhi ncr").unused == []


@pytest.mark.parametrize("text", ["Remote software internships", "Paid marketing internships", "In Pune finance jobs"])
def test_a_new_search_does_not_keep_the_old_one(text):
    before = parse("experienced java jobs in mumbai").filters
    assert parse(text, before).filters == parse(text).filters


@pytest.mark.parametrize("text, change", [("remote ones", {"workplace": "remote", "city": None}), ("paid", {"paid": True}),
                                          ("with python", {"skills": ["python"]}), ("in Gujarat", {"state": "Gujarat", "city": None})])
def test_a_short_answer_changes_the_search(text, change):
    before = parse("marketing internships in mumbai").filters
    assert parse(text, before).filters.model_dump() == before.model_dump() | change


def test_unpaid_ends_a_paid_filter_and_is_reported():
    earlier = parse("paid internships in pune above 10000").filters
    changed = parse("unpaid ones", earlier)
    assert (changed.filters.paid, changed.filters.min_pay, changed.filters.city) == (False, None, "Pune")
    assert changed.unused == ["unpaid"]
