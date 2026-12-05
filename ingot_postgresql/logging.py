"""The logging unit of ingot-sql with the logger of the addon."""

__all__ = ("PostgresqlLoggingUnit",)

import typing as t

from ingot_sql.logging import SqlLoggingUnit

if t.TYPE_CHECKING:
    from .project import PostgresqlProject


class PostgresqlLoggingUnit(SqlLoggingUnit):
    """
    The logging unit of ingot-sql, with the logger of the addon,
    ``ingot_postgresql``, at ``POSTGRESQL_LOGGING_LEVEL``.
    """

    project: "PostgresqlProject"

    @t.override
    def build_loggers(self) -> dict[str, dict[str, t.Any]]:
        level = self.project.settings.configs.POSTGRESQL_LOGGING_LEVEL
        addon = {"level": level, "handlers": ["default"], "propagate": False}
        return {**super().build_loggers(), "ingot_postgresql": addon}
