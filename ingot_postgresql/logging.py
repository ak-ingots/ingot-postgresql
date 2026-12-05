"""The logging unit of the defaults with the logger of the addon."""

__all__ = ("PostgresqlLoggingUnit",)

import typing as t

from ingots.defaults.logging import LoggingUnit

if t.TYPE_CHECKING:
    from .project import PostgresqlProject


class PostgresqlLoggingUnit(LoggingUnit):
    """
    The logging unit, with the logger of the addon, ``ingot_postgresql``, at
    ``POSTGRESQL_LOGGING_LEVEL``.
    """

    project: "PostgresqlProject"

    @t.override
    def build_loggers(self) -> dict[str, dict[str, t.Any]]:
        level = self.project.settings.configs.POSTGRESQL_LOGGING_LEVEL
        addon = {"level": level, "handlers": ["default"], "propagate": False}
        return {**super().build_loggers(), "ingot_postgresql": addon}
