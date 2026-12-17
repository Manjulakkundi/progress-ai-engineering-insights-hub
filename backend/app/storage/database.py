import logging
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

logger = logging.getLogger(__name__)


class DatabaseError(Exception):
    """Raised when PostgreSQL connection, pool acquisition, or query execution fails."""


class DatabasePoolManager:
    """Manages a bounded psycopg3 connection pool with strict timeouts."""

    def __init__(
        self,
        dsn: str,
        connect_timeout_seconds: int = 5,
        statement_timeout_ms: int = 8000,
        min_size: int = 1,
        max_size: int = 5,
    ) -> None:
        self._dsn = dsn
        self._connect_timeout = connect_timeout_seconds
        self._statement_timeout_ms = statement_timeout_ms
        self._pool = ConnectionPool(
            conninfo=dsn,
            min_size=min_size,
            max_size=max_size,
            open=False,
            kwargs={
                "connect_timeout": connect_timeout_seconds,
                "row_factory": dict_row,
                "options": f"-c statement_timeout={statement_timeout_ms}",
            },
        )
        self._opened = False

    def _ensure_open(self) -> None:
        if not self._opened:
            try:
                self._pool.open(wait=True, timeout=float(self._connect_timeout))
                self._opened = True
            except (psycopg.Error, PoolTimeout, OSError) as exc:
                logger.error("Failed to open PostgreSQL connection pool", extra={"ctx": {"error": type(exc).__name__}})
                raise DatabaseError("Database connection unavailable.") from exc

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        self._ensure_open()
        try:
            with self._pool.connection(timeout=float(self._connect_timeout)) as conn:
                yield conn
        except (psycopg.Error, PoolTimeout, OSError) as exc:
            logger.error("PostgreSQL operation failed", extra={"ctx": {"error": type(exc).__name__}})
            raise DatabaseError("Database query or connection timed out.") from exc

    def ping(self) -> bool:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                row = cur.fetchone()
                return bool(row and row.get("ok") == 1)

    def close(self) -> None:
        if self._opened:
            self._pool.close()
            self._opened = False
