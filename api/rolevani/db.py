"""Database access with a small connection pool, opened on first use."""
import os
from contextlib import contextmanager
from functools import cache

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


@cache
def _pool():
    # The hosted database pools connections itself, so prepared statements stay off.
    return ConnectionPool(
        os.environ["DATABASE_URL"], min_size=0, max_size=10, max_idle=60, timeout=10, open=True,
        kwargs={"row_factory": dict_row, "prepare_threshold": None}, check=ConnectionPool.check_connection,
    )


@contextmanager
def connect():
    with _pool().connection() as connection:
        yield connection
