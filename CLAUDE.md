# CLAUDE.md

Guidance for Claude Code in this repository. Keep it under 200 lines and do not
repeat what README, `docs/` or the ADRs say: link to them.

## What this is

`ingot-postgresql`: an addon of [Ingots](https://github.com/ak-ingots/ingots),
the backend of PostgreSQL of
[ingot-sql](https://github.com/ak-ingots/ingot-sql) on its driver, psycopg 3:
its database, `sql.databases.default`, on the base and the pool of
ingot-sql, `PostgresqlTemplate`, its `BaseSqlTemplate`, and the contract of ingot-sql run
against PostgreSQL.
A library (ADR 0003), Python >= 3.14, part of the
[ak-ingots](https://github.com/ak-ingots) ecosystem; the meta repository
`ingots-libs` holds the ecosystem-wide decisions in `docs/adr/`.

## Layout

- `project.py`: `PostgresqlProject`, with `PostgresqlSettingsUnit` and the configs
  `POSTGRESQL_*` (`settings.py`), `PostgresqlLoggingUnit` (`logging.py`, the
  logger `ingot_postgresql`) and `PostgresqlSqlUnit` (`sql/`), each on the
  class of ingot-sql.
- `sql/databases/`: `PostgresqlSqlDatabasesUnit`; `base.py`,
  `PostgresqlDatabase`, the hooks of the base of ingot-sql on psycopg 3;
  `default.py`, `DefaultPostgresqlDatabase` on `POSTGRESQL_DEFAULT_*`.
- `sql/queries/`: `PostgresqlQueriesUnit`, `db.queries` of a database;
  `data.py`, the marker `Postgresql` and `PostgresqlStatement`;
  `template.py`, `PostgresqlTemplate`.
- `tests/test_queries.py` the statements built, with no server;
  `tests/test_server.py` runs the contract of ingot-sql against the
  PostgreSQL of `docker-compose.yml`; `tests/test_readme.py` the README for
  consumers.
- `python -m ingot_postgresql` runs the addon on its own (prefix `INGOT`).
- `py_bootstrap/`, the domain `ingot-postgresql` of `bootstrap`: `project/`
  (`ingot-postgresql/project`, including `ingots/project` and owning its
  files that differ: `project.py`, `settings.py`, `logging.py`, `sql.py`),
  its templates are plain, and no tool of the checks reads them (`*.tmpl`).

## Commands

Everything goes through `make` (run `make` alone for the target list); uv
provides the environments and interpreters.

```bash
make check        # what CI runs: lint, test, coverage, wheel-test, integration, cl-check
make lint         # black --check, isort --check, flake8, mypy --strict
make test         # unittest on the working tree, the server tests skipped
make coverage     # the same under coverage, with PostgreSQL in Docker; fails below 99%
make integration  # tests.test_server against the PostgreSQL of docker-compose.yml
make wheel-test   # unittest on the built wheel, PYTHONS="3.14 3.15"
make format       # isort, black
```

One test: `uv run python -m unittest tests.test_canary.CanaryTestCase`.

## Rules

The rules of every package, the commits, GitHub, the releases, the code
and the comments, are in the `CLAUDE.md` of the meta repository
(`ingots-libs`, next to this one) and in its `docs/adr/`. Of this package:

- Versions start at 0.1.0; a version is published only once.
- The supported interpreters are listed in three places with nothing linking
  them: `PYTHONS` in the Makefile, the classifiers and the `wheel` matrix in
  `.github/workflows/ci.yml`. Change them together.
- A unit lives in the `__init__.py` of its package, as in `ingots.defaults`,
  or in a module of its name when it has nothing beside it (`settings.py`,
  `logging.py`); a class takes the prefix `Postgresql`, so that an application
  imports it under its own name.
- The package mirrors the place it fills in the tree of ingot-sql: its
  database in `sql/databases/`, its queries in `sql/queries/`.

## Design

The settings it extends are documented in `ingots`:
`docs/defaults/settings.md` and `docs/defaults/addon.md`.
The design of the databases and their backends is
`docs/design/sql-databases/` of the meta repository, that of the statements
`docs/design/sql-layer/`.
