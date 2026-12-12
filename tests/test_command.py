import subprocess
import sys
from pathlib import Path

import pytest
from thoughtflow import MEMORY

from src.cli.command import build_parser, help_banner, run
from src.cli.commands.ask import ask
from src.cli.selene import main
from src.core.config import read_config
from src.utils import get_selene_config_dir, get_version, write_json
from tests.fixtures.command import (
    ASK_COMMAND,
    ASK_PROMPT,
    BINARY_PATH_PREFIX,
    CONFIG_DIR_PREFIX,
    CONFIG_VALUES_HEADER,
    HELP_FLAG,
    HELP_TAGLINE,
    INFO_COMMAND,
    SELENE_BINARY,
    SELENE_WRAPPER,
    SET_ASSIGNMENT,
    SET_COMMAND,
    USAGE_PREFIX,
    VERSION_FLAG,
    VERSION_PREFIX,
)
from tests.fixtures.config import FILE_OLLAMA_HOST, FILE_OLLAMA_MODEL, FILE_TAVILY_API_KEY
from tests.fixtures.llm import STREAM_CHUNKS, STREAMED_TEXT


def _patch_ask_stream(monkeypatch: pytest.MonkeyPatch, chunks: tuple[str, ...]) -> None:
    class FakeSelene:
        def __call__(self, memory: MEMORY) -> MEMORY:
            prompt = memory.last_user_msg(content_only=True)
            assert prompt
            for chunk in chunks:
                print(chunk, end="", flush=True)
            print()
            return memory

    monkeypatch.setattr("src.cli.commands.ask.Selene", FakeSelene)


def test_ask_parser_intakes_prompt_string() -> None:
    parser = build_parser()
    args = parser.parse_args([ASK_COMMAND, ASK_PROMPT])
    assert args.command == ASK_COMMAND
    assert args.prompt == ASK_PROMPT


def test_ask_streams_response_chunks(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_ask_stream(monkeypatch, STREAM_CHUNKS)
    assert ask(ASK_PROMPT) is None
    assert capsys.readouterr().out == STREAMED_TEXT


def test_run_ask_accepts_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_ask_stream(monkeypatch, ())
    assert run([ASK_COMMAND, ASK_PROMPT]) is None


def test_main_triggers_ask(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_ask_stream(monkeypatch, ())
    monkeypatch.setattr(sys, "argv", [SELENE_BINARY, ASK_COMMAND, ASK_PROMPT])
    assert main() is None


def test_run_without_command_launches_the_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    launched: list[str] = []
    monkeypatch.setattr("src.cli.command.start_chat", lambda: launched.append("chat"))
    assert run([]) is None
    assert launched == ["chat"]


def test_run_help_flag_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        run([HELP_FLAG])
    assert exited.value.code == 0
    output = capsys.readouterr().out
    assert USAGE_PREFIX in output
    assert help_banner() in output
    assert HELP_TAGLINE in output
    assert "available commands:" in output
    assert "available commands:\n  {ask,update}" not in output
    assert "Ask Selene a question" in output
    assert "Update the Selene binary" in output
    assert "Show config info" in output
    assert "Set a config value" not in output


def test_info_help_omits_set_metavar(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        run([INFO_COMMAND, HELP_FLAG])
    assert exited.value.code == 0
    output = capsys.readouterr().out
    assert "{set}" not in output
    assert "Set a config value" in output


def test_set_parser_intakes_assignment() -> None:
    parser = build_parser()
    args = parser.parse_args([INFO_COMMAND, SET_COMMAND, SET_ASSIGNMENT])
    assert args.command == INFO_COMMAND
    assert args.info_command == SET_COMMAND
    assert args.assignment == SET_ASSIGNMENT


def test_run_set_writes_config(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert run([INFO_COMMAND, SET_COMMAND, f"TAVILY_API_KEY={FILE_TAVILY_API_KEY}"]) is None
    stored = read_config()
    assert stored.TAVILY_API_KEY == FILE_TAVILY_API_KEY
    assert f"Set TAVILY_API_KEY={FILE_TAVILY_API_KEY}" in capsys.readouterr().out


def test_run_set_rejects_invalid_assignment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match="Expected KEY=VALUE"):
        run([INFO_COMMAND, SET_COMMAND, "TAVILY_API_KEY"])


def test_selene_binary_help_flag_prints_help() -> None:
    binary = SELENE_WRAPPER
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


def test_run_info_command_prints_config(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    write_json(
        get_selene_config_dir() / "config.json",
        {"OLLAMA_MODEL": FILE_OLLAMA_MODEL, "OLLAMA_HOST": FILE_OLLAMA_HOST},
    )
    assert run([INFO_COMMAND]) is None
    output = capsys.readouterr().out
    assert BINARY_PATH_PREFIX in output
    assert CONFIG_DIR_PREFIX in output
    assert str(tmp_path / ".config" / "selene") in output
    assert f"\n\n{CONFIG_VALUES_HEADER}\n" in output
    assert output.index(CONFIG_DIR_PREFIX) < output.index(CONFIG_VALUES_HEADER)
    assert output.index(CONFIG_VALUES_HEADER) < output.index("OLLAMA_MODEL:")
    assert f"OLLAMA_MODEL: {FILE_OLLAMA_MODEL}" in output
    assert f"OLLAMA_HOST: {FILE_OLLAMA_HOST}" in output
    assert "LOG_LEVEL" not in output


def test_selene_binary_version_flag_prints_version() -> None:
    binary = SELENE_WRAPPER
    result = subprocess.run(
        [str(binary), VERSION_FLAG],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert VERSION_PREFIX in result.stdout
    assert get_version() in result.stdout


def test_selene_binary_info_command_prints_config() -> None:
    binary = SELENE_WRAPPER
    result = subprocess.run(
        [str(binary), INFO_COMMAND],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert BINARY_PATH_PREFIX in result.stdout
    assert CONFIG_DIR_PREFIX in result.stdout
    assert f"\n\n{CONFIG_VALUES_HEADER}\n" in result.stdout
    assert result.stdout.index(CONFIG_VALUES_HEADER) < result.stdout.index("OLLAMA_MODEL:")
    assert "OLLAMA_MODEL:" in result.stdout
    assert "OLLAMA_HOST:" in result.stdout
    assert "LOG_LEVEL" not in result.stdout
