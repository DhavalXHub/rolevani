"""Database tests need TEST_DATABASE_URL (app role) and TEST_MIGRATION_DATABASE_URL (owner)."""
import os

import psycopg
import pytest
from psycopg.rows import dict_row

from migrate import migrate

TABLES = "feeds, listings, listing_places, collector_runs"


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
