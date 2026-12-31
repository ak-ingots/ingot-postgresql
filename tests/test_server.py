"""
The database against a real PostgreSQL: run by ``make integration`` and
``make coverage``, which start the server of ``docker-compose.yml`` and set
``INGOT_POSTGRESQL_TEST_PORT``; skipped without it.
"""

import asyncio
import contextlib
import os
import pathlib
import re
import typing as t
import unittest
from collections.abc import AsyncIterator

import psycopg
from ingot_sql.project import SqlProject
from ingot_sql.sql import (
    BoundStatement,
    SqlDatabaseError,
    SqlIntegrityError,
    SqlStatementError,
    SqlTransientError,
    Statement,
)
from ingot_sql.testing.contracts import SqlDatabaseContract
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql.queries import Postgresql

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
SLEEP: t.Final = BoundStatement[Postgresql](text="SELECT pg_sleep(10)")
ONE: t.Final = BoundStatement[Postgresql](text="SELECT 1")
README = pathlib.Path(__file__).parent.parent / "README.md"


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
                # a lock waited for longer than configured fails, not hangs
                async with asyncio.timeout(5):
                    yield

    async def test_a_lock_is_waited_for_as_configured(self) -> None:
        query = BoundStatement[Postgresql](text="SHOW lock_timeout")
        async with self.db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(query), ("200ms",))

    async def test_the_pool_has_the_connections_of_its_config(self) -> None:
        async with asyncio.timeout(5), self.db.transaction(), self.db.transaction():
            with self.assertRaises(TimeoutError):
                async with asyncio.timeout(0.1), self.db.transaction():
                    pass

    async def test_a_cancelled_statement_leaves_its_connection_usable(self) -> None:
        async with (
            asyncio.timeout(5),
            self.db.transaction() as one,
            self.db.transaction() as two,
        ):
            opened = (one.connection, two.connection)
        for run in ("execute", "fetch_one", "fetch_all"):
            with self.subTest(run), self.assertNoLogs("ingot_sql", "WARNING"):

                async def sleep() -> None:
                    async with self.db.transaction() as tx:
                        if run == "fetch_all":
                            async with tx.fetch_all(SLEEP) as rows:
                                await anext(rows)
                        else:
                            await getattr(tx, run)(SLEEP)

                task = asyncio.create_task(sleep())
                await asyncio.sleep(0.1)
                task.cancel()
                # sooner than the statement ends: cancelled on the server too
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 5)
                # both connections of the pool
                async with (
                    asyncio.timeout(5),
                    self.db.transaction() as one,
                    self.db.transaction() as two,
                ):
                    self.assertCountEqual((one.connection, two.connection), opened)
                    self.assertEqual(await one.fetch_one(ONE), (1,))
                    self.assertEqual(await two.fetch_one(ONE), (1,))

    async def test_a_connection_closed_by_the_server_is_replaced(self) -> None:
        kill = BoundStatement[Postgresql](
            text="SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            " WHERE pid <> pg_backend_pid() AND datname = current_database()"
        )
        async with self.db.transaction() as tx:
            await tx.execute(kill)
        # the pool learns of it when the connection is next used
        with self.assertRaises(SqlTransientError):
            for _ in range(2):
                async with self.db.transaction():
                    pass
        async with (
            asyncio.timeout(5),
            self.db.transaction() as one,
            self.db.transaction() as two,
        ):
            self.assertEqual(await one.fetch_one(ONE), (1,))
            self.assertEqual(await two.fetch_one(ONE), (1,))

    async def test_a_commit_after_an_error_caught_is_refused(self) -> None:
        async with self.db.transaction() as tx:
            opened = tx.connection
            await self._add(tx, "al", 30)
        with self.assertRaises(SqlDatabaseError) as raised:
            async with self.db.transaction() as tx:
                await self._add(tx, "bo", 30)
                with contextlib.suppress(SqlIntegrityError):
                    await self._add(tx, "al", 30)
        self.assertIs(type(raised.exception), SqlDatabaseError)
        self.assertEqual(raised.exception.code, "25P02")
        self.assertEqual(await self._get_names(), ["al"])
        # the connections stay in the pool, out of any transaction
        async with self.db.transaction() as one, self.db.transaction() as two:
            self.assertIn(opened, (one.connection, two.connection))
            for tx in (one, two):
                self.assertEqual(await tx.fetch_one(ONE), (1,))

    async def test_a_transaction_ended_by_hand_is_told(self) -> None:
        for command in ("ROLLBACK", "COMMIT"):
            with self.subTest(command):
                with self.assertRaises(SqlDatabaseError) as raised:
                    async with self.db.transaction() as tx:
                        await tx.connection.execute(command)
                self.assertIs(type(raised.exception), SqlDatabaseError)

    async def test_an_error_undone_by_a_savepoint_does_not_stop_the_commit(
        self,
    ) -> None:
        async with self.db.transaction() as tx:
            await self._add(tx, "al", 30)
            await tx.connection.execute("SAVEPOINT one")
            with contextlib.suppress(SqlIntegrityError):
                await self._add(tx, "al", 30)
            await tx.connection.execute("ROLLBACK TO SAVEPOINT one")
        self.assertEqual(await self._get_names(), ["al"])

    async def test_more_values_than_a_statement_carries_are_refused(self) -> None:
        def count(values: int) -> BoundStatement[Postgresql]:
            marks = ", ".join(["%s"] * values)
            return BoundStatement[Postgresql](
                text=f"SELECT 1 WHERE 1 IN ({marks})", values=(1,) * values
            )

        async with self.db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(count(65535)), (1,))
            with self.assertRaises(SqlStatementError):
                await tx.fetch_one(count(65536))
            with self.assertRaises(SqlStatementError):
                await tx.execute(count(65536))
            with self.assertRaises(SqlStatementError):
                async with tx.fetch_all(count(65536)) as rows:
                    await anext(rows)
            secrets = BoundStatement[Postgresql](
                text="SELECT 1", values=("s3cret",) * 65536
            )
            with self.assertRaises(SqlStatementError) as raised:
                await tx.execute(secrets)
            self.assertIs(raised.exception.sql, secrets)
            self.assertNotIn("s3cret", f"{raised.exception} {raised.exception!r}")
            # refused before the server: the transaction goes on
            self.assertEqual(await tx.fetch_one(ONE), (1,))

    async def test_a_commit_refused_rolls_back_and_frees_the_connection(self) -> None:
        # a constraint deferred is refused by COMMIT, which ends the transaction
        create = BoundStatement[Postgresql](
            text="CREATE TEMPORARY TABLE deferred"
            " (n INT UNIQUE DEFERRABLE INITIALLY DEFERRED) ON COMMIT DROP"
        )
        insert = BoundStatement[Postgresql](text="INSERT INTO deferred VALUES (1), (1)")
        with (
            self.assertNoLogs("ingot_sql", "WARNING"),
            self.assertRaises(SqlIntegrityError) as caught,
        ):
            async with self.db.transaction() as tx:
                await tx.execute(create)
                await tx.execute(insert)
        self.assertEqual(caught.exception.code, "23505")
        async with (
            asyncio.timeout(5),
            self.db.transaction() as one,
            self.db.transaction() as two,
        ):
            self.assertEqual(await one.fetch_one(ONE), (1,))
            self.assertEqual(await two.fetch_one(ONE), (1,))


