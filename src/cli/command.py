import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from src.cli.chat.app import start_chat
from src.cli.commands import upgrade as upgrade_mod
from src.cli.commands.ask import ask
from src.cli.commands.index_docs import index_docs
from src.cli.commands.set_config import set_config
from src.core.config import read_config
from src.core.indexes.registry import list_indexes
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
    info_parser = subparsers.add_parser(
        "info",
        help="Show config info",
        formatter_class=HelpFormatter,
        usage="%(prog)s [-h]",
    )
    info_subparsers = info_parser.add_subparsers(
        dest="info_command",
        required=False,
        title="available commands",
    )
    set_parser = info_subparsers.add_parser("set", help="Set a config value")
    set_parser.add_argument("assignment", help="Config assignment as KEY=VALUE")
    update_parser = subparsers.add_parser("update", help="Update the Selene binary")
    update_parser.add_argument(
        "--version",
        dest="release_version",
        default=None,
        help="Release version to update the binary to (e.g. 0.12.0 or v0.12.0); default is latest",
    )
    ask_parser = subparsers.add_parser("ask", help="Ask Selene a question")
    ask_parser.add_argument("prompt")
    index_parser = subparsers.add_parser("index", help="Index a directory")
    index_parser.add_argument("directory", help="Directory path of files to index")
    return parser


def run(argv: Sequence[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    exit_code: int | None = None
    if args.version:
        print(f"selene version: {get_version()}")
    elif args.command == "ask":
        ask(args.prompt)
    elif args.command == "info":
        if args.info_command == "set":
            try:
                set_config(args.assignment)
            except ValueError as exc:
                raise SystemExit(str(exc)) from exc
        else:
            cli_path = Path(sys.argv[0]).resolve()
            print(f"BINARY_PATH: {cli_path}")
            print(f"CONFIG_DIRECTORY: {get_selene_config_dir()}")
            print()
            print("----CONFIG VALUES-----")
            for key, value in read_config().model_dump().items():
                print(f"{key}: {value}")
            print()
            print("----INDEXES-----")
            indexes = list_indexes()
            if indexes:
                for entry in indexes:
                    print(f"  {entry.name}  {entry.docs_dir}")
            else:
                print("No indexes registered.")
    elif args.command == "index":
        index_docs(args.directory)
    elif args.command == "update":
        code = upgrade_mod.upgrade(version=args.release_version)
        if code != 0:
            exit_code = code
    elif args.command is None:
        start_chat()
    if exit_code is not None:
        raise SystemExit(exit_code)
