**Breaking:** on ingot-sql 0.16, whose statements it takes ([changelog](https://github.com/ak-ingots/ingot-sql/blob/main/CHANGELOG.md)): a text made once and bound to the values of each call.

  - `PostgresqlTemplate` and `db.queries.create_template` are gone, with no alias: write the text, `%s` for a value and `%%` for a literal `%`, then `Statement(text).bind(...)`. Code of any backend takes `db.queries.generate_placeholders()` and `db.queries.quote_name(name)`.
  - Nothing reads a text now, where a template refused quotes and `%`. Never put a mark in quotes.
  - The type arguments of `PostgresqlStatement` were the row and are now the values: mypy does not tell an old annotation left as it was.
  - `Postgresql` and `PostgresqlStatement` are imported from `ingot_postgresql.sql.queries`; its module `data` is gone.
