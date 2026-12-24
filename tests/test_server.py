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
    BaseSqlTemplate,
    SqlDatabaseError,
    SqlName,
    SqlTransientError,
    Statement,
)
from ingot_sql.sql.databases import BaseSqlDatabase
from ingot_sql.testing.contracts import SqlDatabaseContract
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql.queries import PostgresqlStatement, PostgresqlTemplate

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
                await tx.execute(PostgresqlTemplate("SELECT pg_sleep(5)").build())

        for _ in range(3):  # more than the pool
            task = asyncio.create_task(sleep())
            await asyncio.sleep(0.1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        for _ in range(3):
            async with db.transaction() as tx:
                self.assertEqual(
                    await tx.fetch_one(PostgresqlTemplate("SELECT 1").build()), (1,)
                )

    async def test_a_cancelled_read_leaves_no_connection_broken(self) -> None:
        db = self.db

        async def read() -> None:
            query = PostgresqlTemplate("SELECT pg_sleep(5)").build()
            async with db.transaction() as tx, tx.fetch_all(query) as rows:
                async for _ in rows:
                    pass

        task = asyncio.create_task(read())
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with db.transaction() as tx:
            self.assertEqual(
                await tx.fetch_one(PostgresqlTemplate("SELECT 1").build()), (1,)
            )

    async def test_a_cancelled_read_of_a_row_leaves_no_connection_broken(
        self,
    ) -> None:
        db = self.db

        async def read() -> None:
            async with db.transaction() as tx:
                await tx.fetch_one(PostgresqlTemplate("SELECT pg_sleep(5)").build())

        task = asyncio.create_task(read())
        await asyncio.sleep(0.1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async with db.transaction() as tx:
            self.assertEqual(
                await tx.fetch_one(PostgresqlTemplate("SELECT 1").build()), (1,)
            )

    async def test_the_database_tells_its_server(self) -> None:
        self.assertEqual(
            repr(self.db), f"<DefaultPostgresqlDatabase 127.0.0.1:{PORT}/ingot>"
        )


async def find_age[DialectType](
    db: BaseSqlDatabase[t.Any, DialectType], name: str
) -> int | None:
    """A storage of an addon, written once for any dialect."""
    template: BaseSqlTemplate[DialectType, tuple[int]] = db.queries.create_template(
        "SELECT {} FROM {} WHERE {} = {}"
    )
    statement = template.build(SqlName("age"), SqlName("users"), SqlName("name"), name)
    async with db.transaction() as tx:
        row = await tx.fetch_one(statement)
    return None if row is None else row[0]


@unittest.skipUnless(PORT, "no PostgreSQL: run make integration")
class StatementsTestCase(ProjectTestCase):
    """What ``PostgresqlTemplate`` builds, as psycopg and PostgreSQL read it."""

    server = ProjectFixture(PostgresqlProject, configs=CONFIGS)

    async def test_hostile_values_come_back_unchanged(self) -> None:
        db = await self.server.sql.databases.default
        query = PostgresqlTemplate("SELECT {}").build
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
                statement = query(value)
                async with db.transaction() as tx:
                    self.assertEqual(await tx.fetch_one(statement), (value,))
                    async with tx.fetch_all(statement) as rows:
                        self.assertEqual([row async for row in rows], [(value,)])

    async def test_hostile_values_are_stored_as_they_are(self) -> None:
        db = await self.server.sql.databases.default
        values = ["' OR 1=1 --", '"; DROP TABLE hostile; --', "\\", "%s", "{}"]
        create = PostgresqlTemplate(
            "CREATE TEMPORARY TABLE hostile (n INT, v TEXT) ON COMMIT DROP"
        ).build()
        insert = PostgresqlTemplate("INSERT INTO hostile VALUES ({}, {})")
        select = PostgresqlTemplate("SELECT v FROM hostile ORDER BY n").build()
        async with db.transaction() as tx:
            await tx.execute(create)
            for number, value in enumerate(values):
                self.assertEqual(await tx.execute(insert.build(number, value)), 1)
            async with tx.fetch_all(select) as rows:
                self.assertEqual([v async for (v,) in rows], values)

    async def test_a_value_the_server_cannot_hold_is_a_database_error(
        self,
    ) -> None:
        db = await self.server.sql.databases.default
        # a text of PostgreSQL holds no NUL; psycopg adapts no object
        for value in ("a\0b", t.cast(t.Any, object())):
            with self.subTest(value):
                statement = PostgresqlTemplate("SELECT {}").build(value)
                with self.assertRaises(SqlDatabaseError):
                    async with db.transaction() as tx:
                        await tx.fetch_one(statement)

    async def test_a_name_reaches_the_server_as_written(self) -> None:
        db = await self.server.sql.databases.default
        # the name of the column, read back as a key: no literal in a template
        alone = PostgresqlTemplate(
            "SELECT json_object_keys(row_to_json(q)) FROM (SELECT 1 AS {}) q"
        )
        with_a_value = PostgresqlTemplate(
            "SELECT json_object_keys(row_to_json(q)), {} FROM (SELECT 1 AS {}) q"
        )
        for name in (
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
        ):
            with self.subTest(name):
                # with no value too: psycopg must undo the %% of the name
                bare = alone.build(SqlName(name))
                bound = with_a_value.build(7, SqlName(name))
                async with db.transaction() as tx:
                    self.assertEqual(await tx.fetch_one(bare), (name,))
                    async with tx.fetch_all(bare) as rows:
                        self.assertEqual([row async for row in rows], [(name,)])
                    self.assertEqual(await tx.fetch_one(bound), (name, 7))

    async def test_a_hostile_name_of_a_table_is_one_table(self) -> None:
        db = await self.server.sql.databases.default
        table = SqlName("""10% "a'b" ?s %s {} -- /* x""")
        column = SqlName('%(c)s "`')
        # no value: execute sends the doubled % of the names too
        create = PostgresqlTemplate(
            "CREATE TEMPORARY TABLE {} ({} INT) ON COMMIT DROP"
        ).build(table, column)
        insert = PostgresqlTemplate("INSERT INTO {} ({}) VALUES ({})").build(
            table, column, 1
        )
        select = PostgresqlTemplate("SELECT {} FROM {}").build(column, table)
        stored = PostgresqlTemplate(
            "SELECT relname FROM pg_class WHERE oid = to_regclass({})"
        ).build("""pg_temp."10% ""a'b"" ?s %s {} -- /* x\"""")
        async with db.transaction() as tx:
            await tx.execute(create)
            self.assertEqual(await tx.execute(insert), 1)
            self.assertEqual(await tx.fetch_one(select), (1,))
            self.assertEqual(await tx.fetch_one(stored), (table.get_name(),))

    async def test_the_values_of_fragments_reach_their_places(self) -> None:
        db = await self.server.sql.databases.default
        inner = PostgresqlTemplate("{}, {}").build(2, 3)
        outer = PostgresqlTemplate("{}, {}").build(inner, 4)
        statement = PostgresqlTemplate("SELECT {}, {}, {}").build(1, outer, 5)
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(statement), (1, 2, 3, 4, 5))

    async def test_a_value_binds_among_brackets_casts_and_operators(self) -> None:
        db = await self.server.sql.databases.default
        statement = PostgresqlTemplate(
            "SELECT ARRAY[{}, {}], {}::text, 5 # {}, @ {}::int"
        ).build(1, 2, 3, 3, -4)
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(statement), ([1, 2], "3", 6, 4))

    async def test_a_statement_written_by_hand_runs_as_a_built_one(self) -> None:
        db = await self.server.sql.databases.default
        statement: PostgresqlStatement = Statement("SELECT 'a', %s", (1,))
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(statement), ("a", 1))

    async def test_an_addon_written_once_runs_on_postgresql(self) -> None:
        db = await self.server.sql.databases.default
        create = PostgresqlTemplate("CREATE TABLE users (name TEXT, age INT)").build()
        drop = PostgresqlTemplate("DROP TABLE IF EXISTS users").build()
        insert = PostgresqlTemplate("INSERT INTO users VALUES ({}, {})").build(
            "bee", 30
        )
        async with db.transaction() as tx:
            await tx.execute(drop)
            await tx.execute(create)
            await tx.execute(insert)
        self.assertEqual(await find_age(db, "bee"), 30)
        self.assertIsNone(await find_age(db, "nobody"))
        async with db.transaction() as tx:
            await tx.execute(drop)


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
