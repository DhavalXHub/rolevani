"""A user's saved openings and applications. Every query is limited to the signed-in user."""
import json
import re
from typing import Literal
from urllib.parse import urlencode, urlsplit

from fastapi import HTTPException

from . import gmail
from .normalise import normalise
from .profile import Facts
from .sources import RawListing

SENDS_A_DAY = 10
MOST_KEPT = 500
ALREADY_SENT = "This application was already sent."
FORM_HOSTS = re.compile(r"(job-)?boards(\.eu)?\.greenhouse\.io|jobs(\.eu)?\.lever\.co|jobs\.ashbyhq\.com")
SNAPSHOT = ("title", "company", "description", "listing_url", "apply_url", "apply_email", "level", "cities", "workplace",
            "pay_status", "pay_min", "pay_max", "pay_period", "pay_quote", "duration_months", "warnings", "location_text")
Status = Literal["interested", "prepared", "applied", "interview", "offer", "closed"]
FIELDS = """application.id, application.listing_id, application.snapshot, application.status, application.subject,
    application.note, application.answers, application.claims, application.drafted_by, application.private_notes,
    application.send_started_at, application.sent_at, application.sent, application.created_at, application.updated_at,
    (listing.closed_at IS NOT NULL) AS is_closed"""


def method(snapshot):
    if snapshot.get("apply_email"):
        return "email"
    return "form" if snapshot.get("form_url") else "site"


def form_url(source, slug, external_id, apply_url):
    """Return the address of a form that the extension can fill, or None."""
    host = urlsplit(apply_url).hostname or ""
    if FORM_HOSTS.fullmatch(host):
        return apply_url
    # Many employers show Greenhouse jobs on their own site. Greenhouse also serves each form by itself.
    if source == "greenhouse":
        return "https://boards.greenhouse.io/embed/job_app?" + urlencode({"for": slug, "token": external_id})
    return None


def record(connection, application_id, what):
    connection.execute("INSERT INTO application_events (application_id, what) VALUES (%s, %s)", (application_id, what))


def load(connection, user, application_id, lock=False):
    """Read one application. With `lock`, nothing else can change or send it until this transaction ends."""
    row = connection.execute(
        f"""SELECT {FIELDS} FROM applications application LEFT JOIN listings listing ON listing.id = application.listing_id
            WHERE application.id = %s AND application.user_id = %s {"FOR UPDATE OF application" if lock else ""}""",  # noqa: S608  constants
        (application_id, user.id),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "That application was not found.")
    return row | {"method": method(row["snapshot"])}


def load_all(connection, user, with_text=False):
    """Return a user's applications. Without the text of each listing, hundreds of them stay a small answer."""
    fields = FIELDS if with_text else FIELDS.replace("application.snapshot,", "application.snapshot - 'description' AS snapshot,")
    rows = connection.execute(
        f"""SELECT {fields} FROM applications application LEFT JOIN listings listing ON listing.id = application.listing_id
            WHERE application.user_id = %s ORDER BY application.updated_at DESC, application.id DESC""",  # noqa: S608
        (user.id,),
    ).fetchall()
    return [row | {"method": method(row["snapshot"])} for row in rows]


def events(connection, user, application_id):
    return connection.execute(
        """SELECT event.what, event.at FROM application_events event
           JOIN applications application ON application.id = event.application_id
           WHERE application.id = %s AND application.user_id = %s ORDER BY event.id""",
        (application_id, user.id),
    ).fetchall()


def _add(connection, user, listing_id, snapshot):
    kept = connection.execute("SELECT count(*) AS n FROM applications WHERE user_id = %s", (user.id,)).fetchone()["n"]
    if kept >= MOST_KEPT:
        raise HTTPException(409, f"You can keep {MOST_KEPT} openings. Remove some you no longer need, then save this one.")
    # DO UPDATE without a change, so that saving twice returns the first one.
    row = connection.execute(
        """INSERT INTO applications (user_id, listing_id, snapshot, subject) VALUES (%s, %s, %s, %s)
           ON CONFLICT (user_id, listing_id) DO UPDATE SET user_id = EXCLUDED.user_id RETURNING id, xmax = 0 AS is_new""",
        (user.id, listing_id, json.dumps(snapshot, default=str), f"Application for {snapshot['title']}"[:200]),
    ).fetchone()
    if row["is_new"]:
        record(connection, row["id"], "Saved")
    return load(connection, user, row["id"])


def save(connection, user, listing_id):
    listing = connection.execute(
        f"""SELECT listing.id, feed.source, feed.slug, listing.external_id, {', '.join(f'listing.{name}' for name in SNAPSHOT)}
            FROM listings listing JOIN feeds feed ON feed.id = listing.feed_id
            WHERE listing.id = (SELECT coalesce(same_as, id) FROM listings WHERE id = %s)""",  # noqa: S608
        (listing_id,),
    ).fetchone()
    if listing is None:
        raise HTTPException(404, "This listing is no longer available.")
    slug, external_id = listing.pop("slug"), listing.pop("external_id")
    listing["form_url"] = form_url(listing["source"], slug, external_id, listing["apply_url"])
    return _add(connection, user, listing.pop("id"), listing)


