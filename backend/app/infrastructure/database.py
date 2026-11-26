"""Request-scoped transactions using Astrict's transaction-pooled connection."""
import os
from contextlib import contextmanager

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row


@contextmanager
def session():
    url = os.getenv("DATABASE_POOLED_URL") or os.getenv("DATABASE_URL")
    if not url:
        raise HTTPException(503, "Database is not configured")
    with psycopg.connect(url, connect_timeout=5, row_factory=dict_row) as connection:
        yield connection
