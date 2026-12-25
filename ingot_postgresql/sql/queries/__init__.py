"""
The queries of PostgreSQL, ``db.queries`` of its database: the marker of the
dialect, its statements and the unit of them, no database needed.
"""

__all__ = ("Postgresql", "PostgresqlQueriesUnit", "PostgresqlStatement")

import itertools
import typing as t
from collections.abc import Iterator

from ingot_sql.sql import Statement
from ingot_sql.sql.queries import BaseSqlQueriesUnit


class Postgresql:
    """The marker of the dialect of PostgreSQL, for mypy alone."""


type PostgresqlStatement[*ValuesType] = Statement[Postgresql, *ValuesType]


class PostgresqlQueriesUnit(BaseSqlQueriesUnit[Postgresql]):
    """
    The queries of PostgreSQL, ``db.queries`` of a
    :class:`~ingot_postgresql.sql.databases.PostgresqlDatabase`: the mark
    ``%s`` of psycopg, a name in double quotes. A literal ``%`` of a text is
    written ``%%``, with values or none; a mark is never put in quotes::

        WHERE name = %s       -- right
        WHERE name = '%s'     -- wrong
    """

    @t.override
    def _generate_placeholders(self) -> Iterator[str]:
        return itertools.repeat("%s")

    @t.override
    def _quote_name(self, name: str) -> str:
        # psycopg reads every % of the text, a name's too
        return '"' + name.replace('"', '""').replace("%", "%%") + '"'
