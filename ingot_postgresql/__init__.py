"""
ingot-postgresql: PostgreSQL for Ingots applications, the backend of ingot-sql
on psycopg 3. An application inherits from :class:`PostgresqlProject`, or
joins the units of the addon, ``settings`` and ``logging``, with those of its
other addons.
"""

__all__ = ("PostgresqlProject",)

from .project import PostgresqlProject
