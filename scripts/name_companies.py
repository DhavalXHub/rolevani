"""Write the proper spelling of each company into config/boards.json.

Lever and Ashby feeds give only a short name such as "elevenlabs". The company's own listings spell it
properly, so this takes the most common spelling from them. Usage: DATABASE_URL=... python name_companies.py
"""
import json
import os
import re
from collections import Counter
from pathlib import Path

import psycopg

BOARDS = Path(__file__).parents[1] / "config" / "boards.json"
AT_LEAST = 3


def spelling(slug, texts):
    letters = [re.escape(letter) for letter in slug if letter.isalnum()]
    pattern = re.compile(r"(?<![\w@/.-])" + r"[ .-]?".join(letters) + r"(?![\w@/-]|\.\w)", re.I)
    found = Counter(match.group() for text in texts for match in pattern.finditer(text))
    named = [(count, name) for name, count in found.items() if name != name.lower() and count >= AT_LEAST]
    # "ACME" in a heading is less likely to be the name than "Acme", unless nothing else is used.
    return max(named, key=lambda item: (not (item[1].isupper() and len(item[1]) > 4), item[0]), default=(0, None))[1]


def main():
    boards = json.loads(BOARDS.read_text(encoding="utf-8"))
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        rows = connection.execute(
            """SELECT feed.source, feed.slug, array_agg(listing.description) FROM listings listing
               JOIN feeds feed ON feed.id = listing.feed_id WHERE feed.source IN ('lever', 'ashby') GROUP BY 1, 2"""
        ).fetchall()
    names = {(source, slug): spelling(slug, texts[:20]) for source, slug, texts in rows}
    for board in boards:
        if name := names.get((board["source"], board["slug"])):
            board["company"] = name
    BOARDS.write_text(json.dumps(boards, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(sorted(name for name in names.values() if name))
    print("no better spelling:", sorted(slug for (_, slug), name in names.items() if not name))


if __name__ == "__main__":
    main()
