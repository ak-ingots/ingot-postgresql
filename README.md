# ingot-postgresql

[![PyPI](https://img.shields.io/pypi/v/ingot-postgresql.svg)](https://pypi.org/project/ingot-postgresql/)
[![Python](https://img.shields.io/pypi/pyversions/ingot-postgresql.svg)](https://pypi.org/project/ingot-postgresql/)
[![ci](https://github.com/ak-ingots/ingot-postgresql/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ak-ingots/ingot-postgresql/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/ak-ingots/ingot-postgresql/blob/main/LICENSE)

<!-- Links must be absolute: this README also renders on PyPI. -->

PostgreSQL for Ingots applications: the backend of
[ingot-sql](https://github.com/ak-ingots/ingot-sql) on psycopg 3, the
standard driver of PostgreSQL in Python. An application writes against ingot-sql, its
transactions, statements and errors, and binds PostgreSQL once. An addon of
[Ingots](https://github.com/ak-ingots/ingots).

**Status:** pre-alpha. The database of PostgreSQL, its pool, `PostgresqlTemplate` of its
statements, and the contract of ingot-sql passed against PostgreSQL 17.

## For Consumers

### Install

```sh
uv add "ingot-postgresql[binary]"   # psycopg with its libpq; [c] builds it, none takes the system's
```

### Integrate

An application of Ingots has its own configs, settings, logging and project;
each takes the class of the addon among its bases:

```python
# app/project.py
import typing as t

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.logging import PostgresqlLoggingUnit
from ingot_postgresql.settings import PostgresqlConfigs, PostgresqlSettingsUnit
from ingots.puer import Slot


class AppConfigs(PostgresqlConfigs):
    pass


class AppSettingsUnit(PostgresqlSettingsUnit):
    configs = Slot(AppConfigs)


class AppLoggingUnit(PostgresqlLoggingUnit):
    project: "AppProject"


class AppProject(PostgresqlProject):
    env_configs_prefix = "APP"
    settings = Slot(AppSettingsUnit)
    logging = Slot(AppLoggingUnit)
```

`PostgresqlProject` is the `SqlProject` of ingot-sql with PostgreSQL bound: its
`sql.databases.default` is a `DefaultPostgresqlDatabase` of the configs
`POSTGRESQL_DEFAULT_*`. The application runs through its own `__main__.py`:

```python
# app/__main__.py
import sys

from ingots.defaults.cli import CommandRunner
from ingots.defaults.logging import configure_startup_logging

from .project import AppProject

configure_startup_logging()
sys.exit(CommandRunner(AppProject).run())
```

```sh
uv run python -m app settings list    # the configs, POSTGRESQL_* among them
uv run python -m app logging info     # the loggers, ingot_postgresql among them
```

`ingot-postgresql/project` writes the project of an application on
PostgreSQL, over `ingots/project` (which it includes, with its `--name` and
`--parent`): the settings, logging and SQL units over those of the addon, an
entry point and a test. With no name it is a flat application; with one, a
package:

```sh
uvx --from ak-py-bootstrap --with ingot-postgresql bootstrap build ingot-postgresql/project \
    --name demo-shop --parent shop
```

### Use

The statements, the transactions, the rows and the errors are those of
ingot-sql, [its README](https://github.com/ak-ingots/ingot-sql#readme) tells
them. A statement is built from a template of PostgreSQL, `PostgresqlTemplate`,
declared once, then run by a transaction:

```python
from ingot_postgresql.sql.queries import PostgresqlTemplate
from ingot_sql.sql import SqlName

ADD_USER = PostgresqlTemplate("INSERT INTO {} (name, age) VALUES ({}, {})")

db = await self.project.sql.databases.default
statement = ADD_USER.build(SqlName("users"), name, age)
async with db.transaction() as tx:
    await tx.execute(statement)
```

The statement is a `PostgresqlStatement`: mypy refuses one of another dialect,
run or given as a fragment. Code written once for any backend takes the same
`BaseSqlTemplate` from the database, `db.queries.create_template(text)`.

**The text of a template is code of its author alone.** Give the data of
outside as params, the names as `SqlName`, never by an f-string or a
concatenation: mypy takes any `str` for a `LiteralString`, and the check of a
template catches slips, not those. Test each new template on a real database.

PostgreSQL adds a few of its own:

- A value is bound as `%s`, by psycopg, which reads every `%` of the text:
  a template holding a `%` is refused. Modulo is `MOD()`, a pattern of `LIKE`
  a value. A `%` of a name is doubled by `PostgresqlTemplate`, so that it is itself.
- A name is quoted by `"`, a quote of it doubled; a NUL character in it is
  refused.
- A text of PostgreSQL holds no NUL character: a `str` holding one is a
  `SqlDatabaseError` when the statement runs; `bytes` hold it.
- A lock held by another connection is waited for
  `POSTGRESQL_DEFAULT_LOCK_TIMEOUT` seconds, `lock_timeout` of the session,
  then `SqlTransientError`; so is a serialization failure or a deadlock.
- The rows of `fetch_all` are read by a cursor of the server, a named one, in
  the transaction, a batch at a time.
- A statement cancelled is cancelled on the server too; its connection
  stays usable.
- A connection that fails, refused, lost, or its password wrong, is
  `SqlTransientError` with no code: libpq tells them apart by the text of
  its message alone.
- `tx.connection` is the `psycopg.AsyncConnection`.

### Configs

Set as environment variables with the prefix of the project
(`APP_POSTGRESQL_DEFAULT_HOST`), in a `--configs-file` or with `--config`.

| Name | Default | Meaning |
|---|---|---|
| `SQL_LOGGING_LEVEL` | `INFO` | the level of the logger of ingot-sql, `ingot_sql` |
| `POSTGRESQL_LOGGING_LEVEL` | `INFO` | the level of the logger of the addon, `ingot_postgresql` |
| `POSTGRESQL_DEFAULT_HOST` | `localhost` | the server |
| `POSTGRESQL_DEFAULT_PORT` | `5432` | its port |
| `POSTGRESQL_DEFAULT_USER` | `postgres` | the user to log in as |
| `POSTGRESQL_DEFAULT_PASSWORD` | | its password, hidden in the listings |
| `POSTGRESQL_DEFAULT_DATABASE` | `postgres` | the database to connect to |
| `POSTGRESQL_DEFAULT_TIMEOUT` | `10.0` | the seconds to wait to connect, rounded up |
| `POSTGRESQL_DEFAULT_LOCK_TIMEOUT` | `50.0` | the seconds to wait for a lock |
| `POSTGRESQL_DEFAULT_POOL_SIZE` | `5` | the connections of the pool |

## Development

Requires [uv](https://docs.astral.sh/uv/) and `make`; uv fetches the
interpreters it needs.

```sh
make                 # the target list
make check           # everything CI runs: lint, test, coverage, wheel-test, cl-check
make format          # isort, black
make all             # build the sdist and the wheel into dist/
```

- Every change users should know about adds a news fragment to `changelog.d/`
  (see [its README](https://github.com/ak-ingots/ingot-postgresql/blob/main/changelog.d/README.md)).
- A release is a pull request setting the version (`uv version X.Y.Z`) and
  collating the changelog (`make cl-build VERSION=X.Y.Z`), then the tag
  `vX.Y.Z` on `main`: the `release` workflow publishes the tested build to
  TestPyPI, then to PyPI. Run by hand, it rehearses on TestPyPI only.

## License

[Apache 2.0](https://github.com/ak-ingots/ingot-postgresql/blob/main/LICENSE).
