"""Runs the addon on its own: ``python -m ingot_postgresql logging info``."""

import sys

from ingots.defaults.cli import CommandRunner
from ingots.defaults.logging import configure_startup_logging

from .project import PostgresqlProject


def main() -> None:
    configure_startup_logging()
    sys.exit(CommandRunner(PostgresqlProject).run())


if __name__ == "__main__":
    main()
