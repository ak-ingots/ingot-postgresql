"""The project of the addon: what an application on PostgreSQL inherits from."""

__all__ = ("PostgresqlProject",)

from ingot_sql.project import SqlProject
from ingots.puer import Slot

from .logging import PostgresqlLoggingUnit
from .settings import PostgresqlSettingsUnit
from .sql import PostgresqlSqlUnit


class PostgresqlProject(SqlProject):
    """
    The project of ingot-sql with PostgreSQL bound: :class:`PostgresqlSettingsUnit`,
    :class:`PostgresqlLoggingUnit` and :class:`PostgresqlSqlUnit`, its
    ``sql.databases.default`` a ``DefaultPostgresqlDatabase``. An application
    inherits from it and sets its own ``env_configs_prefix``; the addon run
    on its own (``python -m ingot_postgresql``) keeps the prefix of the
    defaults, ``INGOT``.
    """

    settings = Slot(PostgresqlSettingsUnit)
    logging = Slot(PostgresqlLoggingUnit)
    sql = Slot(PostgresqlSqlUnit)
