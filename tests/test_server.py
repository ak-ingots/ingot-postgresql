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
from ingot_sql.sql import (
    BoundStatement,
    SqlDatabaseError,
    SqlTransientError,
    Statement,
)
from ingot_sql.testing.contracts import SqlDatabaseContract
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql.queries import Postgresql

from .names import Name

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


SLEEP: t.Final = BoundStatement[Postgresql](text="SELECT pg_sleep(5)")
ONE: t.Final = BoundStatement[Postgresql](text="SELECT 1")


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
                await tx.execute(SLEEP)

        for _ in range(3):  # more than the pool
            task = asyncio.create_task(sleep())
            await asyncio.sleep(0.1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        for _ in range(3):
            async with db.transaction() as tx:
                self.assertEqual(await tx.fetch_one(ONE), (1,))

    async def test_a_cancelled_read_leaves_no_connection_broken(self) -> None:
        db = self.db

        async def read() -> None:
            async with db.transaction() as tx, tx.fetch_all(SLEEP) as rows:
                async for _ in rows:
                    pass

        task = asyncio.create_task(read())
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(ONE), (1,))

    async def test_a_cancelled_read_of_a_row_leaves_no_connection_broken(
        self,
    ) -> None:
        db = self.db

        async def read() -> None:
            async with db.transaction() as tx:
                await tx.fetch_one(SLEEP)

        task = asyncio.create_task(read())
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(ONE), (1,))

    async def test_the_database_tells_its_server(self) -> None:
        self.assertEqual(
            repr(self.db), f"<DefaultPostgresqlDatabase 127.0.0.1:{PORT}/ingot>"
        )


@unittest.skipUnless(PORT, "no PostgreSQL: run make integration")
class StatementsTestCase(ProjectTestCase):
    """What the queries of PostgreSQL write, as psycopg and the server read it."""

    server = ProjectFixture(PostgresqlProject, configs=CONFIGS)

    async def test_hostile_values_come_back_as_sent(self) -> None:
        db = await self.server.sql.databases.default
        select = Statement[Postgresql, t.Any]("SELECT %s")
        for value in (
            "' OR 1=1 --",
            "\\'; DROP TABLE t; --",
            "\\",
            '"',
            "\n\r",
            "/* */",
            "$$ $1",
            "%",
            "%%",
            "%s",
            "%(a)s",
            "{}",
            "?",
            "",
            b"\0'\\%s",
            12,
            1.5,
            None,
        ):
            with self.subTest(value):
                bound = select.bind(value)
                async with db.transaction() as tx:
                    self.assertEqual(await tx.fetch_one(bound), (value,))
                    async with tx.fetch_all(bound) as rows:
                        self.assertEqual([row async for row in rows], [(value,)])

    async def test_a_value_refused_by_the_server_is_not_in_the_error(self) -> None:
        db = await self.server.sql.databases.default
        bound = Statement[Postgresql, str]("SELECT %s::int").bind("s3cret")
        with self.assertRaises(SqlDatabaseError) as caught:
            async with db.transaction() as tx:
                await tx.fetch_one(bound)
        # the server tells it, in the cause alone
        self.assertIn("s3cret", str(caught.exception.__cause__))
        self.assertNotIn("s3cret", repr(caught.exception))

    async def test_a_value_the_server_cannot_hold_is_a_database_error(
        self,
    ) -> None:
        db = await self.server.sql.databases.default
        # a text of PostgreSQL holds no NUL; psycopg adapts no object
        for value in ("a\0b", object()):
            with self.subTest(value):
                bound = Statement[Postgresql, t.Any]("SELECT %s").bind(value)
                with self.assertRaises(SqlDatabaseError):
                    async with db.transaction() as tx:
                        await tx.fetch_one(bound)

    async def test_a_hostile_name_is_the_one_table_and_column_on_the_server(
        self,
    ) -> None:
        db = await self.server.sql.databases.default
        quote = db.queries.quote_name
        in_pg_class = BoundStatement[Postgresql](
            text="SELECT c.relname, a.attname FROM pg_class c"
            " JOIN pg_attribute a ON a.attrelid = c.oid"
            " WHERE c.relnamespace = pg_my_temp_schema() AND a.attnum > 0"
        )
        names = (
            "Users",
            'a"b',
            "a'b",
            "a`b",
            'a" FROM pg_user; --',
            "a\\",
            " a b ",
            "a\nb",
            "{} {{",
            "$1 $$",
            "?",
            "/* x */",
            "-- x",
            "10%",
            "%",
            "%%",
            "%s",
            "%(a)s",
            "%b %t",
            """10% "a'b" ?s %s {}""",
        )
        # each name in texts with values and with none: psycopg must undo the %%
        for name in names:
            with self.subTest(name):
                table = quote(Name(name))
                create = BoundStatement[Postgresql](
                    text=f"CREATE TEMPORARY TABLE {table} ({table} INT)"
                    " ON COMMIT DROP"
                )
                insert = BoundStatement[Postgresql](
                    text=f"INSERT INTO {table} ({table}) VALUES (%s)", values=(1,)
                )
                select = BoundStatement[Postgresql](text=f"SELECT {table} FROM {table}")
                async with db.transaction() as tx:
                    await tx.execute(create)
                    self.assertEqual(await tx.execute(insert), 1)
                    self.assertEqual(await tx.fetch_one(select), (1,))
                    async with tx.fetch_all(in_pg_class) as rows:
                        self.assertEqual([row async for row in rows], [(name, name)])

    async def test_a_text_written_by_hand_for_psycopg_runs(self) -> None:
        db = await self.server.sql.databases.default
        # brackets, casts and operators of PostgreSQL, a pattern as a value
        text = (
            "SELECT ARRAY[%s, %s], %s::text, 5 # %s, @ %s::int, 'abc' LIKE %s,"
            " 'it''s'"
        )
        bound = Statement[Postgresql, int, int, int, int, int, str](text).bind(
            1, 2, 3, 3, -4, "a%"
        )
        async with db.transaction() as tx:
            self.assertEqual(
                await tx.fetch_one(bound), ([1, 2], "3", 6, 4, True, "it's")
            )

    async def test_a_percent_of_a_text_is_written_twice_with_values_or_none(
        self,
    ) -> None:
        db = await self.server.sql.databases.default
        async with db.transaction() as tx:
            bare = BoundStatement[Postgresql](text="SELECT 'a%%b', 7 %% 4")
            self.assertEqual(await tx.fetch_one(bare), ("a%b", 3))
            valued = Statement[Postgresql, int]("SELECT 'a%%b', 7 %% 4, %s").bind(5)
            self.assertEqual(await tx.fetch_one(valued), ("a%b", 3, 5))
            async with tx.fetch_all(bare) as rows:
                self.assertEqual([row async for row in rows], [("a%b", 3)])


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
