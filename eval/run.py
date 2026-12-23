"""Score every saved evaluation set and write the numbers to docs/evaluation.json. Needs no key and no network.

From api/:  PYTHONPATH=.;../eval  uv run python ../eval/run.py
"""
import json
import re
from pathlib import Path

from evaluate_requests import evaluate, read

from rolevani.pay import read_pay
from rolevani.places import read_location

HERE = Path(__file__).parent


def load(name):
    path = HERE / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def share(right, total):
    return {"right": right, "of": total, "percent": round(100 * right / total, 1) if total else None}


def requests():
    result = {}
    for name, answers in (("rules_only", {}), ("with_model", load("read_by_model.json"))):
        scores = evaluate(answers)
        result[name] = {split: share(scores[split]["all_filters_right"], scores[split]["sentences"]) for split in ("tune", "test")}
        result[name]["wrong_in_test"] = [failure["said"] for failure in scores["failures"] if failure["split"] == "test"]
    return result


def word_errors(said, heard):
    """Count the words that must be added, dropped or changed to turn one list of words into the other."""
    row = list(range(len(heard) + 1))
    for index, word in enumerate(said, 1):
        previous, row[0] = row[0], index
        for place, other in enumerate(heard, 1):
            previous, row[place] = row[place], min(row[place] + 1, row[place - 1] + 1, previous + (word != other))
    return row[-1]


def voice():
    sentences = [line for line in (HERE / "voice/sentences.txt").read_text(encoding="utf-8").splitlines() if line]
    heard = load("voice/heard.json")
    if heard is None:
        return None
    simple = lambda text: re.sub(r"[^a-z0-9]+", " ", text.lower()).split()  # noqa: E731
    words_right = filters_right = errors = 0
    wrong = []
    for index, sentence in enumerate(sentences):
        text = heard[f"{index:02}"]["text"]
        words_right += simple(text) == simple(sentence)
        errors += word_errors(simple(sentence), simple(text))
        if read([text], {}) == read([sentence], {}):
            filters_right += 1
        else:
            wrong.append({"said": sentence, "heard": text})
    seconds = sorted(clip["seconds"] for clip in heard.values())
    said = sum(len(simple(sentence)) for sentence in sentences)
    return {"word_error_rate_percent": round(100 * errors / said, 1), "same_words": share(words_right, len(sentences)), "same_filters": share(filters_right, len(sentences)), "wrong": wrong,
            "seconds_p50": seconds[len(seconds) // 2], "seconds_p95": seconds[int(len(seconds) * 0.95)]}


def listings(name):
    rows, right, wrong = load(name), {"pay": 0, "cities": 0, "posted": 0}, []
    dated = sum(row["label"]["posted"] is not None for row in rows)
    for row in rows:
        label, pay = row["label"], read_pay(row["text"], None, row["internship"])
        amounts = [pay.minimum, pay.maximum, pay.period] if pay.minimum else None
        cities = sorted(city.name for city in read_location(row["place"].split(" / ")).cities)
        checks = {"pay": (pay.status, amounts) == (label["pay_status"], label["pay"]), "cities": cities == label["cities"],
                  "posted": label["posted"] is None or row["stored_date"] == label["posted"]}
        for field, is_right in checks.items():
            right[field] += is_right and not (field == "posted" and label["posted"] is None)
            if not is_right:
                wrong.append({"field": field, "title": row["title"], "place": row["place"][:80]})
    return {field: share(count, dated if field == "posted" else len(rows)) for field, count in right.items()} | {"wrong": wrong}


def pairs():
    rows = load("pairs.json")
    result = {}
    for run in ("merged_first_run", "merged_latest"):
        known = [row for row in rows if row.get(run) is not None]
        if known:
            merged = [row for row in known if row[run]]
            same = sum(row["same_opening"] for row in known)
            correct = sum(row["same_opening"] for row in merged)
            result[run] = share(sum(row[run] == row["same_opening"] for row in known), len(known)) | {
                "precision_percent": round(100 * correct / len(merged), 1), "recall_percent": round(100 * correct / same, 1),
                "merged_wrongly": len(merged) - correct, "missed": same - correct}
    return result


def searches():
    result = {}
    for run in ("searches_first_run", "searches_latest"):
        saved = load(f"{run}.json")
        if saved:
            shown = [listing["fits"] for search in saved for listing in search["results"]]
            result[run] = share(sum(shown), len(shown)) | {"searches": len(saved), "with_no_result": [search["search"] for search in saved if not search["results"]]}
    return result


def main():
    scores = {"requests": requests(), "voice": voice(), "listings_tune": listings("listings.json"),
              "listings_test": listings("listings_test.json"), "duplicate_pairs": pairs(), "search_top_ten": searches(),
              "live": load("live.json")}
    path = HERE.parent / "docs/evaluation.json"
    path.write_text(json.dumps(scores, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(scores, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
