"""Click root group for the `cliatas` entry point."""

from __future__ import annotations

import click

from .commands.build import build_cmd
from .commands.cache_clear import cache_clear_cmd
from .commands.deploy import deploy_cmd
from .commands.list import list_cmd
from .commands.new import new_cmd
from .commands.refs_update import refs_update_cmd
from .commands.sqlite_inspect import sqlite_inspect_cmd
from .commands.sqlite_query import sqlite_query_cmd
from .commands.status import status
from .commands.vm_ping import vm_ping


@click.group(help="ATAS indicator build + deploy harness (agent-friendly CLI).")
@click.version_option(package_name="cli-anything-atas")
def cli() -> None:
    pass


cli.add_command(vm_ping)
cli.add_command(status)
cli.add_command(build_cmd)
cli.add_command(deploy_cmd)
cli.add_command(list_cmd)
cli.add_command(new_cmd)
cli.add_command(sqlite_inspect_cmd)
cli.add_command(sqlite_query_cmd)
cli.add_command(cache_clear_cmd)
cli.add_command(refs_update_cmd)


def main() -> None:
    cli(prog_name="cliatas")


if __name__ == "__main__":
    main()
