"""The database of PostgreSQL without a server: its configs, its errors."""

import unittest
from unittest import mock

import psycopg
from ingot_sql.sql import SqlDatabaseError, SqlIntegrityError, SqlTransientError
from ingots.testing import ProjectFixture, ProjectTestCase
from psycopg import errors

from ingot_postgresql import PostgresqlProject
from ingot_postgresql.sql.databases import DefaultPostgresqlDatabase

SECRET = "s3cret"


class ConnectTestCase(ProjectTestCase):
    async def test_the_driver_is_given_the_configs(self) -> None:
        # the seconds to connect are whole for libpq, rounded up, and 0 no limit
        for timeout, seconds in (("2.5", 3), ("0", 1)):
            with self.subTest(timeout):
                project = await ProjectFixture(
                    PostgresqlProject,
                    configs={
                        "POSTGRESQL_DEFAULT_HOST": "db.example",
                        "POSTGRESQL_DEFAULT_PORT": "5433",
                        "POSTGRESQL_DEFAULT_USER": "bee",
                        "POSTGRESQL_DEFAULT_PASSWORD": SECRET,
                        "POSTGRESQL_DEFAULT_DATABASE": "shop",
                        "POSTGRESQL_DEFAULT_TIMEOUT": timeout,
                    },
                ).create(self)
                db = project.sql.databases.default
                with mock.patch("psycopg.AsyncConnection.connect") as connect:
                    await db._connect()
                expected = {
                    "host": "db.example",
                    "port": 5433,
                    "user": "bee",
                    "password": SECRET,
                    "dbname": "shop",
                    "connect_timeout": seconds,
                }
                given = connect.call_args.kwargs
                self.assertEqual({name: given[name] for name in expected}, expected)
                self.assertEqual(
                    repr(db), "<DefaultPostgresqlDatabase db.example:5433/shop>"
                )


class TranslateErrorTestCase(unittest.TestCase):
    def translate(self, error: Exception) -> SqlDatabaseError:
        return DefaultPostgresqlDatabase.__new__(
            DefaultPostgresqlDatabase
        )._translate_error(error)

    def test_an_error_of_the_server_is_told_by_its_sqlstate(self) -> None:
        for kind, codes in (
            (SqlIntegrityError, ("23505", "23502", "23503", "23514")),
            (SqlTransientError, ("40001", "40P01", "55P03", "57P01")),
            (SqlDatabaseError, ("42P01", "42501")),
        ):
            for code in codes:
                with self.subTest(code):
                    translated = self.translate(errors.lookup(code)(SECRET))
                    self.assertIs(type(translated), kind)
                    self.assertEqual(translated.code, code)
                    # the text of the server may show a value: in the cause alone
                    self.assertNotIn(SECRET, repr(translated))

    def test_an_error_with_no_sqlstate_is_told_by_its_class(self) -> None:
        for error, kind in (
            (psycopg.OperationalError("the connection is lost"), SqlTransientError),
            (psycopg.ProgrammingError("not bound"), SqlDatabaseError),
            (ValueError("not of the driver"), SqlDatabaseError),
        ):
            with self.subTest(error):
                translated = self.translate(error)
                self.assertIs(type(translated), kind)
                self.assertEqual(translated.code, "")
