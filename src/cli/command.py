import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from src.cli.chat.app import start_chat
from src.cli.commands import upgrade as upgrade_mod
from src.cli.commands.ask import ask
from src.core.config import read_config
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="selene",
        description=help_banner(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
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
    parser.add_argument(
        "--info",
        action="store_true",
        help="Show general info and exit",
    )
    subparsers = parser.add_subparsers(dest="command", required=False)
    ask_parser = subparsers.add_parser("ask")
    ask_parser.add_argument("prompt")
    update_parser = subparsers.add_parser("update")
    update_parser.add_argument(
        "--version",
        dest="release_version",
        default=None,
        help="Release to install (e.g. 0.12.0 or v0.12.0); default is latest",
    )
    return parser


def run(argv: Sequence[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.info:
        cli_path = Path(sys.argv[0]).resolve()
        print(f"BINARY_PATH: {cli_path}")
        print(f"CONFIG_DIRECTORY: {get_selene_config_dir()}")
        print()
        print("----CONFIG VALUES-----")
        for key, value in read_config().model_dump().items():
            print(f"{key}: {value}")
    elif args.version:
        print(f"selene version: {get_version()}")
    elif args.command == "ask":
        ask(args.prompt)
    elif args.command == "update":
        code = upgrade_mod.upgrade(version=args.release_version)
        if code != 0:
            raise SystemExit(code)
    elif args.command is None:
        start_chat()
