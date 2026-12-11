"""The template of a statement of PostgreSQL, :class:`PostgresqlTemplate`."""

__all__ = ("PostgresqlTemplate",)

import typing as t

from ingot_sql.sql import BaseSqlTemplate

from .data import Postgresql


class PostgresqlTemplate[RowType = tuple[t.Any, ...]](
    BaseSqlTemplate[Postgresql, RowType]
):
    """
    A template of PostgreSQL, its placeholder ``%s`` of psycopg; it refuses
    a ``%`` too.

    The text of a template is code of its author alone: data of outside goes
    as params, names as ``SqlName``, never by an f-string. Test each new
    template on a real database.
    """

    # psycopg reads every % of the text, with values or with none
    FORBIDDEN = (*BaseSqlTemplate.FORBIDDEN, "%")

    @t.override
    def _get_placeholder(self) -> str:
        return "%s"

    @t.override
    def _quote_name(self, name: str) -> str:
        return '"' + name.replace('"', '""').replace("%", "%%") + '"'
