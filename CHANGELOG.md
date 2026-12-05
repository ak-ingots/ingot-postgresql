# ingot-postgresql Changelog

<!-- towncrier release notes start -->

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