"""
The database against a real PostgreSQL: run by ``make integration`` and
``make coverage``, which start the server of ``docker-compose.yml`` and set
``INGOT_POSTGRESQL_TEST_PORT``; skipped without it.
"""

import asyncio
import contextlib
import os
import typing as t
import unittest
from collections.abc import AsyncIterator

import psycopg
from ingot_sql.project import SqlProject
from ingot_sql.sql import Sql, SqlTransientError
from ingot_sql.testing.contracts import SqlDatabaseContract
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject

PORT = os.environ.get("INGOT_POSTGRESQL_TEST_PORT", "")
CONFIGS: t.Final = {
    "POSTGRESQL_DEFAULT_HOST": "127.0.0.1",
    "POSTGRESQL_DEFAULT_PORT": PORT,
    "POSTGRESQL_DEFAULT_USER": "ingot",
    "POSTGRESQL_DEFAULT_PASSWORD": "p@ss:w/rd",
    "POSTGRESQL_DEFAULT_DATABASE": "ingot",
    "POSTGRESQL_DEFAULT_LOCK_TIMEOUT": "0.2",
    "POSTGRESQL_DEFAULT_POOL_SIZE": "2",
}


@unittest.skipUnless(PORT, "no PostgreSQL: run make integration")
class PostgresqlDatabaseTestCase(SqlDatabaseContract, ProjectTestCase):
    server = ProjectFixture(PostgresqlProject, configs=CONFIGS)

    @t.override
    async def create_project(self) -> SqlProject:
        return self.server

    @t.override
    @contextlib.asynccontextmanager
    async def hold_lock(self) -> AsyncIterator[None]:
        dsn = f"postgresql://ingot:p%40ss%3Aw%2Frd@127.0.0.1:{PORT}/ingot"
        async with await psycopg.AsyncConnection.connect(dsn) as other:
            async with other.transaction():
                await other.execute("LOCK TABLE ingot_sql_contract")
                yield

    async def test_a_cancelled_statement_leaves_no_connection_broken(self) -> None:
        db = self.db

        async def sleep() -> None:
            async with db.transaction() as tx:
                await tx.execute(Sql("SELECT pg_sleep(5)"))

        for _ in range(3):  # more than the pool
            task = asyncio.create_task(sleep())
            await asyncio.sleep(0.1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        for _ in range(3):
            async with db.transaction() as tx:
                self.assertEqual(await tx.fetch_one(Sql("SELECT 1")), (1,))

    async def test_a_cancelled_read_leaves_no_connection_broken(self) -> None:
        db = self.db

        async def read() -> None:
            query = Sql("SELECT pg_sleep(5)")
            async with db.transaction() as tx, tx.fetch_all(query) as rows:
                async for _ in rows:
                    pass

        task = asyncio.create_task(read())
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(Sql("SELECT 1")), (1,))

    async def test_a_cancelled_read_of_a_row_leaves_no_connection_broken(
        self,
    ) -> None:
        db = self.db

        async def read() -> None:
            async with db.transaction() as tx:
                await tx.fetch_one(Sql("SELECT pg_sleep(5)"))

        task = asyncio.create_task(read())
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(Sql("SELECT 1")), (1,))

    async def test_the_database_tells_its_server(self) -> None:
        self.assertEqual(
            repr(self.db), f"<DefaultPostgresqlDatabase 127.0.0.1:{PORT}/ingot>"
        )


@unittest.skipUnless(PORT, "no PostgreSQL: run make integration")
class ServerTestCase(ProjectTestCase):
    wrong = ProjectFixture(
        PostgresqlProject, configs={**CONFIGS, "POSTGRESQL_DEFAULT_PASSWORD": "wrong"}
    )
    closed = ProjectFixture(
        PostgresqlProject, configs={**CONFIGS, "POSTGRESQL_DEFAULT_PORT": "1"}
    )

    async def test_a_password_refused_fails_the_start(self) -> None:
        # libpq fails a connection with no SQLSTATE: a password refused and a
        # server down are told apart by the text alone, so both are transient
        with self.assertRaises(SqlTransientError) as caught:
            await self.wrong.sql.databases.default
        self.assertEqual(caught.exception.code, "")

    async def test_a_server_out_of_reach_fails_the_start_as_transient(self) -> None:
        with self.assertRaises(SqlTransientError):
            await self.closed.sql.databases.default
