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

**Status:** pre-alpha. The database of PostgreSQL, its pool, its queries, and
the contract of ingot-sql passed against PostgreSQL 17.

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
them. A statement is a text made once, `Statement`, then bound to the values of
each call and run by a transaction. Code of PostgreSQL alone writes the text as
psycopg takes it:

```python
from ingot_postgresql.sql.databases import PostgresqlDatabase
from ingot_postgresql.sql.queries import PostgresqlStatement
from ingot_sql.sql import SqlIntegrityError, Statement

ADD_USER: PostgresqlStatement[str, int] = Statement(
    "INSERT INTO users (name, age) VALUES (%s, %s)"
)


async def add_user(db: PostgresqlDatabase, name: str, age: int) -> bool:
    try:
        async with db.transaction() as tx:
            await tx.execute(ADD_USER.bind(name, age))
    except SqlIntegrityError:
        return False  # the name is taken
    return True
```

mypy refuses a statement of another dialect, one not bound, and values of
another type or number. The error is caught around the block of the
transaction, never within it: PostgreSQL refuses the statements that follow, and
the commit is a `SqlDatabaseError` of code `25P02`, all of the block rolled
back. Code written once for any backend takes the marks and the names
from the database, `db.queries.generate_placeholders()` and
`db.queries.quote_name(name)`.

What is of PostgreSQL:

- A value is bound as `%s`, by psycopg, which reads every `%` of the text: a
  literal `%` of a text is written `%%`, with values or none (`LIKE 'b%%'`),
  and a pattern is better a value, `LIKE %s` with `"b%"`.
- A mark is never put in quotes: `WHERE name = %s` is right, `WHERE name = '%s'`
  is not.
- A name goes through `db.queries.quote_name`: it is quoted by `"`, a quote of
  it doubled and a `%` too; a NUL character in it is `SqlStatementError`.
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
- A statement carries 65535 values at most, `SqlStatementError` over it. For
  more, bind a list as one value,
  `WHERE uid = ANY(%s)`.
- `tx.connection` is the `psycopg.AsyncConnection`. The transaction is not to be
  ended by it, `ROLLBACK` or `COMMIT`: the block then ends by a
  `SqlDatabaseError`. Run on it, a text with `%%`
  and no values takes an empty tuple, `execute(text, ())`: psycopg leaves the
  `%%` as it is otherwise.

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
