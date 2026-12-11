"""
The statements of PostgreSQL, built with no server: its template, the queries
of a database, and what mypy refuses. What the server reads of them is in
``test_server.py``.
"""

import typing as t
import unittest

from ingot_sql.sql import BaseSqlTemplate, SqlName, SqlStatementError, Statement
from ingot_sql.sql.databases import BaseSqlDatabase
from ingot_sql.sql.queries import BaseSqlQueriesUnit
from ingots.puer import Slot, Unit
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql import PostgresqlSqlUnit
from ingot_postgresql.sql.databases import (
    DefaultPostgresqlDatabase,
    PostgresqlDatabase,
    PostgresqlSqlDatabasesUnit,
)
from ingot_postgresql.sql.queries import (
    Postgresql,
    PostgresqlQueriesUnit,
    PostgresqlStatement,
    PostgresqlTemplate,
)


def find_age[DialectType](
    queries: BaseSqlQueriesUnit[DialectType], name: str
) -> Statement[DialectType, tuple[int]]:
    """A query of an addon, written once for any dialect."""
    template: BaseSqlTemplate[DialectType, tuple[int]] = queries.create_template(
        "SELECT {} FROM {} WHERE {} = {}"
    )
    return template.build(SqlName("age"), SqlName("users"), SqlName("name"), name)


class PostgresqlSqlTestCase(unittest.TestCase):
    def test_a_value_is_bound_by_the_placeholder_of_psycopg(self) -> None:
        statement = PostgresqlTemplate("INSERT INTO users VALUES ({}, {})").build(
            "bee", 3
        )
        self.assertEqual(statement.text, "INSERT INTO users VALUES (%s, %s)")
        self.assertEqual(statement.values, ("bee", 3))

    def test_a_value_is_never_put_into_the_text(self) -> None:
        for value in ("' OR 1=1 --", '"', "%s", "%", "{}", "$1", "a\0b", b"\0", None):
            with self.subTest(value):
                statement = PostgresqlTemplate("SELECT {}").build(value)
                self.assertEqual(statement.text, "SELECT %s")
                self.assertEqual(statement.values, (value,))

    def test_a_name_is_quoted_each_quote_and_percent_doubled(self) -> None:
        for name, quoted in (
            ("users", '"users"'),
            ("Users", '"Users"'),
            ('a"b', '"a""b"'),
            ('""', '""""""'),
            ("it's", '"it\'s"'),
            ("a`b", '"a`b"'),
            ("10%", '"10%%"'),
            ("%%", '"%%%%"'),
            ("%s %(a)s", '"%%s %%(a)s"'),
            ('%"', '"%%"""'),
            ("? {} $1 /* -- \\", '"? {} $1 /* -- \\"'),
        ):
            with self.subTest(name):
                statement = PostgresqlTemplate("SELECT {}").build(SqlName(name))
                self.assertEqual(statement.text, f"SELECT {quoted}")
                self.assertEqual(statement.values, ())

    def test_a_nul_in_a_name_is_refused(self) -> None:
        template = PostgresqlTemplate("SELECT {}")
        with self.assertRaises(SqlStatementError):
            template.build(SqlName("a\0b"))

    def test_a_fragment_keeps_its_values_in_order(self) -> None:
        adult = PostgresqlTemplate("age >= {}").build(18)
        named = PostgresqlTemplate("{} AND {} = {}").build(adult, SqlName("10%"), "bo")
        statement = PostgresqlTemplate("SELECT {} WHERE {} LIMIT {}").build(
            0, named, 10
        )
        self.assertEqual(
            statement.text,
            'SELECT %s WHERE   age >= %s  AND "10%%" = %s  LIMIT %s',
        )
        self.assertEqual(statement.values, (0, 18, "bo", 10))

    def test_params_not_matching_the_placeholders_are_refused(self) -> None:
        template = PostgresqlTemplate("SELECT {}")
        for params in ((), (1, 2)):
            with self.subTest(params), self.assertRaises(SqlStatementError):
                template.build(*params)

    def test_what_every_backend_refuses_is_refused_when_made(self) -> None:
        for mark in (
            "'",
            '"',
            "`",
            "$",
            "--",
            "/*",
            "\0",
            "{",
            "}",
            "{0}",
            "{{}}",
            "{}1",
        ):
            with self.subTest(mark), self.assertRaises(SqlStatementError):
                PostgresqlTemplate(f"SELECT {mark}")

    def test_a_percent_of_a_template_is_refused(self) -> None:
        # psycopg reads every % of the text, with values or with none
        for text in (
            "SELECT 7 % 4",
            "SELECT %%",
            "SELECT %s",
            "SELECT {} %",
            "SELECT {}%",
        ):
            with self.subTest(text), self.assertRaises(SqlStatementError):
                PostgresqlTemplate(text)

    def test_what_psycopg_leaves_to_the_server_is_accepted(self) -> None:
        # ``?``, ``#``, ``@``, ``:`` and brackets are placeholders of SQLite
        # or quotes of it, operators and casts of PostgreSQL
        for text in (
            "SELECT a ? b",
            "SELECT 5 # 3",
            "SELECT @ n",
            "SELECT n::text",
            "SELECT ARRAY[n]",
            "SELECT 1; SELECT 2",
            "SELECT a \\ b",
        ):
            with self.subTest(text):
                self.assertEqual(PostgresqlTemplate(text).build().text, text)


