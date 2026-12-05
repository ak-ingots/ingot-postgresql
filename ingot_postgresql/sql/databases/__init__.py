"""The databases of PostgreSQL, each a component of ingot-sql."""

__all__ = (
    "DefaultPostgresqlDatabase",
    "PostgresqlDatabase",
    "PostgresqlSqlDatabasesUnit",
)

from ingot_sql.sql.databases import SqlDatabasesUnit
from ingots.puer import Slot

from .base import PostgresqlDatabase
from .default import DefaultPostgresqlDatabase


class PostgresqlSqlDatabasesUnit(SqlDatabasesUnit):
    """
    The databases, the default one of PostgreSQL. An application with more
    databases adds them in a subclass, each a subclass of
    :class:`PostgresqlDatabase` with configs of its own.
    """

    default = Slot(DefaultPostgresqlDatabase)
