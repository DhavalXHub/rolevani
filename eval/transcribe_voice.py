"""Save what the speech service hears in each clip to voice/heard.json. Usage: GROQ_API_KEY=... python transcribe_voice.py"""
import json
import time
from pathlib import Path

import httpx

from rolevani.llm import transcribe

HERE = Path(__file__).parent / "voice"
SECONDS_BETWEEN = 3.2  # The free plan allows 20 requests a minute.


def main():
    heard = {}
    for clip in sorted(HERE.glob("*.ogg")):
        started = time.perf_counter()
        while True:
            try:
                text = transcribe(clip.read_bytes(), "audio/ogg")
                break
            except httpx.HTTPStatusError as error:
                if error.response.status_code != 429:
                    raise
                time.sleep(float(error.response.headers.get("retry-after", 20)))
                started = time.perf_counter()
        heard[clip.stem] = {"text": text, "seconds": round(time.perf_counter() - started, 2)}
        time.sleep(SECONDS_BETWEEN)
    (HERE / "heard.json").write_text(json.dumps(heard, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(heard), "clips transcribed")


if __name__ == "__main__":
    main()
