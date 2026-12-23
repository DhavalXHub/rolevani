"""Routes for signed-in users. Each one acts only on the signed-in user's own data."""
import hashlib
import json
import os
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from rolevani import applications, gmail, search
from rolevani.db import connect
from rolevani.draft import write_draft
from rolevani.guard import User, limit, optional_user, signed_in, spend, visitor
from rolevani.match import match
from rolevani.profile import Facts, Link
from rolevani.resume import MAX_BYTES, ResumeError, extract_text, suggest_facts

router = APIRouter(prefix="/api/py")
Me = Annotated[User, Depends(signed_in)]
TOO_LARGE = "The file is larger than 2 MB. Export a smaller PDF and try again."


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProfileChange(Body):
    facts: Facts
    confirm: bool = False


class SaveListing(Body):
    listing_id: int


class PastedListing(Body):
    title: str = Field(min_length=2, max_length=160)
    company: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=20, max_length=20_000)
    link: Link = ""


class Answer(Body):
    question: str = Field(max_length=300)
    answer: str = Field(max_length=3_000)


class ApplicationChange(Body):
    status: applications.Status | None = None
    subject: str | None = Field(None, min_length=3, max_length=200, pattern=r"^[^\r\n]*$")
    note: str | None = Field(None, max_length=5_000)
    answers: list[Answer] | None = Field(None, max_length=12)
    private_notes: str | None = Field(None, max_length=5_000)


class Approval(Body):
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


def switch_is_on(connection, name):
    return connection.execute("SELECT value FROM settings WHERE name = %s", (name,)).fetchone()["value"] is True


def saved_facts(connection, user):
    row = connection.execute("SELECT facts FROM profiles WHERE user_id = %s AND confirmed_at IS NOT NULL", (user.id,)).fetchone()
    return Facts.model_validate(row["facts"]) if row else None


def may_send(user):
    """Google has not reviewed the app, so only approved test users may send from here."""
    listed = {address.strip().lower() for address in os.environ.get("GMAIL_TEST_USERS", "").split(",") if address.strip()}
    return user.is_admin or user.email.lower() in listed


def gmail_account(connection, user):
    return connection.execute(
        """SELECT id, "refreshToken" AS token FROM account WHERE "userId" = %s AND "providerId" = 'google'
           AND "refreshToken" IS NOT NULL""", (user.id,)).fetchone()


@router.get("/me")
def who_am_i(user: Annotated[User | None, Depends(optional_user)]):
    if user is None:
        return {"signed_in": False}
    with connect() as connection:
        return {"signed_in": True, "name": user.name, "email": user.email, "is_admin": user.is_admin, "may_send": may_send(user),
                "gmail_connected": gmail_account(connection, user) is not None}


@router.get("/profile")
def read_profile(user: Me):
    with connect() as connection:
        profile = connection.execute("SELECT facts, confirmed_at FROM profiles WHERE user_id = %s", (user.id,)).fetchone()
        resume = connection.execute("SELECT filename, uploaded_at FROM resumes WHERE user_id = %s", (user.id,)).fetchone()
    return {"facts": profile["facts"] if profile else Facts(full_name=user.name, email=user.email).model_dump(),
            "confirmed_at": profile and profile["confirmed_at"], "resume": resume}


@router.put("/profile", dependencies=[limit("change")])
def write_profile(change: ProfileChange, user: Me):
    with connect() as connection:
        connection.execute(
            """INSERT INTO profiles (user_id, facts, confirmed_at) VALUES (%(user)s, %(facts)s, CASE WHEN %(confirm)s THEN now() END)
               ON CONFLICT (user_id) DO UPDATE SET facts = EXCLUDED.facts, confirmed_at = EXCLUDED.confirmed_at, updated_at = now()""",
            {"user": user.id, "facts": change.facts.model_dump_json(), "confirm": change.confirm})
    return read_profile(user)


