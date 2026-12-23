"""Send one approved message from the user's own Gmail account."""
import base64
import hashlib
import json
import logging
import os
import re
from email.message import EmailMessage
from urllib.parse import urlencode

import httpx
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SCOPE = "https://www.googleapis.com/auth/gmail.send"
log = logging.getLogger("rolevani")
TIMEOUT = httpx.Timeout(20, connect=5)


class NotConnected(RuntimeError):
    """Google no longer accepts the stored permission."""


class Refused(RuntimeError):
    """Gmail definitely did not send the message."""


class Uncertain(RuntimeError):
    """The message may or may not have been sent."""


def open_token(sealed):
    """Undo web/lib/sealToken.ts."""
    raw = base64.b64decode(sealed)
    key = hashlib.sha256(os.environ["TOKEN_ENCRYPTION_KEY"].encode()).digest()
    try:
        return AESGCM(key).decrypt(raw[:12], raw[12:], None).decode()
    except InvalidTag as error:
        raise NotConnected("The stored Gmail permission cannot be opened.") from error


def message_body(note, facts):
    contact = [facts.full_name, facts.phone, facts.linkedin, facts.github, facts.website]
    return f"Hello,\n\n{note.strip()}\n\nRegards,\n" + "\n".join(filter(None, contact))


def fingerprint(message):
    """Identify exactly what the user saw. A send is refused when anything differs."""
    return hashlib.sha256(json.dumps(message, sort_keys=True).encode()).hexdigest()


def compose_link(message):
    query = urlencode({"view": "cm", "fs": "1", "to": message["to"], "su": message["subject"], "body": message["body"]})
    return f"https://mail.google.com/mail/?{query}"


def build(message, resume):
    if not re.fullmatch(r"[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+", message["to"]):
        raise Refused("The address in the listing is not valid.")
    email = EmailMessage()
    email["To"] = message["to"]
    email["Subject"] = " ".join(message["subject"].split())
    email.set_content(message["body"])
    if resume:
        email.add_attachment(bytes(resume["content"]), maintype="application", subtype="pdf", filename=resume["filename"])
    return base64.urlsafe_b64encode(email.as_bytes()).decode()


def problem_in(reply):
    try:
        problem = reply.json()
    except ValueError:
        return {}
    return problem if isinstance(problem, dict) else {}


def access_token(refresh_token):
    try:
        reply = httpx.post("https://oauth2.googleapis.com/token", timeout=TIMEOUT, data={
            "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            "grant_type": "refresh_token", "refresh_token": refresh_token,
        })
    except httpx.HTTPError as error:
        raise Refused("Google could not be reached.") from error
    if reply.status_code == 400 and problem_in(reply).get("error") == "invalid_grant":
        raise NotConnected("Google ended the permission.")
    if reply.status_code != 200:
        raise Refused("Google did not answer. Try again in a minute.")
    return reply.json()["access_token"]


def revoke(sealed_token):
    """Tell Google to end the permission. Our copy is already gone, so a failure here is only logged."""
    try:
        httpx.post("https://oauth2.googleapis.com/revoke", timeout=TIMEOUT, data={"token": open_token(sealed_token)}).raise_for_status()
    except (httpx.HTTPError, NotConnected) as error:
        log.warning(json.dumps({"gmail": "revoke failed", "problem": type(error).__name__}))


def send(sealed_token, message, resume):
    """Send and return Gmail's message id."""
    raw = build(message, resume)
    token = access_token(open_token(sealed_token))
    try:
        reply = httpx.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", timeout=TIMEOUT,
                           headers={"Authorization": f"Bearer {token}"}, json={"raw": raw})
    except httpx.ConnectError as error:
        raise Refused("Gmail could not be reached.") from error
    except httpx.HTTPError as error:
        raise Uncertain("Gmail did not confirm the message.") from error
    if reply.status_code == 200:
        return reply.json()["id"]
    if reply.status_code >= 500:
        raise Uncertain("Gmail did not confirm the message.")
    # Gmail also answers 403 when a sending limit is reached, and then the permission is still good.
    if reply.status_code == 401 or (reply.status_code == 403 and "insufficient" in json.dumps(problem_in(reply)).lower()):
        raise NotConnected("Gmail refused the permission.")
    if reply.status_code in (403, 429):
        raise Refused("Gmail is refusing messages for now, perhaps because of its sending limit. Try again later.")
    raise Refused("Gmail did not accept the message.")
