"""Ask a language model for JSON: Gemini first, then Groq. Tests replace `providers` or set LLM_MOCK."""
import json
import logging
import os

import httpx

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
SPEECH_MODEL = "whisper-large-v3-turbo"
TIMEOUT = httpx.Timeout(20, connect=5)
log = logging.getLogger("rolevani")


class ModelUnavailable(RuntimeError):
    pass


def ask_gemini(system, prompt, timeout):
    reply = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=timeout,
        json={"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3, "maxOutputTokens": 4000}},
    )
    reply.raise_for_status()
    return json.loads(reply.json()["candidates"][0]["content"]["parts"][-1]["text"])


def ask_groq(system, prompt, timeout):
    reply = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}, timeout=timeout,
        json={"model": GROQ_MODEL, "temperature": 0.3, "max_tokens": 4000, "reasoning_effort": "low", "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
    )
    reply.raise_for_status()
    return json.loads(reply.json()["choices"][0]["message"]["content"])


def providers():
    if os.environ.get("LLM_MOCK"):
        return []
    available = [("gemini", "GEMINI_API_KEY", ask_gemini), ("groq", "GROQ_API_KEY", ask_groq)]
    return [(name, ask) for name, key, ask in available if os.environ.get(key)]


def ask_json(system, prompt, accept, timeout=TIMEOUT, first="gemini"):
    """Return (provider, accept(reply)) from the first provider whose reply `accept` allows."""
    for name, ask in sorted(providers(), key=lambda provider: provider[0] != first):
        try:
            return name, accept(ask(system, prompt, timeout))
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            # The reason only. The prompt and reply may hold personal details.
            log.warning(json.dumps({"provider": name, "problem": type(error).__name__,
                                    "status": getattr(getattr(error, "response", None), "status_code", None)}))
    raise ModelUnavailable("No language model gave a usable reply.")


# Names that the speech service otherwise mishears.
SPEECH_HINT = (
    "Paid AI internships near Ahmedabad with stipend. Jobs for freshers in Bengaluru, Pune, Mumbai, Chennai, Hyderabad, "
    "Delhi, Noida, Gurugram, Kolkata, Kochi, Jaipur, Indore, Nagpur, Surat, Vadodara, Rajkot, Gandhinagar, Vapi, "
    "Coimbatore, Lucknow, Bhopal, Chandigarh, Visakhapatnam, Mysuru, Nashik, Bhubaneswar. Work from home, lakh."
)


def transcribe(audio, content_type):
    extension = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/wav": "wav", "audio/mpeg": "mp3"}[content_type]
    reply = httpx.post(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"}, timeout=TIMEOUT,
        files={"file": (f"speech.{extension}", audio, content_type)},
        data={"model": SPEECH_MODEL, "language": "en", "temperature": "0",
              "prompt": SPEECH_HINT},
    )
    reply.raise_for_status()
    return reply.json()["text"].strip()
