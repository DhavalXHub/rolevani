"""Time searches one after another and save the middle and slow end, in milliseconds, to eval/speed.json.

From api/:  uv run python ../scripts/measure_speed.py https://rolevani.vercel.app
"""
import json
import sys
import time
from pathlib import Path

import httpx

SENTENCES = """ai internships in bengaluru|paid internships in mumbai|software internships|marketing jobs|data jobs in pune
hr internships|design jobs in bengaluru|fresher jobs in hyderabad|python jobs in bengaluru|sales jobs in delhi|finance jobs in mumbai
remote jobs|internships in gurugram|security jobs|product jobs in bengaluru|jobs in ahmedabad|internships in noida|react jobs|legal jobs
cloud jobs in hyderabad|jobs in chennai|electrical jobs in gurugram|supply chain jobs|java jobs in pune|customer support jobs
jobs in surat|jobs in kolkata|jobs in jaipur|remote design jobs|paid remote jobs""".replace("\n", "|").split("|")
PAUSE = 0.3


def summary(times):
    times = sorted(times)
    return {"p50": round(times[len(times) // 2]), "p95": round(times[int(len(times) * 0.95)]), "count": len(times)}


def main(origin):
    found = {"read the sentence": [], "search": [], "sentence to results": []}
    with httpx.Client(base_url=origin, headers={"Origin": origin}, timeout=30) as client:
        client.get("/api/py/topics")
        for sentence in SENTENCES:
            started = time.perf_counter()
            reply = client.post("/api/py/understand", json={"text": sentence})
            reply.raise_for_status()
            read = time.perf_counter()
            client.get("/api/py/listings", params={"filters": json.dumps(reply.json()["filters"])}).raise_for_status()
            done = time.perf_counter()
            for name, seconds in (("read the sentence", read - started), ("search", done - read), ("sentence to results", done - started)):
                found[name].append(1000 * seconds)
            time.sleep(PAUSE)
    text = json.dumps({"address": origin} | {name: summary(times) for name, times in found.items()}, indent=1)
    (Path(__file__).parents[1] / "eval/speed.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1])
