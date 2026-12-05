"""The SQL unit of ingot-sql with the databases of PostgreSQL."""

__all__ = ("PostgresqlSqlUnit",)

from ingot_sql.sql import SqlUnit
from ingots.puer import Slot

from .databases import PostgresqlSqlDatabasesUnit


class PostgresqlSqlUnit(SqlUnit):
    databases = Slot(PostgresqlSqlDatabasesUnit)
