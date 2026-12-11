**Breaking:** moved to the statements of `ingot-sql` 0.13: the database no
longer compiles a template (`db.compile` is gone), the runners take a
`PostgresqlStatement`, built by `PostgresqlTemplate` or by `db.queries.create_template(text)`
of `ingot_postgresql.sql.queries`. A template holding a `%`, a quote or a
comment is refused: a literal goes as a value, a name as `SqlName`.
