"""
The settings of the addon: its configs, named ``POSTGRESQL_*``, and the settings
unit of the defaults with them.
"""

__all__ = ("PostgresqlConfigs", "PostgresqlSettingsUnit")

import logging

from ingots.defaults.settings import SettingsUnit
from ingots.defaults.settings.configs import Configs, LogLevelConfig
from ingots.puer import Slot


class PostgresqlConfigs(Configs):
    """
    The configs of the defaults with those of PostgreSQL.
    """

    POSTGRESQL_LOGGING_LEVEL = LogLevelConfig(logging.INFO)


class PostgresqlSettingsUnit(SettingsUnit):
    """The settings unit, with the addon's :class:`PostgresqlConfigs`."""

    configs = Slot(PostgresqlConfigs)
