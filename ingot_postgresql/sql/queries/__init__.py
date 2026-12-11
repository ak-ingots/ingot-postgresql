"""
The queries of PostgreSQL, ``db.queries`` of its database: the marker of the
dialect, its statements, its template and the unit of them, no database needed.
"""

__all__ = (
    "Postgresql",
    "PostgresqlQueriesUnit",
    "PostgresqlTemplate",
    "PostgresqlStatement",
)

import typing as t

from ingot_sql.sql.queries import BaseSqlQueriesUnit

from .data import Postgresql, PostgresqlStatement
from .template import PostgresqlTemplate


class PostgresqlQueriesUnit(BaseSqlQueriesUnit[Postgresql]):
    """
    The queries of PostgreSQL, ``db.queries`` of a
    :class:`~ingot_postgresql.sql.databases.PostgresqlDatabase`.
    """

    @t.override
    def create_template(self, text: t.LiteralString) -> PostgresqlTemplate[t.Any]:
        return PostgresqlTemplate(text)