@router.post("/resume", dependencies=[limit("upload")])
async def upload_resume(request: Request, user: Me, consent: Annotated[bool, Query()] = False,
                        filename: Annotated[str, Query(max_length=120)] = "resume.pdf"):
    if not consent:
        raise HTTPException(422, "Agree to storing your resume before you upload it.")
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        raise HTTPException(413, TOO_LARGE)
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > MAX_BYTES:
            raise HTTPException(413, TOO_LARGE)
    return await run_in_threadpool(save_resume, bytes(content), filename, user)


def save_resume(content, filename, user):
    try:
        facts = suggest_facts(extract_text(content))
    except ResumeError as error:
        raise HTTPException(422, str(error)) from error
    safe_name = re.sub(r"[^\w .()-]", "", filename).strip(" .")[:80] or "resume"
    safe_name = safe_name if safe_name.lower().endswith(".pdf") else f"{safe_name}.pdf"
    with connect() as connection:
        connection.execute(
            """INSERT INTO resumes (user_id, filename, content, sha256, consented_at) VALUES (%s, %s, %s, %s, now())
               ON CONFLICT (user_id) DO UPDATE SET filename = EXCLUDED.filename, content = EXCLUDED.content,
                   sha256 = EXCLUDED.sha256, consented_at = now(), uploaded_at = now()""",
            (user.id, safe_name, content, hashlib.sha256(content).hexdigest()))
    return {"filename": safe_name, "suggested": facts}


@router.get("/resume")
def download_resume(user: Me):
    with connect() as connection:
        resume = connection.execute("SELECT filename, content FROM resumes WHERE user_id = %s", (user.id,)).fetchone()
    if resume is None:
        raise HTTPException(404, "You have not uploaded a resume.")
    return Response(bytes(resume["content"]), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{resume["filename"].encode("ascii", "ignore").decode()}"',
        "X-Content-Type-Options": "nosniff"})


@router.delete("/resume")
def delete_resume(user: Me):
    with connect() as connection:
        connection.execute("DELETE FROM resumes WHERE user_id = %s", (user.id,))
    return {"deleted": True}


@router.get("/applications")
def list_applications(user: Me):
    with connect() as connection:
        return applications.load_all(connection, user)


@router.post("/applications", status_code=201, dependencies=[limit("change")])
def save_listing(body: SaveListing, user: Me):
    with connect() as connection:
        return applications.save(connection, user, body.listing_id)


@router.post("/applications/pasted", status_code=201, dependencies=[limit("change")])
def save_pasted_listing(body: PastedListing, user: Me):
    with connect() as connection:
        return applications.save_pasted(connection, user, body.title, body.company, body.text, body.link)


@router.get("/applications/{application_id}")
def show_application(application_id: int, user: Me):
    with connect() as connection:
        application = applications.load(connection, user, application_id)
        return application | {"events": applications.events(connection, user, application_id)}


@router.patch("/applications/{application_id}", dependencies=[limit("change")])
def change_application(application_id: int, change: ApplicationChange, user: Me):
    with connect() as connection:
        return applications.update(connection, user, application_id, change.model_dump(exclude_none=True))


@router.delete("/applications/{application_id}", dependencies=[limit("change")])
def delete_application(application_id: int, user: Me):
    with connect() as connection:
        application = applications.load(connection, user, application_id, lock=True)
        if application["send_started_at"]:
            raise HTTPException(409, "A sent application is kept, so that it is not sent again. Mark it as closed instead.")
        connection.execute("DELETE FROM applications WHERE id = %s AND user_id = %s", (application_id, user.id))
    return {"deleted": True}


@router.post("/applications/{application_id}/draft")
def draft_application(application_id: int, user: Me, request: Request):
    with connect() as connection:
        application = applications.load(connection, user, application_id)
        if application["send_started_at"]:
            raise HTTPException(409, "This application was already sent.")
        facts = applications.confirmed_facts(connection, user)
        spend(connection, visitor(request, user), "draft")
        use_model = switch_is_on(connection, "ai_enabled")
    drafted_by, draft = write_draft(facts, application["snapshot"], use_model)
    with connect() as connection:
        return applications.save_draft(connection, user, application_id, drafted_by, draft)