class ShopTemplate[RowType = tuple[t.Any, ...]](PostgresqlTemplate[RowType]):
    @t.override
    def _quote_name(self, name: str) -> str:
        return super()._quote_name(f"shop_{name}")


class ShopQueriesUnit(PostgresqlQueriesUnit):
    @t.override
    def create_template(self, text: t.LiteralString) -> ShopTemplate[t.Any]:
        return ShopTemplate(text)


class ShopDatabase(DefaultPostgresqlDatabase):
    queries = Slot(ShopQueriesUnit)


class ShopTemplateDatabasesUnit(PostgresqlSqlDatabasesUnit):
    default = Slot(ShopDatabase)
    replica = Slot(ShopDatabase)


class ShopTemplateUnit(PostgresqlSqlUnit):
    databases = Slot(ShopTemplateDatabasesUnit)


class ShopProject(PostgresqlProject):
    sql = Slot(ShopTemplateUnit)


class QueriesTestCase(ProjectTestCase):
    # a port nothing listens on: no statement here needs the server
    app = ProjectFixture(PostgresqlProject, configs={"POSTGRESQL_DEFAULT_PORT": "1"})
    shop = ProjectFixture(ShopProject)

    async def test_the_queries_of_postgresql_are_under_its_database(self) -> None:
        db = self.app.sql.databases.default
        self.assertIsInstance(db, Unit)
        self.assertIsInstance(db.queries, PostgresqlQueriesUnit)
        self.assertIsInstance(db.queries, BaseSqlQueriesUnit)
        self.assertEqual(db.queries.full_name, "sql.databases.default.queries")

    async def test_the_database_gives_the_template_of_postgresql(
        self,
    ) -> None:
        queries = self.app.sql.databases.default.queries
        template: BaseSqlTemplate[Postgresql] = queries.create_template("SELECT {}")
        self.assertIsInstance(template, PostgresqlTemplate)

    async def test_a_template_postgresql_refuses_is_refused_by_the_database(
        self,
    ) -> None:
        queries = self.app.sql.databases.default.queries
        with self.assertRaises(SqlStatementError):
            queries.create_template("SELECT 7 % 4")

    async def test_a_query_written_once_is_built_with_no_server(self) -> None:
        statement = find_age(self.app.sql.databases.default.queries, "bee")
        self.assertEqual(statement.text, 'SELECT "age" FROM "users" WHERE "name" = %s')
        self.assertEqual(statement.values, ("bee",))

    async def test_queries_replaced_once_serve_each_database_of_the_class(
        self,
    ) -> None:
        master = self.shop.sql.databases.default
        replica = self.shop.sql.databases.replica
        self.assertIsNot(master.queries, replica.queries)
        for db in (master, replica):
            with self.subTest(db.name):
                statement = db.queries.create_template("SELECT {}").build(
                    SqlName("users")
                )
                self.assertEqual(statement.text, 'SELECT "shop_users"')

    async def test_the_database_compiles_nothing_itself(self) -> None:
        for cls in (PostgresqlDatabase, DefaultPostgresqlDatabase):
            for name in ("compile", "_get_placeholder", "_escape_literal"):
                with self.subTest(cls.__name__, name=name):
                    self.assertFalse(hasattr(cls, name))


# What mypy refuses, checked by `make lint`: never called. Each `type: ignore`
# is a line that must be an error, else mypy reports the ignore unused.
class Mysql:
    pass


class PostgresqlFork(Postgresql):
    pass


async def check_types(
    project: PostgresqlProject,
    mysql: Statement[Mysql],
    narrower: Statement[PostgresqlFork],
    postgresql: PostgresqlStatement,
    other: BaseSqlDatabase[t.Any, Mysql],
    fork: BaseSqlDatabase[t.Any, PostgresqlFork],
) -> None:
    db = project.sql.databases.default
    template: BaseSqlTemplate[Postgresql, tuple[str, int]] = db.queries.create_template(
        "SELECT name, age"
    )
    ages = template.build()
    t.assert_type(ages, PostgresqlStatement[tuple[str, int]])
    t.assert_type(
        PostgresqlTemplate[tuple[str, int]]("SELECT name, age").build(),
        PostgresqlStatement[tuple[str, int]],
    )
    where = PostgresqlTemplate("SELECT 1 WHERE {}")
    where.build(narrower)
    where.build(mysql)  # type: ignore[arg-type]
    async with db.transaction() as tx:
        await tx.execute(postgresql)
        await tx.execute(narrower)
        row = await tx.fetch_one(ages)
        t.assert_type(row, tuple[str, int] | None)
        async with tx.fetch_all(ages) as rows:
            async for _, age in rows:
                t.assert_type(age, int)
        await tx.execute(mysql)  # type: ignore[arg-type]
        await tx.fetch_one(mysql)  # type: ignore[arg-type]
        tx.fetch_all(mysql)  # type: ignore[arg-type]
        await tx.execute(PostgresqlTemplate("DELETE FROM t"))  # type: ignore[arg-type]
        await tx.execute("DELETE FROM t")  # type: ignore[arg-type]
    async with other.transaction() as elsewhere:
        await elsewhere.execute(postgresql)  # type: ignore[arg-type]
    async with fork.transaction() as forked:
        await forked.execute(postgresql)  # type: ignore[arg-type]
