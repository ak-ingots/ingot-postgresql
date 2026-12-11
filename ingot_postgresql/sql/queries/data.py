"""The dialect of PostgreSQL: its marker and its statements."""

__all__ = ("Postgresql", "PostgresqlStatement")

# pyflakes misses a name used in the default of a type parameter alone
import typing as t  # noqa: F401

from ingot_sql.sql import Statement


class Postgresql:
    """The marker of the dialect of PostgreSQL, for mypy alone."""


type PostgresqlStatement[RowType = tuple[t.Any, ...]] = Statement[Postgresql, RowType]
