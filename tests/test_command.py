import subprocess
import sys
from pathlib import Path

import pytest

from src.cli.command import build_parser, help_banner, run
from src.cli.commands.ask import ask
from src.cli.selene import main
from src.utils import get_version
from tests.fixtures.command import (
    ASK_COMMAND,
    ASK_PROMPT,
    BINARY_PATH_PREFIX,
    CONFIG_DIR_PREFIX,
    HELP_FLAG,
    HELP_TAGLINE,
    INFO_FLAG,
    SELENE_BINARY,
    USAGE_PREFIX,
    VERSION_FLAG,
    VERSION_PREFIX,
)


def test_ask_parser_intakes_prompt_string() -> None:
    parser = build_parser()
    args = parser.parse_args([ASK_COMMAND, ASK_PROMPT])
    assert args.command == ASK_COMMAND
    assert args.prompt == ASK_PROMPT


def test_ask_is_blank() -> None:
    assert ask(ASK_PROMPT) is None


def test_run_ask_accepts_prompt() -> None:
    assert run([ASK_COMMAND, ASK_PROMPT]) is None


def test_main_triggers_ask(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", [SELENE_BINARY, ASK_COMMAND, ASK_PROMPT])
    assert main() is None


def test_selene_binary_runs_ask() -> None:
    binary = Path(sys.executable).parent / SELENE_BINARY
    result = subprocess.run(
        [str(binary), ASK_COMMAND, ASK_PROMPT],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0


def test_run_without_command_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert run([]) is None
    output = capsys.readouterr().out
    assert USAGE_PREFIX in output
    assert help_banner() in output
    assert HELP_TAGLINE in output
    assert output.index(help_banner().splitlines()[0]) < output.index(HELP_TAGLINE)


def test_run_help_flag_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        run([HELP_FLAG])
    assert exited.value.code == 0
    output = capsys.readouterr().out
    assert USAGE_PREFIX in output
    assert help_banner() in output
    assert HELP_TAGLINE in output


def test_selene_binary_without_args_prints_help() -> None:
    binary = Path(sys.executable).parent / SELENE_BINARY
    result = subprocess.run(
        [str(binary)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert USAGE_PREFIX in result.stdout
    assert help_banner() in result.stdout


def test_selene_binary_help_flag_prints_help() -> None:
    binary = Path(sys.executable).parent / SELENE_BINARY
    result = subprocess.run(
        [str(binary), HELP_FLAG],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert USAGE_PREFIX in result.stdout
    assert help_banner() in result.stdout


def test_run_version_flag_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert run([VERSION_FLAG]) is None
    output = capsys.readouterr().out
    assert VERSION_PREFIX in output
    assert get_version() in output


def test_run_info_flag_prints_config(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert run([INFO_FLAG]) is None
    output = capsys.readouterr().out
    assert BINARY_PATH_PREFIX in output
    assert CONFIG_DIR_PREFIX in output
    assert str(tmp_path / ".config" / "selene") in output


def test_selene_binary_version_flag_prints_version() -> None:
    binary = Path(sys.executable).parent / SELENE_BINARY
    result = subprocess.run(
        [str(binary), VERSION_FLAG],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert VERSION_PREFIX in result.stdout
    assert get_version() in result.stdout


def test_selene_binary_info_flag_prints_config() -> None:
    binary = Path(sys.executable).parent / SELENE_BINARY
    result = subprocess.run(
        [str(binary), INFO_FLAG],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert BINARY_PATH_PREFIX in result.stdout
    assert CONFIG_DIR_PREFIX in result.stdout
