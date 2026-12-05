"""
The settings of the addon: its configs, named ``POSTGRESQL_*``, and the settings
unit of ingot-sql with them.
"""

__all__ = ("PostgresqlConfigs", "PostgresqlSettingsUnit")

import logging

from ingot_sql.settings import SqlConfigs, SqlSettingsUnit
from ingots.defaults.settings.configs import (
    FloatConfig,
    IntConfig,
    LogLevelConfig,
    SecureStrConfig,
    StrConfig,
)
from ingots.puer import Slot


class PostgresqlConfigs(SqlConfigs):
    """
    The configs of ingot-sql with those of PostgreSQL. ``POSTGRESQL_DEFAULT_*`` are
    those of the default database: another takes configs of its own,
    ``POSTGRESQL_<NAME>_*``.
    """

    POSTGRESQL_LOGGING_LEVEL = LogLevelConfig(logging.INFO)

    POSTGRESQL_DEFAULT_HOST = StrConfig("localhost")
    POSTGRESQL_DEFAULT_PORT = IntConfig(5432)
    POSTGRESQL_DEFAULT_USER = StrConfig("postgres")
    POSTGRESQL_DEFAULT_PASSWORD = SecureStrConfig("")
    POSTGRESQL_DEFAULT_DATABASE = StrConfig("postgres")
    POSTGRESQL_DEFAULT_TIMEOUT = FloatConfig(10.0)
    POSTGRESQL_DEFAULT_LOCK_TIMEOUT = FloatConfig(50.0)
    POSTGRESQL_DEFAULT_POOL_SIZE = IntConfig(5)


class PostgresqlSettingsUnit(SqlSettingsUnit):
    """The settings unit, with the addon's :class:`PostgresqlConfigs`."""

    configs = Slot(PostgresqlConfigs)
