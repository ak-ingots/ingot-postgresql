"""The default database of PostgreSQL."""

__all__ = ("DefaultPostgresqlDatabase",)

import typing as t

from .base import PostgresqlDatabase

if t.TYPE_CHECKING:
    from ingot_postgresql.project import PostgresqlProject


class DefaultPostgresqlDatabase(PostgresqlDatabase):
    """The database of the configs ``POSTGRESQL_DEFAULT_*``."""

    project: "PostgresqlProject"

    @t.override
    def _get_host(self) -> str:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_HOST

    @t.override
    def _get_port(self) -> int:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_PORT

    @t.override
    def _get_user(self) -> str:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_USER

    @t.override
    def _get_password(self) -> str:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_PASSWORD

    @t.override
    def _get_database(self) -> str:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_DATABASE

    @t.override
    def _get_timeout(self) -> float:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_TIMEOUT

    @t.override
    def _get_lock_timeout(self) -> float:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_LOCK_TIMEOUT

    @t.override
    def _get_pool_size(self) -> int:
        return self.project.settings.configs.POSTGRESQL_DEFAULT_POOL_SIZE
