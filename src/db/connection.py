from contextlib import contextmanager
from typing import Iterator
import psycopg2
from psycopg2.extensions import connection as PgConnection
import pgserver

from src.config import DATABASE_URL, PG_DATA_DIR


@contextmanager
def get_pg_connection() -> Iterator[PgConnection]:
    # Use external DATABASE_URL when configured; otherwise boot an isolated local pgserver cluster.
    if DATABASE_URL:
        conn = psycopg2.connect(DATABASE_URL)
        try:
            yield conn
        finally:
            conn.close()
        return

    PG_DATA_DIR.mkdir(parents=True, exist_ok=True)
    with pgserver.get_server(str(PG_DATA_DIR)) as srv:
        conn = psycopg2.connect(srv.get_uri())
        try:
            yield conn
        finally:
            conn.close()
