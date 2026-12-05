# ingot-postgresql

[![PyPI](https://img.shields.io/pypi/v/ingot-postgresql.svg)](https://pypi.org/project/ingot-postgresql/)
[![Python](https://img.shields.io/pypi/pyversions/ingot-postgresql.svg)](https://pypi.org/project/ingot-postgresql/)
[![ci](https://github.com/ak-ingots/ingot-postgresql/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ak-ingots/ingot-postgresql/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/ak-ingots/ingot-postgresql/blob/main/LICENSE)

<!-- Links must be absolute: this README also renders on PyPI. -->

PostgreSQL for Ingots applications: the backend of
[ingot-sql](https://github.com/ak-ingots/ingot-sql), whose databases,
transactions, statements and errors an application writes against. An addon
of [Ingots](https://github.com/ak-ingots/ingots).

**Status:** pre-alpha. The skeleton of the addon: its project, configs,
settings and logging. Next, its database on the base of ingot-sql.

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
