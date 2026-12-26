"""The queries of PostgreSQL, no server, and what mypy takes and refuses."""

import itertools
import typing as t

import psycopg
from ingot_sql.sql import BoundStatement, SqlStatementError, Statement
from ingot_sql.sql.queries import BaseSqlQueriesUnit
from ingots.testing import ProjectFixture, ProjectTestCase

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql.queries import Postgresql, PostgresqlStatement

from .names import Name


class QueriesTestCase(ProjectTestCase):
    app = ProjectFixture(PostgresqlProject)

    async def test_the_marks_have_no_end(self) -> None:
        marks = self.app.sql.databases.default.queries.generate_placeholders()
        self.assertEqual(list(itertools.islice(marks, 1000)), ["%s"] * 1000)

    async def test_a_name_is_quoted_each_quote_and_percent_doubled(self) -> None:
        quote = self.app.sql.databases.default.queries.quote_name
        self.assertEqual(quote(Name('a"b`10% \\')), '"a""b`10%% \\"')

    async def test_a_name_the_driver_cannot_carry_is_refused(self) -> None:
        name = Name("a\0b")
        with self.assertRaises(SqlStatementError) as caught:
            self.app.sql.databases.default.queries.quote_name(name)
        self.assertIs(caught.exception.sql, name)


# What mypy takes and refuses, checked by `make lint`: never called. Each
# `type: ignore` is a line that must be an error, else mypy reports the ignore
# unused.
async def check_types(
    project: PostgresqlProject, named: PostgresqlStatement[str]
) -> None:
    db = project.sql.databases.default
    bound = named.bind("bee")
    # the alias is the statement of the dialect of PostgreSQL, its database's too
    t.assert_type(bound, BoundStatement[Postgresql])
    t.assert_type(get_mark(db.queries), Statement[Postgresql])
    async with db.transaction() as tx:
        t.assert_type(tx.connection, psycopg.AsyncConnection[tuple[t.Any, ...]])
        await tx.execute(bound)
        await tx.execute(BoundStatement[int](text=""))  # type: ignore[arg-type]


def get_mark[DialectType](
    queries: BaseSqlQueriesUnit[DialectType],
) -> Statement[DialectType]:
    """The author of an addon: a statement of whatever dialect it is given."""
    return Statement(next(queries.generate_placeholders()))
