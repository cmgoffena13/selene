from src.cli.command import run
from src.logging_conf import setup_logging


def main() -> None:
    setup_logging()
    run()


if __name__ == "__main__":
    main()
