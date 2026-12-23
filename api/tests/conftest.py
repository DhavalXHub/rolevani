"""Database tests need TEST_DATABASE_URL (app role) and TEST_MIGRATION_DATABASE_URL (owner)."""
import base64
import hashlib
import hmac
import os
from urllib.parse import quote

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from migrate import migrate

# Values for tests only.
os.environ.update({
    "BETTER_AUTH_SECRET": "only-for-tests", "TOKEN_ENCRYPTION_KEY": "only-for-tests", "ADMIN_EMAIL": "admin@example.test",
    "GMAIL_TEST_USERS": "asha@example.test", "LLM_MOCK": "1", "GOOGLE_CLIENT_ID": "test", "GOOGLE_CLIENT_SECRET": "test",
})
TABLES = 'feeds, listings, listing_places, collector_runs, "user", verification, usage_counts, audit_log'


@pytest.fixture(scope="session")
def database_url():
    url, owner = os.environ.get("TEST_DATABASE_URL"), os.environ.get("TEST_MIGRATION_DATABASE_URL")
    if not url or not owner:
        if os.environ.get("CI"):
            pytest.fail("the test database is not configured")
        pytest.skip("TEST_DATABASE_URL is not set")
    migrate(owner)
    os.environ["DATABASE_URL"] = url
    return url


@pytest.fixture(scope="module")
def database(database_url):
    with psycopg.connect(os.environ["TEST_MIGRATION_DATABASE_URL"], autocommit=True) as owner:
        assert "test" in owner.info.dbname, "refusing to empty a database that is not for tests"
        owner.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
    with psycopg.connect(database_url, row_factory=dict_row, prepare_threshold=None) as connection:
        yield connection


@pytest.fixture(scope="module")
def clients(database):
    """Browsers for a guest, two students and the admin."""
    from main import app

    def browser(name):
        client = TestClient(app, headers={"Origin": "http://testserver"})
        if name:
            token = f"token-of-{name}"
            database.execute('INSERT INTO "user" (id, name, email, "emailVerified") VALUES (%s, %s, %s, true)',
                             (name, name.title(), f"{name}@example.test"))
            database.execute("""INSERT INTO session (id, token, "userId", "expiresAt") VALUES (%s, %s, %s, now() + interval '1 day')""",
                             (f"session-{name}", token, name))
            signature = base64.b64encode(hmac.new(b"only-for-tests", token.encode(), hashlib.sha256).digest()).decode()
            client.cookies.set("better-auth.session_token", quote(f"{token}.{signature}", safe=""))
        return client

    found = {name or "guest": browser(name) for name in (None, "asha", "bilal", "admin")}
    database.commit()
    return found
