"""The project of the addon: what an application inherits from."""

__all__ = ("PostgresqlProject",)

from ingots.defaults import Project
from ingots.puer import Slot

from .logging import PostgresqlLoggingUnit
from .settings import PostgresqlSettingsUnit


class PostgresqlProject(Project):
    """
    The project of the defaults with the addon's :class:`PostgresqlSettingsUnit` and
    :class:`PostgresqlLoggingUnit`. An application inherits from it and sets its own
    ``env_configs_prefix``; the addon run on its own (``python -m ingot_postgresql``)
    keeps the prefix of the defaults, ``INGOT``.
    """

    settings = Slot(PostgresqlSettingsUnit)
    logging = Slot(PostgresqlLoggingUnit)