def save_pasted(connection, user, title, company, text, link):
    """Read a listing the user pasted. The link is kept as text and never fetched."""
    raw = RawListing(external_id="", company=company, title=title, description=text, listing_url=link, apply_url=link, locations=[text[:3000]])
    row, _ = normalise(raw)
    snapshot = {name: row[name] for name in SNAPSHOT} | {"source": "pasted", "warnings": json.loads(row["warnings"]), "location_text": ""}
    return _add(connection, user, None, snapshot)


def update(connection, user, application_id, changes):
    before = load(connection, user, application_id, lock=True)
    if before["send_started_at"] and changes.keys() & {"subject", "note"}:
        raise HTTPException(409, "This application was already sent, so its message cannot change.")
    if before["status"] == "interested" and changes.get("note", "").strip():
        # Writing a note is preparing. The Interested page would otherwise offer to replace it with a draft.
        changes.setdefault("status", "prepared")
    if "answers" in changes:
        changes["answers"] = json.dumps(changes["answers"])
    if changes:
        names = [name for name in ("status", "subject", "note", "answers", "private_notes") if name in changes]
        connection.execute(
            f"UPDATE applications SET {', '.join(f'{name} = %({name})s' for name in names)}, updated_at = now() "  # noqa: S608
            "WHERE id = %(id)s AND user_id = %(user)s", changes | {"id": application_id, "user": user.id},
        )
    if changes.get("status", before["status"]) != before["status"]:
        record(connection, application_id, f"Marked as {changes['status']}")
    return load(connection, user, application_id)


def save_draft(connection, user, application_id, drafted_by, draft):
    answers = [{"question": answer.question, "answer": " ".join(s.text for s in answer.sentences)} for answer in draft.answers]
    claims = [{"text": s.text, "facts": s.facts} for s in [*draft.note, *(s for a in draft.answers for s in a.sentences)] if s.facts]
    connection.execute(
        """UPDATE applications SET note = %s, answers = %s, claims = %s, drafted_by = %s, updated_at = now(),
               status = CASE WHEN status = 'interested' THEN 'prepared' ELSE status END
           WHERE id = %s AND user_id = %s AND send_started_at IS NULL""",
        (" ".join(s.text for s in draft.note), json.dumps(answers), json.dumps(claims), drafted_by, application_id, user.id),
    )
    record(connection, application_id, "Draft written")
    return load(connection, user, application_id)


def confirmed_facts(connection, user):
    row = connection.execute("SELECT facts FROM profiles WHERE user_id = %s AND confirmed_at IS NOT NULL", (user.id,)).fetchone()
    if row is None:
        raise HTTPException(409, "Confirm your profile first. Only confirmed details are used.")
    return Facts.model_validate(row["facts"])


def preview(connection, user, application):
    """Return the exact message that would be sent. The recipient comes only from the listing."""
    if application["method"] != "email":
        raise HTTPException(409, "This employer does not take applications by email.")
    if not application["note"].strip():
        raise HTTPException(409, "Write a note first.")
    resume = connection.execute("SELECT filename, sha256 FROM resumes WHERE user_id = %s", (user.id,)).fetchone()
    message = {
        "to": application["snapshot"]["apply_email"], "subject": application["subject"],
        "body": gmail.message_body(application["note"], confirmed_facts(connection, user)),
        "attachment": resume["filename"] if resume else None, "attachment_sha256": resume["sha256"] if resume else None,
    }
    return message | {"fingerprint": gmail.fingerprint(message), "compose_link": gmail.compose_link(message)}


def claim_send(connection, user, application_id, seen):
    """Reserve the one and only send of this application, or say why not. Returns the message."""
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (user.id,))
        application = load(connection, user, application_id, lock=True)
        if application["send_started_at"]:
            raise HTTPException(409, ALREADY_SENT)
        message = preview(connection, user, application)
        if message["fingerprint"] != seen:
            raise HTTPException(409, "The message changed after you reviewed it. Check it again before sending.")
        earlier = connection.execute(
            """SELECT count(*) FILTER (WHERE send_started_at > now() - interval '1 day') AS today,
                   bool_or(lower(sent ->> 'to') = lower(%s) AND lower(snapshot ->> 'title') = lower(%s)) AS repeated
               FROM applications WHERE user_id = %s AND send_started_at IS NOT NULL""",
            (message["to"], application["snapshot"]["title"], user.id),
        ).fetchone()
        if earlier["repeated"]:
            raise HTTPException(409, "You already emailed this employer about this opening.")
        if earlier["today"] >= SENDS_A_DAY:
            raise HTTPException(429, "You can send 10 applications a day. Try again tomorrow, or use the Gmail link.")
        kept = {name: message[name] for name in ("to", "subject", "body", "attachment", "attachment_sha256")}
        connection.execute("UPDATE applications SET send_started_at = now(), sent = %s WHERE id = %s AND user_id = %s",
                           (json.dumps(kept), application_id, user.id))
    return message


def finish_send(connection, user, application_id, message_id):
    connection.execute(
        """UPDATE applications SET sent_at = now(), status = 'applied', updated_at = now(),
               sent = sent || jsonb_build_object('gmail_id', %s::text) WHERE id = %s AND user_id = %s""",
        (message_id, application_id, user.id))
    record(connection, application_id, "Email sent")


def release_send(connection, user, application_id):
    """Undo the reservation. Only for a message that definitely was not sent."""
    connection.execute("UPDATE applications SET send_started_at = NULL, sent = NULL WHERE id = %s AND user_id = %s AND sent_at IS NULL",
                       (application_id, user.id))
