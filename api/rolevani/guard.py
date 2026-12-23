"""Who is asking, and whether they may: sessions, roles, same-site checks and limits."""
import base64
import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import Depends, HTTPException, Request

from .db import connect

COOKIES = ("__Secure-better-auth.session_token", "better-auth.session_token")

# action: (per guest or user, everyone together, window in seconds)
LIMITS = {
    # A hostel or college shares one address, so this is far above what one person needs.
    "search": (240, 3_000, 60),
    "check": (30, 300, 60),
    "read": (60, 400, 86_400),
    "voice": (20, 80, 86_400),
    "draft": (30, 150, 86_400),
    "upload": (10, 200, 86_400),
    "send": (10, 100, 86_400),
    "change": (120, 3_000, 60),
}
MESSAGES = {
    "voice": "Voice search has reached today's limit. You can still type.",
    "draft": "Drafting has reached today's limit. You can still write your own note.",
    "send": "You can send 10 applications a day. Try again tomorrow, or use the Gmail link.",
    "upload": "That is enough uploads for today. Try again tomorrow.",
}


@dataclass(frozen=True)
class User:
    id: str
    email: str
    name: str

    @property
    def is_admin(self):
        admin = os.environ.get("ADMIN_EMAIL", "").strip().lower()
        return bool(admin) and self.email.lower() == admin


def _session_token(request):
    secret = os.environ["BETTER_AUTH_SECRET"].encode()
    for name in COOKIES:
        token, _, signature = unquote(request.cookies.get(name, "")).rpartition(".")
        expected = base64.b64encode(hmac.new(secret, token.encode(), hashlib.sha256).digest()).decode()
        if token and hmac.compare_digest(signature.encode(), expected.encode()):
            return token
    return None


def optional_user(request: Request) -> User | None:
    token = _session_token(request)
    if token is None:
        return None
    with connect() as connection:
        row = connection.execute(
            """SELECT person.id, person.email, person.name FROM session
               JOIN "user" person ON person.id = session."userId"
               WHERE session.token = %s AND session."expiresAt" > now() AND person."emailVerified" """,
            (token,),
        ).fetchone()
        if row:
            connection.execute("""UPDATE "user" SET last_seen_at = now() WHERE id = %s AND last_seen_at < now() - interval '1 day'""", (row["id"],))
    return User(**row) if row else None


def signed_in(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise HTTPException(401, "Sign in to use this.")
    return user


def admin(user: Annotated[User, Depends(signed_in)]) -> User:
    if not user.is_admin:
        raise HTTPException(404, "Not found.")
    return user


def is_same_site(request):
    """Browsers always send Origin with a request that changes something."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return True
    origin = urlsplit(request.headers.get("origin", "")).netloc
    allowed = urlsplit(os.environ.get("BETTER_AUTH_URL", "")).netloc
    hosts = {allowed, request.headers.get("x-forwarded-host") or request.headers.get("host")}
    return bool(origin) and origin in hosts


def visitor(request, user=None):
    if user:
        return f"user:{user.id}"
    address = request.headers.get("x-vercel-forwarded-for") or (request.client.host if request.client else "unknown")
    digest = hmac.new(os.environ["BETTER_AUTH_SECRET"].encode(), address.encode(), hashlib.sha256).hexdigest()
    return f"guest:{digest[:32]}"


def spend(connection, who, action):
    """Count one use, for the visitor and for everyone. Raise 429 when either limit is passed."""
    each, everyone, seconds = LIMITS[action]

    def count(name):
        return connection.execute(
            """INSERT INTO usage_counts (who, action, window_start)
               VALUES (%(who)s, %(action)s, to_timestamp(floor(extract(epoch FROM now()) / %(seconds)s) * %(seconds)s))
               ON CONFLICT (who, action, window_start) DO UPDATE SET used = usage_counts.used + 1 RETURNING used""",
            {"who": name, "action": action, "seconds": seconds},
        ).fetchone()["used"]

    # A request refused for its own visitor must not use up what everyone shares.
    is_refused = count(who) > each or count("everyone") > everyone
    connection.commit()
    if is_refused:
        raise HTTPException(429, MESSAGES.get(action, "That was a lot of requests. Wait a minute and try again."),
                            headers={"Retry-After": str(min(seconds, 3600))})


def limit(action):
    """A route dependency that counts the request against a limit."""
    def check(request: Request, user: Annotated[User | None, Depends(optional_user)]):
        with connect() as connection:
            spend(connection, visitor(request, user), action)
    return Depends(check)
