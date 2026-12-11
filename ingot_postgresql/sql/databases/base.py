"""The base of the databases of PostgreSQL, on psycopg 3."""

__all__ = ("PostgresqlDatabase",)

import abc
import itertools
import math
import typing as t
from collections.abc import AsyncGenerator

import psycopg
from ingot_sql.sql import (
    SqlDatabaseError,
    SqlIntegrityError,
    SqlTransientError,
    Statement,
)
from ingot_sql.sql.databases import BaseSqlDatabase
from ingots.puer import Slot

from ..queries import Postgresql, PostgresqlQueriesUnit

Connection: t.TypeAlias = psycopg.AsyncConnection[tuple[t.Any, ...]]

# a serialization failure, a deadlock, a lock not taken in time
TRANSIENT: t.Final = frozenset({"40001", "40P01", "55P03"})


class PostgresqlDatabase(BaseSqlDatabase[Connection, Postgresql]):
    """
    A database of PostgreSQL on psycopg 3: the pool of ingot-sql of its
    connections, each in autocommit out of a transaction, a transaction
    begun by ``BEGIN``. A lock held by another connection is waited for
    :meth:`_get_lock_timeout` seconds, ``lock_timeout``, then
    ``SqlTransientError``; the rows of ``fetch_all`` are read by a cursor of the
    server. Its ``queries``, a
    :class:`~ingot_postgresql.sql.queries.PostgresqlQueriesUnit`, give the
    ``BaseSqlTemplate`` of PostgreSQL.

    It takes its settings from the hooks, which a subclass implements:
    :meth:`_get_host`, :meth:`_get_port`, :meth:`_get_user`,
    :meth:`_get_password`, :meth:`_get_database`, :meth:`_get_timeout`,
    :meth:`_get_lock_timeout` and, of the base, :meth:`_get_pool_size`.
    """

    ROWS_A_BATCH: t.ClassVar[int] = 100

    queries = Slot(PostgresqlQueriesUnit)

    _cursors: itertools.count[int]

    @t.override
    def __init__(self) -> None:
        super().__init__()
        self._cursors = itertools.count()

    @t.override
    def __repr__(self) -> str:
        return (
            f"<{type(self).__qualname__} "
            f"{self._get_host()}:{self._get_port()}/{self._get_database()}>"
        )

    @abc.abstractmethod
    def _get_host(self) -> str:
        """The host of the server."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_host")

    @abc.abstractmethod
    def _get_port(self) -> int:
        """The port of the server."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_port")

    @abc.abstractmethod
    def _get_user(self) -> str:
        """The user to log in as."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_user")

    @abc.abstractmethod
    def _get_password(self) -> str:
        """Its password."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_password")

    @abc.abstractmethod
    def _get_database(self) -> str:
        """The database to connect to."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_database")

    @abc.abstractmethod
    def _get_timeout(self) -> float:
        """The seconds to wait to connect, rounded up to whole ones."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_timeout")

    @abc.abstractmethod
    def _get_lock_timeout(self) -> float:
        """The seconds to wait for a lock, ``lock_timeout``."""
        raise NotImplementedError(f"{type(self).__qualname__}._get_lock_timeout")

    @t.override
    def _is_reusable(self, connection: Connection) -> bool:
        return not (connection.closed or connection.broken)

    @t.override
    async def _close(self, connection: Connection) -> None:
        await connection.close()

    @t.override
    async def _begin(self, connection: Connection) -> None:
        await connection.execute("BEGIN")

    @t.override
    async def _commit(self, connection: Connection) -> None:
        await connection.execute("COMMIT")

    @t.override
    async def _rollback(self, connection: Connection) -> None:
        status = connection.info.transaction_status
        if status != psycopg.pq.TransactionStatus.IDLE:
            await connection.execute("ROLLBACK")

    @t.override
    async def _execute(
        self, connection: Connection, statement: Statement[Postgresql, t.Any]
    ) -> int:
        async with connection.cursor() as cursor:
            await cursor.execute(statement.text, statement.values)
            return cursor.rowcount

    @t.override
    async def _fetch_all(
        self, connection: Connection, statement: Statement[Postgresql, t.Any]
    ) -> AsyncGenerator[tuple[t.Any, ...]]:
        # a named cursor is one of the server, read a batch at a time; it
        # lives in the transaction, closed by the block of fetch_all
        name = f"ingot_sql_{next(self._cursors)}"
        async with connection.cursor(name) as cursor:
            await cursor.execute(statement.text, statement.values)
            while batch := await cursor.fetchmany(self.ROWS_A_BATCH):
                for row in batch:
                    yield row

    @t.override
    async def _fetch_one(
        self, connection: Connection, statement: Statement[Postgresql, t.Any]
    ) -> tuple[t.Any, ...] | None:
        # a cursor of the client: one round trip, where one of the server
        # takes three, DECLARE, FETCH and CLOSE
        async with connection.cursor() as cursor:
            await cursor.execute(statement.text, statement.values)
            return await cursor.fetchone()

    @t.override
    def _translate_error(self, error: Exception) -> SqlDatabaseError:
        if not isinstance(error, psycopg.Error):
            return SqlDatabaseError.for_code(f"{type(error).__name__}: {error}", "")
        code = error.sqlstate or ""
        if isinstance(error, psycopg.IntegrityError):
            return SqlIntegrityError.for_code("a constraint refused the change", code)
        # libpq fails a connection, refused, lost or its password wrong, with
        # no SQLSTATE: by the text alone could they be told apart
        if code in TRANSIENT or isinstance(error, psycopg.OperationalError):
            return SqlTransientError.for_code("the database is unavailable", code)
        return SqlDatabaseError.for_code("the database refused the statement", code)

    @t.override
    async def _connect(self) -> Connection:
        lock = f"{int(self._get_lock_timeout() * 1000)}ms"
        return await psycopg.AsyncConnection.connect(
            host=self._get_host(),
            port=self._get_port(),
            user=self._get_user(),
            password=self._get_password(),
            dbname=self._get_database(),
            connect_timeout=max(1, math.ceil(self._get_timeout())),
            options=f"-c lock_timeout={lock}",
            autocommit=True,
        )
