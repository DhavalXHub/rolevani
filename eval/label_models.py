"""Save what the model fallback answers for each sentence that the rules cannot fully read.

The answers are kept in read_by_model.json, so that scoring needs no key and gives the same result each time.
Usage: GEMINI_API_KEY=... GROQ_API_KEY=... python label_models.py
"""
import json
import time
from pathlib import Path
from unittest.mock import patch

from evaluate_requests import WRITTEN_ON, FixedDate, rows

from rolevani import parse as reader
from rolevani import understand

SECONDS_BETWEEN = 6


def main():
    answers = {}
    sentences = [text for _, text, _ in rows("requests.tsv")] + [text for _, _, text, _ in rows("follow_ups.tsv")]
    with patch.object(reader, "date", FixedDate):
        uncertain = [text for text in sentences if reader.parse(text).unexplained]
    for text in uncertain:
        try:
            answers[text] = understand._ask(text, WRITTEN_ON).model_dump()
        except understand.ModelUnavailable:
            answers[text] = None
        time.sleep(SECONDS_BETWEEN)
    path = Path(__file__).parent / "read_by_model.json"
    path.write_text(json.dumps(answers, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(len(answers), "sentences asked,", sum(answer is None for answer in answers.values()), "without an answer")


if __name__ == "__main__":
    main()
