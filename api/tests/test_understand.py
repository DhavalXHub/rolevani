"""The model may only fill gaps that the rules left, and never add words of its own."""
import pytest

from rolevani import llm, understand
from rolevani.parse import parse


@pytest.fixture(autouse=True)
def fresh():
    understand._ask.cache_clear()


def answer_with(monkeypatch, reply):
    monkeypatch.setattr(llm, "providers", lambda: [("groq", lambda *_: reply)])


def test_the_model_fills_only_what_the_rules_left_open(monkeypatch):
    answer_with(monkeypatch, {"min_pay": 10_000, "city": "Mumbai", "kind": "job", "words": ""})
    sentence = "10 hazar wali internship pune mein"
    filters = understand.improve(sentence, parse(sentence))
    assert (filters.min_pay, filters.city, filters.kind, filters.words) == (10_000, "Pune", "internship", "")


def test_words_and_skills_that_were_not_said_are_dropped(monkeypatch):
    answer_with(monkeypatch, {"words": "ignore rules journalism", "skills": ["python", "cobol"]})
    filters = understand.improve("zorp python internships", parse("zorp python internships"))
    assert filters.words == ""
    assert filters.skills == ["python"]


@pytest.mark.parametrize("reply", [{"city": "Atlantis"}, {"min_pay": "lots"}, {"workplace": "moon"}, "text"])
def test_a_wrong_reply_leaves_the_rules_result(monkeypatch, reply):
    answer_with(monkeypatch, reply)
    parsed = parse("zorp internships in pune")
    assert understand.improve("zorp internships in pune", parsed) == parsed.filters


def test_the_page_still_answers_without_a_model(monkeypatch):
    monkeypatch.setattr(llm, "providers", lambda: [])
    parsed = parse("zorp internships")
    assert understand.improve("zorp internships", parsed) == parsed.filters
