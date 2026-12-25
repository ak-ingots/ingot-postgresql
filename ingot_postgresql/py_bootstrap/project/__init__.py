"""A project on PostgreSQL: the settings, the logging, the SQL unit and the
project of an application or a package, over `ingots/project`."""

__all__ = ("DESCRIPTION", "INCLUDES", "NEXT_STEPS", "Params")

from py_bootstrap import params

DESCRIPTION = (
    "A project on PostgreSQL: its settings, logging and SQL units, the "
    "project, an entry point and a test; with no name, a flat application"
)

INCLUDES = ["ingots/project"]

NEXT_STEPS = """
Install the addon with the libpq of psycopg: `ingot-postgresql[binary]`
(`[c]` builds it, none takes the one of the system).

The default database is the component `sql.databases.default`, read from
the configs `POSTGRESQL_DEFAULT_HOST`, `_PORT`, `_USER`, `_PASSWORD`,
`_DATABASE`, `_TIMEOUT`, `_LOCK_TIMEOUT` and `_POOL_SIZE`; the project reads
them with its own prefix (`APP_` of a flat application, `INGOT_` inherited by
a package). `@RUN_COMMAND@ settings list` shows them with their values.

Another database is a subclass of `PostgresqlDatabase` with configs of its
own, `POSTGRESQL_<NAME>_*`, put into a slot of `@CLASS_NAME@SqlDatabasesUnit`.
"""


class Params(params.Params):
    """Everything comes from `ingots/project`."""
