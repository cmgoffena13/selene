import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from src.cli.chat.app import start_chat
from src.cli.commands import upgrade as upgrade_mod
from src.cli.commands.ask import ask
from src.cli.commands.index_docs import index_docs
from src.cli.commands.remove_index import remove_index
from src.cli.commands.set_config import set_config
from src.cli.commands.unset_config import unset_config
from src.core.config import read_config
from src.core.indexes.builder import refresh_indexes
from src.core.indexes.registry import list_indexes
from src.core.tools.list import TOOL_DISABLE_KEYS, get_available_tool_list, get_tool_list
from src.utils import get_selene_config_dir, get_version

_HELP_BANNER = """\
 ____       _                 
/ ___|  ___| | ___ _ __   ___ 
\\___ \\ / _ \\ |/ _ \\ '_ \\ / _ \\
 ___) |  __/ |  __/ | | |  __/
|____/ \\___|_|\\___|_| |_|\\___|
""".replace("`", "'")


def help_banner() -> str:
    return f"{_HELP_BANNER}\nDeath Dealer, Elder Slayer, Silent Watcher\n"


class HelpFormatter(argparse.RawDescriptionHelpFormatter):
    def _format_action(self, action: argparse.Action) -> str:
        lines = super()._format_action(action).splitlines(keepends=True)
        if isinstance(action, argparse._SubParsersAction) and lines:
            lines = lines[1:]
        return "".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="selene",
        description=help_banner(),
        formatter_class=HelpFormatter,
        add_help=False,
    )
    parser.add_argument(
        "-h",
        "--help",
        action="help",
        default=argparse.SUPPRESS,
        help="Show this help message and exit",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Show the version and exit",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        required=False,
        title="available commands",
    )
    config_parser = subparsers.add_parser(
        "config",
        help="Show config info",
        formatter_class=HelpFormatter,
        usage="%(prog)s [-h]",
    )
    config_subparsers = config_parser.add_subparsers(
        dest="config_command",
        required=False,
        title="available commands",
    )
    set_parser = config_subparsers.add_parser("set", help="Set a config value")
    set_parser.add_argument("assignment", nargs="+", help="Config assignment as KEY=VALUE")
    unset_parser = config_subparsers.add_parser("unset", help="Unset a config value")
    unset_parser.add_argument("key", nargs="+", help="Config key to unset")
    update_parser = subparsers.add_parser("update", help="Update the Selene binary")
    update_parser.add_argument(
        "--version",
        dest="release_version",
        default=None,
        help="Release version to update the binary to (e.g. 0.12.0 or v0.12.0); default is latest",
    )
    ask_parser = subparsers.add_parser("ask", help="Ask Selene a question")
    ask_parser.add_argument("prompt")
    index_parser = subparsers.add_parser(
        "index",
        help="Index a directory",
        formatter_class=HelpFormatter,
        usage="%(prog)s [-h] directory\n       %(prog)s remove [-h] name",
        epilog="available commands:\n  remove    Remove an index",
    )
    index_parser.add_argument("directory", help="Directory to index")
    return parser


def build_index_remove_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="selene index remove",
        formatter_class=HelpFormatter,
        add_help=False,
    )
    parser.add_argument(
        "-h",
        "--help",
        action="help",
        default=argparse.SUPPRESS,
        help="Show this help message and exit",
    )
    parser.add_argument("name", help="Name of the index to remove")
    return parser


def index_remove_argv(argv: Sequence[str]) -> list[str] | None:
    result: list[str] | None = None
    if len(argv) >= 2 and argv[0] == "index" and argv[1] == "remove":
        result = list(argv[2:])
    return result


def run(argv: Sequence[str] | None = None) -> None:
    raw = list(sys.argv[1:] if argv is None else argv)
    remove_argv = index_remove_argv(raw)
    exit_code: int | None = None
    if remove_argv is not None:
        remove_args = build_index_remove_parser().parse_args(remove_argv)
        remove_index(remove_args.name)
    else:
        parser = build_parser()
        args = parser.parse_args(raw)
        if args.version:
            print(f"selene version: {get_version()}")
        elif args.command == "ask":
            refresh_indexes()
            ask(args.prompt)
        elif args.command == "config":
            if args.config_command == "set":
                try:
                    set_config(args.assignment)
                except ValueError as exc:
                    raise SystemExit(str(exc)) from exc
            elif args.config_command == "unset":
                try:
                    unset_config(args.key)
                except ValueError as exc:
                    raise SystemExit(str(exc)) from exc
            else:
                cli_path = Path(sys.argv[0]).resolve()
                print("----PATHS-----------------")
                print(f"BINARY_PATH: {cli_path}")
                print(f"CONFIG_DIRECTORY: {get_selene_config_dir()}")
                print()
                print("----CONFIG VALUES---------")
                available_disable_keys = {
                    TOOL_DISABLE_KEYS[tool.name] for tool in get_available_tool_list()
                }
                disable_keys = set(TOOL_DISABLE_KEYS.values())
                for key, value in read_config().model_dump().items():
                    if key not in disable_keys or key in available_disable_keys:
                        print(f"{key}: {value}")
                print()
                print("----AVAILABLE TOOLS-------")
                tools = get_tool_list()
                if tools:
                    for tool in tools:
                        print(tool.name)
                else:
                    print("No tools available.")
                print()
                print("----KNOWLEDGE INDEXES-----")
                indexes = list_indexes()
                if indexes:
                    for entry in indexes:
                        print(f"{entry.name}  {entry.docs_dir}")
                else:
                    print("No indexes registered.")
        elif args.command == "index":
            index_docs(args.directory)
        elif args.command == "update":
            code = upgrade_mod.upgrade(version=args.release_version)
            if code != 0:
                exit_code = code
        elif args.command is None:
            refresh_indexes()
            start_chat()
    if exit_code is not None:
        raise SystemExit(exit_code)
