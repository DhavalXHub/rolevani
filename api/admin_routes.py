"""Routes for the one admin. To anyone else they do not exist."""
import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from rolevani import search
from rolevani.collect import close_feed
from rolevani.db import connect
from rolevani.guard import LIMITS, User, admin

router = APIRouter(prefix="/api/py/admin")
Admin = Annotated[User, Depends(admin)]


class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on: bool


def note(connection, user, what, **detail):
    connection.execute("INSERT INTO audit_log (admin_id, what, detail) VALUES (%s, %s, %s)", (user.id, what, json.dumps(detail)))


@router.get("")
def overview(user: Admin):
    with connect() as connection:
        def rows(query):
            return connection.execute(query).fetchall()
        return {
            "coverage": search.coverage(connection),
            "runs": rows("SELECT * FROM collector_runs ORDER BY id DESC LIMIT 10"),
            "failing": rows("SELECT id, source, slug, failures, last_error, enabled FROM feeds WHERE failures > 0 OR NOT enabled ORDER BY failures DESC LIMIT 50"),
            "settings": {row["name"]: row["value"] for row in rows("SELECT name, value FROM settings")},
            "limits": {name: {"each": each, "everyone": everyone, "seconds": seconds} for name, (each, everyone, seconds) in LIMITS.items()},
            "today": rows("SELECT action, sum(used) AS used FROM usage_counts WHERE who = 'everyone' AND window_start > now() - interval '1 day' GROUP BY action ORDER BY action"),
            "database_mb": rows("SELECT round(pg_database_size(current_database()) / 1048576.0) AS mb")[0]["mb"],
            "audit": rows("SELECT what, detail, at FROM audit_log ORDER BY id DESC LIMIT 20"),
        }


@router.put("/settings/{name}")
def change_setting(name: Literal["ai_enabled", "sending_enabled"], switch: Switch, user: Admin):
    with connect() as connection:
        connection.execute("UPDATE settings SET value = %s WHERE name = %s", (json.dumps(switch.on), name))
        note(connection, user, "setting", name=name, on=switch.on)
    return {"name": name, "on": switch.on}


@router.put("/feeds/{feed_id}")
def change_feed(feed_id: int, switch: Switch, user: Admin):
    with connect() as connection:
        feed = connection.execute("UPDATE feeds SET enabled = %s, failures = 0, next_check_at = now() WHERE id = %s RETURNING source, slug",
                                  (switch.on, feed_id)).fetchone()
        if feed is None:
            raise HTTPException(404, "Not found.")
        if not switch.on:
            close_feed(connection, feed_id)
        note(connection, user, "source", source=feed["source"], slug=feed["slug"], on=switch.on)
    return {"id": feed_id, "on": switch.on}
