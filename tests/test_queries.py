"""
The queries of PostgreSQL, ``db.queries`` of its database, with no server: its
marks, its names, and what mypy refuses. What the server reads of them is in
``test_server.py``.
"""

import importlib
import itertools
import typing as t

from ingot_sql.sql import BoundStatement, SqlStatementError, Statement
from ingot_sql.sql.databases import BaseSqlDatabase
from ingot_sql.sql.queries import BaseSqlQueriesUnit
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql import queries as queries_module
from ingot_postgresql.sql.queries import (
    Postgresql,
    PostgresqlQueriesUnit,
    PostgresqlStatement,
)

from .names import Name


def find_age[DialectType](
    queries: BaseSqlQueriesUnit[DialectType],
) -> Statement[DialectType, str]:
    """A statement of an addon, written once for any dialect."""
    quote, marks = queries.quote_name, queries.generate_placeholders()
    return Statement(
        f"SELECT {quote(Name('age'))} FROM {quote(Name('users'))}"
        f" WHERE {quote(Name('name'))} = {next(marks)}"
    )


class QueriesTestCase(ProjectTestCase):
    # a port nothing listens on: no statement here needs the server
    app = ProjectFixture(PostgresqlProject, configs={"POSTGRESQL_DEFAULT_PORT": "1"})

    async def test_the_queries_of_postgresql_are_under_its_database(self) -> None:
        db = self.app.sql.databases.default
        self.assertIsInstance(db.queries, PostgresqlQueriesUnit)

    async def test_the_marks_are_the_placeholder_of_psycopg_each_time(self) -> None:
        queries = self.app.sql.databases.default.queries
        marks = queries.generate_placeholders()
        self.assertEqual(next(marks), "%s")
        self.assertEqual(list(itertools.islice(marks, 3)), ["%s"] * 3)
        self.assertEqual(
            list(itertools.islice(queries.generate_placeholders(), 500)), ["%s"] * 500
        )

    async def test_a_name_is_quoted_each_quote_and_percent_doubled(self) -> None:
        quote = self.app.sql.databases.default.queries.quote_name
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
                self.assertEqual(quote(Name(name)), quoted)

    async def test_a_nul_in_a_name_is_refused_telling_the_name(self) -> None:
        quote = self.app.sql.databases.default.queries.quote_name
        name = Name("a\0b")
        with self.assertRaises(SqlStatementError) as caught:
            quote(name)
        self.assertIs(caught.exception.sql, name)

    async def test_a_statement_is_prepared_with_no_server(self) -> None:
        queries = self.app.sql.databases.default.queries
        bound = find_age(queries).bind("bee")
        self.assertEqual(bound.text, 'SELECT "age" FROM "users" WHERE "name" = %s')
        self.assertEqual(bound.values, ("bee",))

    async def test_the_template_is_gone(self) -> None:
        queries = self.app.sql.databases.default.queries
        self.assertFalse(hasattr(queries, "create_template"))
        self.assertFalse(hasattr(queries_module, "PostgresqlTemplate"))
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module("ingot_postgresql.sql.queries.template")


# What mypy refuses, checked by `make lint`: never called. Each `type: ignore`
# is a line that must be an error, else mypy reports the ignore unused.
class Mysql:
    pass


async def check_types(
    project: PostgresqlProject,
    mysql: Statement[Mysql, str, int],
    named: PostgresqlStatement[str, int],
    other: BaseSqlDatabase[t.Any, Mysql],
) -> None:
    db = project.sql.databases.default
    t.assert_type(find_age(db.queries), Statement[Postgresql, str])
    t.assert_type(named, Statement[Postgresql, str, int])
    t.assert_type(named.bind("bee", 3), BoundStatement[Postgresql])
    async with db.transaction() as tx:
        await tx.execute(named.bind("bee", 3))
        row = await tx.fetch_one(named.bind("bee", 3))
        t.assert_type(row, tuple[t.Any, ...] | None)
        async with tx.fetch_all(named.bind("bee", 3)) as rows:
            async for _ in rows:
                pass
        await tx.execute(named)  # type: ignore[arg-type]
        await tx.fetch_one(named)  # type: ignore[arg-type]
        tx.fetch_all(named)  # type: ignore[arg-type]
        await tx.execute("DELETE FROM t")  # type: ignore[arg-type]
        await tx.execute(mysql.bind("bee", 3))  # type: ignore[arg-type]
        await tx.fetch_one(mysql.bind("bee", 3))  # type: ignore[arg-type]
        tx.fetch_all(mysql.bind("bee", 3))  # type: ignore[arg-type]
    named.bind(3, "bee")  # type: ignore[arg-type]
    named.bind("bee")  # type: ignore[call-arg]
    named.bind("bee", 3, 4)  # type: ignore[call-arg]
    async with other.transaction() as elsewhere:
        await elsewhere.execute(named.bind("bee", 3))  # type: ignore[arg-type]
