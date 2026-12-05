"""The database of PostgreSQL without a server: its errors and its statements."""

import unittest

import psycopg
from ingot_sql.sql import (
    Sql,
    SqlDatabaseError,
    SqlIntegrityError,
    SqlTransientError,
)
from psycopg import errors

from ingot_postgresql.sql.databases import DefaultPostgresqlDatabase


def create_database() -> DefaultPostgresqlDatabase:
    return DefaultPostgresqlDatabase.__new__(DefaultPostgresqlDatabase)


class TranslateErrorTestCase(unittest.TestCase):
    def translate(self, error: Exception) -> SqlDatabaseError:
        return create_database()._translate_error(error)

    def test_a_constraint_refused_is_an_integrity_error(self) -> None:
        for error in (
            errors.UniqueViolation(),
            errors.NotNullViolation(),
            errors.ForeignKeyViolation(),
            errors.CheckViolation(),
        ):
            with self.subTest(error):
                translated = self.translate(error)
                self.assertIs(type(translated), SqlIntegrityError)
                self.assertEqual(translated.code, error.sqlstate)

    def test_a_failure_to_retry_is_transient(self) -> None:
        for error in (
            errors.SerializationFailure(),
            errors.DeadlockDetected(),
            errors.LockNotAvailable(),
            psycopg.OperationalError("connection lost"),
        ):
            with self.subTest(error):
                self.assertIs(type(self.translate(error)), SqlTransientError)

    def test_the_rest_is_a_database_error(self) -> None:
        for error, code in (
            (errors.UndefinedTable(), "42P01"),
            (psycopg.DatabaseError("no sqlstate"), ""),
            (ValueError("not of the driver"), ""),
        ):
            with self.subTest(error):
                translated = self.translate(error)
                self.assertIs(type(translated), SqlDatabaseError)
                self.assertEqual(translated.code, code)


class CompileTestCase(unittest.TestCase):
    def test_a_percent_of_the_text_is_doubled_for_psycopg(self) -> None:
        sql = Sql("SELECT name FROM users WHERE name LIKE 'a%' AND age >= {}", 18)
        statement = create_database().compile(sql)
        self.assertEqual(
            (statement.text, statement.values),
            ("SELECT name FROM users WHERE name LIKE 'a%%' AND age >= %s", (18,)),
        )