@router.get("/applications/{application_id}/email")
def preview_email(application_id: int, user: Me):
    with connect() as connection:
        message = applications.preview(connection, user, applications.load(connection, user, application_id))
        return message | {"from": user.email, "can_send": may_send(user) and gmail_account(connection, user) is not None}


@router.post("/applications/{application_id}/send")
def send_email(application_id: int, approval: Approval, user: Me, request: Request):
    with connect() as connection:
        applications.load(connection, user, application_id)
        if not switch_is_on(connection, "sending_enabled"):
            raise HTTPException(503, "Sending is turned off for now. Use the Gmail link instead.")
        account = gmail_account(connection, user)
        if not may_send(user) or account is None:
            raise HTTPException(403, "Connect Gmail first, or use the Gmail link.")
        spend(connection, visitor(request, user), "send")
        message = applications.claim_send(connection, user, application_id, approval.fingerprint)
        resume = connection.execute("SELECT filename, content FROM resumes WHERE user_id = %s AND sha256 = %s",
                                    (user.id, message["attachment_sha256"])).fetchone()
    # The reservation is saved. No connection is held while Google answers.
    try:
        if message["attachment"] and resume is None:
            raise gmail.Refused("Your resume changed. Check the message again.")
        message_id = gmail.send(account["token"], message, resume)
    except gmail.NotConnected as error:
        with connect() as connection:
            applications.release_send(connection, user, application_id)
            connection.execute('UPDATE account SET "refreshToken" = NULL WHERE id = %s', (account["id"],))
        raise HTTPException(409, "Nothing was sent, because Gmail is no longer connected. Connect it again.") from error
    except gmail.Refused as error:
        with connect() as connection:
            applications.release_send(connection, user, application_id)
        raise HTTPException(502, f"Nothing was sent. {error}") from error
    except gmail.Uncertain as error:
        with connect() as connection:
            applications.record(connection, application_id, "Gmail did not confirm the send")
        raise HTTPException(502, "Gmail did not confirm the message. Look in your Sent folder. We will not send it again.") from error
    with connect() as connection:
        applications.finish_send(connection, user, application_id, message_id)
        return applications.load(connection, user, application_id)


@router.delete("/gmail")
def disconnect_gmail(user: Me):
    with connect() as connection:
        account = gmail_account(connection, user)
        connection.execute("""UPDATE account SET "refreshToken" = NULL, scope = NULL WHERE "userId" = %s""", (user.id,))
        connection.commit()
    if account:
        gmail.revoke(account["token"])
    return {"connected": False}


@router.get("/matches")
def match_listings(user: Me, ids: Annotated[str, Query(pattern=r"^\d{1,12}(,\d{1,12}){0,49}$")]):
    """Score listings against the confirmed profile. Returns {} until a profile is confirmed."""
    with connect() as connection:
        facts = saved_facts(connection, user)
        if facts is None:
            return {}
        return {listing["id"]: match(facts, listing) for listing in search.many(connection, [int(key) for key in ids.split(",")])}


@router.get("/export")
def export_everything(user: Me):
    with connect() as connection:
        data = {"account": {"name": user.name, "email": user.email}, "profile": read_profile(user),
                "applications": [row | {"events": applications.events(connection, user, row["id"])}
                                 for row in applications.load_all(connection, user, with_text=True)]}
    return Response(json.dumps(data, default=str, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="rolevani-data.json"'})


@router.delete("/account")
def delete_account(user: Me):
    with connect() as connection:
        account = gmail_account(connection, user)
        connection.execute('DELETE FROM "user" WHERE id = %s', (user.id,))
        connection.execute("DELETE FROM usage_counts WHERE who = %s", (f"user:{user.id}",))
        connection.commit()
    if account:
        gmail.revoke(account["token"])
    return {"deleted": True}
