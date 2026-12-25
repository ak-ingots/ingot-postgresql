"""A name made by hand, for the tests of what PostgreSQL does with one."""

import typing as t

from ingot_sql.sql.schema import BaseSqlName


class Name(BaseSqlName):
    def __init__(self, name: str) -> None:
        self._name = name

    @t.override
    def get_name(self) -> str:
        return self._name
