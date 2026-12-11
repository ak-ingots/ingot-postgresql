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

## Commits and GitHub

- Never commit, amend, push, open a pull request, tag or rewrite history on
  your own initiative: show a summary and the proposed message, wait for an
  explicit approval of that commit. One approval does not extend to the
  next. Never merge a pull request: the user does (`gh pr merge` is denied).
- The remote is `ak-ingots/ingot-postgresql`. Inside the `ingots-libs`
  checkout, run gh and git network commands as
  `direnv exec /home/bee/work/ingots-libs <cmd>` (the token comes from its
  `.envrc`; never read it).
- `main` and `release/X.Y` are protected by a ruleset: no direct push, force
  push or deletion; pull requests only, squash-merged, with every CI job
  green on a branch up to date with `main`. One change per branch and PR,
  kept to one commit; the squash commit takes the PR title and description,
  so write them as the commit message. The `Co-Authored-By` trailer goes in
  the branch commit only: GitHub carries it to the end of the squash commit.
- Before pushing a branch, rebase it onto the current `main` and run
  `make check`. After the user merges, switch to `main`, pull and delete the
  local branch.
- A release: a pull request sets the version (`uv version X.Y.Z`) and
  collates the changelog (`make cl-build VERSION=X.Y.Z`); after the merge,
  the tag `vX.Y.Z` on its commit starts the `release` workflow, which
  publishes to TestPyPI, tests the package installed from it (the shared
  workflow `index-test`), then publishes to PyPI once the user approves the
  `pypi` environment. Run by hand, the workflow rehearses on TestPyPI only.

## Rules

- Every change users should know about adds a fragment to `changelog.d/`
  (`<issue>.<type>.md` or `+<slug>.<type>.md`, see `changelog.d/README.md`);
  `cl-check` fails CI without one.
- The version is static in `pyproject.toml` (`uv_build`, no setuptools-scm);
  it changes only at release time.
- Versions start at 0.1.0; a version is published only once.
- `ingots` is pinned to a minor version: before 1.0 a minor
  version of the framework may break its addons. Moving on to the next one
  is a change of its own, with a news fragment.
- Flat layout: the package is `ingot_postgresql/` at the root. The wheel must be
  complete: `make wheel-test` imports the package only from the wheel.
- Tests are stdlib `unittest`, no pytest. Code passes `mypy --strict` with
  `explicit-override`: every override takes `@t.override`; black at 88
  columns.
- The supported interpreters are listed in three places with nothing linking
  them: `PYTHONS` in the Makefile, the classifiers and the `wheel` matrix in
  `.github/workflows/ci.yml`. Change them together.
- CI runs exactly the `make` targets; a new check goes into `make check` and
  `ci.yml` together.
- A comment tells what the code cannot: why it is so, a constraint from
  outside (a bug of a library, a standard, a measure), a trap for the next
  change. None repeats the code, a name, a docstring or what a key of a
  config says, nor tells the history of a change: that is the commit's.
  Reading it, one thinks "ah, so that's it"; a comment that gives no such
  moment states the obvious and goes.
- A TODO names its issue of GitHub, `# TODO(#42): ...`, of another
  repository `# TODO(ak-ingots/ingots#42): ...`: one without an issue is
  never done. No issue, no TODO: do it now, or open the issue first.
- A type is narrowed by an annotation in the class, not by `t.cast` at
  each use: an entity its project or parent, `project: "AuthProject"`,
  `parent: AuthProofsOwner`, a mixin too, a mixin of two projects naming a
  type of both; an error its `args`, `args: tuple[str, int]`. `t.cast`
  stays where no class can carry the type: a function whose parameter
  cannot be narrowed, a value from a library or from outside.
- Code layout and naming follow ADR 0007; the PUER rules of `ingots` apply to
  an addon too: hooks start with an underscore and are overridden, not
  called; a protected member is touched only by its class, its subclasses
  and its own package.

Of this package:

- A unit lives in the `__init__.py` of its package, as in `ingots.defaults`,
  or in a module of its name when it has nothing beside it (`settings.py`,
  `logging.py`); a class takes the prefix `Postgresql`, so that an application
  imports it under its own name.
- The package mirrors the place it fills in the tree of ingot-sql: its
  database in `sql/databases/`, its queries in `sql/queries/`.

## Design

An addon extends the framework through slots and subclassing (ADR 0004) and
ships contract tests that its consumers run (ADR 0005); design principles in
ADR 0006. The settings it extends are documented in `ingots`:
`docs/defaults/settings.md` and `docs/defaults/addon.md`.
The design of the databases and their backends is
`docs/design/sql-databases/` of the meta repository, that of the statements
`docs/design/sql-layer/`.
