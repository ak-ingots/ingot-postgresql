# ingot-postgresql Changelog

<!-- towncrier release notes start -->

## [0.7.0] - 2026-12-31
### Changed
- A statement of more than 65535 values is refused by `SqlStatementError`, no more `SqlTransientError`.
- Moved on to ingots 0.43 and ingot-sql 0.18.

### Fixed
- A transaction whose block caught an error of a statement, or ended it by hand, `ROLLBACK` or `COMMIT` on `tx.connection`, raises `SqlDatabaseError` at its commit: PostgreSQL rolled the rows back in silence.

## [0.6.0] - 2026-12-26
### Changed
- **Breaking:** on ingot-sql 0.17, whose statements it takes ([changelog](https://github.com/ak-ingots/ingot-sql/blob/main/CHANGELOG.md)): a text made once and bound to the values of each call.

    - `PostgresqlTemplate` and `db.queries.create_template` are gone, with no alias: write the text, `%s` for a value and `%%` for a literal `%`, then `Statement(text).bind(...)`. Code of any backend takes `db.queries.generate_placeholders()` and `db.queries.quote_name(name)`.
    - Nothing reads a text now, where a template refused quotes and `%`. Never put a mark in quotes.
    - The type arguments of `PostgresqlStatement` were the row and are now the values: mypy does not tell an old annotation left as it was.
    - `Postgresql` and `PostgresqlStatement` are imported from `ingot_postgresql.sql.queries`; its module `data` is gone.
- Moved on to ingots 0.42.

## [0.5.0] - 2026-12-25
### Added
- Added the bootstrap `ingot-postgresql/project`, a project on PostgreSQL: its settings, logging and SQL units, the project, an entry point and a test, flat or as a package.

### Changed
- On ingots 0.41 and ingot-sql 0.15.

## [0.4.0] - 2026-12-24
### Changed
- On ingots 0.40 and ingot-sql 0.14.
  The test reads the name of a table by `get_name()`.

## [0.3.0] - 2026-12-11
### Changed
- **Breaking:** moved to the statements of `ingot-sql` 0.13: the database no
  longer compiles a template (`db.compile` is gone), the runners take a
  `PostgresqlStatement`, built by `PostgresqlTemplate` or by `db.queries.create_template(text)`
  of `ingot_postgresql.sql.queries`. A template holding a `%`, a quote or a
  comment is refused: a literal goes as a value, a name as `SqlName`.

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