@unittest.skipUnless(PORT, "no PostgreSQL: run make integration")
class StatementsTestCase(ProjectTestCase):
    """What the README tells of the statements of PostgreSQL."""

    server = ProjectFixture(PostgresqlProject, configs=CONFIGS)

    async def test_the_values_of_each_type_come_back(self) -> None:
        db = await self.server.sql.databases.default
        # beside what the contract sends; a list is of PostgreSQL alone
        values = ("\\' \n é\U0001f600", b"\xff\0'\\%s", 1.5, -(2**63), None, [1, 2])
        query = BoundStatement[Postgresql](
            text="SELECT %s, %s, %s, %s, %s, %s", values=values
        )
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(query), values)

    async def test_a_percent_of_a_text_is_written_twice_with_values_or_none(
        self,
    ) -> None:
        db = await self.server.sql.databases.default
        bare = BoundStatement[Postgresql](text="SELECT 7 %% 4, 'a%%b'")
        valued = Statement[Postgresql, str](
            "SELECT 7 %% 4, 'a%%b', 'abc' LIKE %s"
        ).bind("a%")
        async with db.transaction() as tx:
            self.assertEqual(await tx.fetch_one(bare), (3, "a%b"))
            async with tx.fetch_all(bare) as rows:
                self.assertEqual([row async for row in rows], [(3, "a%b")])
            self.assertEqual(await tx.fetch_one(valued), (3, "a%b", True))

    async def test_the_example_of_the_readme_runs(self) -> None:
        db = await self.server.sql.databases.default
        example = re.search(
            r"^```python\n(from ingot_postgresql\.sql\.databases .*?)^```$",
            README.read_text(),
            re.M | re.S,
        )
        assert example is not None
        names: dict[str, t.Any] = {}
        exec(example[1], names)
        drop = BoundStatement[Postgresql](text="DROP TABLE IF EXISTS users")
        create = BoundStatement[Postgresql](
            text="CREATE TABLE users (name VARCHAR(100) PRIMARY KEY, age INT)"
        )
        async with db.transaction() as tx:
            await tx.execute(drop)
            await tx.execute(create)
        self.assertTrue(await names["add_user"](db, "o'bee", 30))
        self.assertFalse(await names["add_user"](db, "o'bee", 31))
        async with db.transaction() as tx:
            await tx.execute(drop)


@unittest.skipUnless(PORT, "no PostgreSQL: run make integration")
class LifecycleTestCase(ProjectTestCase):
    server = ProjectFixture(PostgresqlProject, configs=CONFIGS)

    async def test_a_start_that_cannot_connect_is_refused(self) -> None:
        # libpq gives no SQLSTATE: a password refused is transient too
        for changed in (
            {"POSTGRESQL_DEFAULT_PASSWORD": "wrong"},
            {"POSTGRESQL_DEFAULT_PORT": "1"},
        ):
            with self.subTest(changed):
                project = await ProjectFixture(
                    PostgresqlProject, configs={**CONFIGS, **changed}
                ).create(self)
                with self.assertRaises(SqlTransientError) as caught:
                    await project.sql.databases.default
                self.assertEqual(caught.exception.code, "")

    async def test_the_shutdown_closes_the_connections(self) -> None:
        db = await self.server.sql.databases.default
        async with db.transaction() as tx:
            pass
        await db._shut_down()
        self.assertTrue(tx.connection.closed)
