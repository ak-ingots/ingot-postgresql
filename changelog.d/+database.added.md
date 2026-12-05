The database of PostgreSQL on the base of ingot-sql: `PostgresqlProject` on
`SqlProject`, its `sql.databases.default` a `DefaultPostgresqlDatabase` of
the configs `POSTGRESQL_DEFAULT_*`, on psycopg 3, the extras `binary` and
`c` passed through; a lock waited for `POSTGRESQL_DEFAULT_LOCK_TIMEOUT`; the
errors of PostgreSQL by their SQLSTATE as those of ingot-sql; the rows read
by a cursor of the server. The contract of ingot-sql passed against
PostgreSQL 17.
