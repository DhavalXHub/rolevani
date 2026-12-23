import time
from datetime import date

import pytest

from rolevani.parse import parse
from rolevani.study import read_graduation_years, read_start

POSTED = date(2026, 12, 20)


@pytest.mark.parametrize("text, expected", [
    ("The internship starts in January 2027.", date(2027, 1, 1)),
    ("Start date: 15 Jan 2027", date(2027, 1, 1)),
    ("Starting from February, for three months.", date(2027, 2, 1)),
    ("Immediate joiners preferred.", date(2026, 12, 1)),
    ("Founded in January 2019, we build tools.", None),
    ("You may start your day at nine.", None),
])
def test_start(text, expected):
    assert read_start(text, POSTED) == expected


@pytest.mark.parametrize("text, expected", [
    ("Open to the 2027 batch only.", [2027]),
    ("Batch of 2026/2027 can apply.", [2026, 2027]),
    ("Graduating between 2026 and 2027", [2026, 2027]),
    ("Final-year or pre-final year students", [2027, 2028]),
    ("We raised money in 2024 from investors.", None),
    ("Our first year was hard.", None),
])
def test_graduation_years(text, expected):
    assert read_graduation_years(text, POSTED) == expected


def test_requests():
    found = parse("ai internships starting in january for 2027 batch").filters
    assert found.start_month.endswith("-01")
    assert found.graduation_year == 2027
    assert found.words == ""
    assert parse("internships for final year students").filters.graduation_year in (date.today().year, date.today().year + 1)


@pytest.mark.parametrize("text", ["2027" + " &" * 5000, "batch 2027" + " and" * 5000, "start" + " " * 9000, " " * 9000 + "km"])
def test_no_text_makes_reading_slow(text):
    started = time.perf_counter()
    read_start(text, POSTED)
    read_graduation_years(text, POSTED)
    parse(text[:300])
    assert time.perf_counter() - started < 0.5


@pytest.mark.parametrize("text", ["Start date may vary.", "Interns joining may be asked to relocate.", "Our financial year begins in April."])
def test_words_that_are_not_a_start_date(text):
    assert read_start(text, POSTED) is None


@pytest.mark.parametrize("text", ["Start date: May 2027", "Starting in May 2027", "Joining 5 May 2027"])
def test_starting_in_may(text):
    assert read_start(text, POSTED) == date(2027, 5, 1)
