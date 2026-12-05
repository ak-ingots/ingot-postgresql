# ingot-postgresql Changelog

<!-- towncrier release notes start -->

## [0.2.0] - 2026-12-05
### Added
- The database of PostgreSQL on the base of ingot-sql: `PostgresqlProject` on
  `SqlProject`, its `sql.databases.default` a `DefaultPostgresqlDatabase` of
  the configs `POSTGRESQL_DEFAULT_*`, on psycopg 3, the extras `binary` and
  `c` passed through; a lock waited for `POSTGRESQL_DEFAULT_LOCK_TIMEOUT`; the
  errors of PostgreSQL by their SQLSTATE as those of ingot-sql; the rows read
  by a cursor of the server. The contract of ingot-sql passed against
  PostgreSQL 17.

## [0.1.0] - 2026-12-05
### Added
- Started ingot-postgresql, an addon of Ingots for PostgreSQL, the backend of
  ingot-sql, for `ingots` 0.39. Its skeleton: `PostgresqlProject`, the project
  of the defaults with the addon's `PostgresqlSettingsUnit`, whose
  `PostgresqlConfigs` add `POSTGRESQL_LOGGING_LEVEL`, and
  `PostgresqlLoggingUnit`, which adds the logger `ingot_postgresql` at that
  level; `python -m ingot_postgresql` runs it on its own. The development
  automation of the ecosystem comes with it: `make check` (lint, tests on the
  working tree and on the built wheel for every supported Python, coverage,
  changelog check), towncrier news fragments, and the `ci` and `release`
  workflows.