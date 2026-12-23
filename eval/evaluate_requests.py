"""How often does the rule-based reader give the right filters for a sentence?"""
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from unittest.mock import patch

from rolevani import parse as reader
from rolevani import understand
from rolevani.filters import Filters
from rolevani.places import city_index

HERE = Path(__file__).parent
# Sentences such as "final year" depend on today, so the test fixes the day on which it was written.
WRITTEN_ON = date(2026, 12, 23)


class FixedDate(date):
    @classmethod
    def today(cls):
        return WRITTEN_ON


def rows(name):
    lines = (HERE / name).read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines if line and not line.startswith("#")]


def read(sentences, answers):
    """Read as the app does. `answers` holds saved model replies, or is empty to test the rules alone."""
    found = None
    for sentence in sentences:
        parsed = reader.parse(sentence, found)
        found = parsed.filters
        if parsed.unexplained and answers.get(sentence):
            with patch.object(understand, "_ask", lambda text, _: Filters(**answers[text])):
                found = understand.improve(sentence, parsed)
    return found.model_dump()


def expect(wanted):
    """The label may name a place that the app does not know. That counts as a failure, not as an error."""
    filters = Filters().model_dump() | json.loads(wanted)
    city = city_index().get((filters["city"] or "").lower())
    return filters | ({"city": city.name} if city else {})


def evaluate(answers=None):
    answers = answers or {}
    cases = [(split, [text], wanted) for split, text, wanted in rows("requests.tsv")]
    cases += [(split, [first, second], wanted) for split, first, second, wanted in rows("follow_ups.tsv")]
    results, failures = {}, []
    with patch.object(reader, "date", FixedDate):
        for part in ("tune", "test"):
            fields, exact, chosen = defaultdict(lambda: [0, 0, 0]), 0, [case for case in cases if case[0] == part]
            for _, sentences, wanted in chosen:
                expected, got = expect(wanted), read(sentences, answers)
                expected["skills"], got["skills"] = sorted(expected["skills"]), sorted(got["skills"])
                empty = Filters().model_dump()
                wrong = {name: got[name] for name in got if got[name] != expected[name]}
                exact += not wrong
                for name in got:
                    if got[name] == expected[name] != empty[name]:
                        fields[name][0] += 1
                    elif got[name] != expected[name]:
                        fields[name][1] += got[name] != empty[name]
                        fields[name][2] += expected[name] != empty[name]
                if wrong:
                    failures.append({"split": part, "said": " / ".join(sentences), "got": wrong, "wanted": {name: expected[name] for name in wrong}})
            results[part] = {
                "sentences": len(chosen), "all_filters_right": exact, "share": round(exact / len(chosen), 3),
                "fields": {name: {"right": right, "wrong_or_extra": extra, "missed": missed} for name, (right, extra, missed) in sorted(fields.items())},
            }
    return results | {"failures": failures}
