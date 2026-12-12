from src.logging_conf import setup_logging


def main() -> None:
    setup_logging()
    from src.cli.command import run

    run()


if __name__ == "__main__":
    main()
