import subprocess
import sys
from pathlib import Path

import pytest
from thoughtflow import MEMORY

from src.cli.command import (
    build_parser,
    help_banner,
    index_remove_argv,
    run,
)
from src.cli.commands.ask import ask
from src.cli.selene import main
from src.core.config import read_config
from src.core.indexes.registry import get_indexes_registry_path, load_indexes_registry
from src.utils import get_selene_config_dir, get_version, read_json, write_json
from tests.fixtures.command import (
    ASK_COMMAND,
    ASK_PROMPT,
    AVAILABLE_TOOLS_HEADER,
    BINARY_PATH_PREFIX,
    CONFIG_COMMAND,
    CONFIG_DIR_PREFIX,
    CONFIG_SECTION_HEADERS,
    CONFIG_VALUES_HEADER,
    HELP_FLAG,
    HELP_TAGLINE,
    INDEXES_HEADER,
    NO_TOOLS_MESSAGE,
    PATHS_HEADER,
    SELENE_BINARY,
    SELENE_WRAPPER,
    SET_ASSIGNMENT,
    SET_COMMAND,
    SET_GLOBAL_USER_CONTEXT_ASSIGNMENT,
    SET_GLOBAL_USER_CONTEXT_KEY,
    SET_GLOBAL_USER_CONTEXT_VALUE,
    SET_OLLAMA_HOST_ASSIGNMENT,
    SET_OLLAMA_HOST_VALUE,
    UNSET_COMMAND,
    UNSET_KEY,
    UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY,
    USAGE_PREFIX,
    VERSION_FLAG,
    VERSION_PREFIX,
)
from tests.fixtures.config import (
    FILE_CONTENT_SEARCH_DISABLE_KEY,
    FILE_OLLAMA_HOST,
    FILE_OLLAMA_MODEL,
    FILE_OLLAMA_MODEL_REASONING_EFFORT,
    FILE_OLLAMA_MODEL_REASONING_EFFORT_INVALID,
    FILE_OLLAMA_MODEL_REASONING_EFFORT_UPPER,
    FILE_TAVILY_API_KEY,
    KNOWLEDGE_SEARCH_DISABLE_KEY,
    OLLAMA_MODEL_REASONING_EFFORT_ERROR,
    OLLAMA_MODEL_TYPE_ERROR,
    QUERY_FILE_DISABLE_KEY,
    READ_FILE_DISABLE_KEY,
    TOOL_DISABLE_TRUE,
    WEB_SEARCH_DISABLE_KEY,
)
from tests.fixtures.file_content_search import FILE_CONTENT_SEARCH_TOOL_NAME
from tests.fixtures.indexes import (
    INDEX_COMMAND,
    INDEX_DOCS_DIR_NAME,
    INDEX_REMOVE_COMMAND,
    NO_INDEXES_MESSAGE,
    install_leann_build_stubs,
)
from tests.fixtures.llm import STREAM_CHUNKS, STREAMED_TEXT
from tests.fixtures.query_file import QUERY_FILE_TOOL_NAME
from tests.fixtures.read_file import READ_FILE_TOOL_NAME
from tests.fixtures.tools import KNOWLEDGE_SEARCH_NAME, TAVILY_API_KEY, WEB_SEARCH_NAME


def _stub_config_tools(
    monkeypatch: pytest.MonkeyPatch,
    *,
    tavily_key: str | None = None,
    embedding_model: str | None = None,
    rg: str | None = None,
    duckdb: str | None = None,
) -> None:
    def _which(name: str) -> str | None:
        found: str | None = None
        if name == "rg":
            found = rg
        elif name == "duckdb":
            found = duckdb
        return found

    monkeypatch.setattr("src.core.tools.web_search.config.TAVILY_API_KEY", tavily_key)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL",
        embedding_model,
    )
    monkeypatch.setattr("src.core.tools.file_content_search.shutil.which", _which)
    monkeypatch.setattr("src.core.tools.read_file.shutil.which", _which)
    monkeypatch.setattr("src.core.tools.query_file.shutil.which", _which)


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
    refreshed: list[bool] = []
    monkeypatch.setattr(
        "src.cli.command.refresh_indexes",
        lambda **_kwargs: refreshed.append(True),
    )
    assert run([ASK_COMMAND, ASK_PROMPT]) is None
    assert refreshed == [True]


def test_main_triggers_ask(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_ask_stream(monkeypatch, ())
    monkeypatch.setattr("src.cli.command.refresh_indexes", lambda **_kwargs: None)
    monkeypatch.setattr(sys, "argv", [SELENE_BINARY, ASK_COMMAND, ASK_PROMPT])
    assert main() is None


def test_run_without_command_launches_the_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    launched: list[str] = []
    refreshed: list[bool] = []
    monkeypatch.setattr("src.cli.command.start_chat", lambda: launched.append("chat"))
    monkeypatch.setattr(
        "src.cli.command.refresh_indexes",
        lambda **_kwargs: refreshed.append(True),
    )
    assert run([]) is None
    assert refreshed == [True]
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
    assert "Index a directory" in output
    assert "Set a config value" not in output
    command_block = output.split("available commands:", 1)[1]
    assert command_block.index("config") < command_block.index("update")
    assert command_block.index("update") < command_block.index("ask")
    assert command_block.index("ask") < command_block.index("index")


def test_index_parser_intakes_directory() -> None:
    parser = build_parser()
    args = parser.parse_args([INDEX_COMMAND, INDEX_DOCS_DIR_NAME])
    assert args.command == INDEX_COMMAND
    assert args.directory == INDEX_DOCS_DIR_NAME


def test_index_help_shows_directory_positional(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        run([INDEX_COMMAND, HELP_FLAG])
    assert exited.value.code == 0
    output = capsys.readouterr().out
    assert "directory" in output
    assert "positional arguments:" in output
    assert "{remove}" not in output


def test_index_remove_argv_detects_remove() -> None:
    assert index_remove_argv([INDEX_COMMAND, INDEX_DOCS_DIR_NAME]) is None
    assert index_remove_argv([INDEX_COMMAND, INDEX_REMOVE_COMMAND, INDEX_DOCS_DIR_NAME]) == [
        INDEX_DOCS_DIR_NAME
    ]


def test_run_index_registers_stub_entry(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    assert run([INDEX_COMMAND, str(docs_dir)]) is None
    registry = load_indexes_registry()
    assert INDEX_DOCS_DIR_NAME in registry
    assert registry[INDEX_DOCS_DIR_NAME].docs_dir == str(docs_dir.resolve())
    assert get_indexes_registry_path().is_file()
    assert capsys.readouterr().out.strip() == f"Indexed '{INDEX_DOCS_DIR_NAME}'"


def test_run_index_rejects_same_docs_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    assert run([INDEX_COMMAND, str(docs_dir)]) is None
    with pytest.raises(SystemExit, match="already indexed"):
        run([INDEX_COMMAND, str(docs_dir)])


def test_run_index_appends_number_for_duplicate_basename(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    first_dir = tmp_path / "projects" / INDEX_DOCS_DIR_NAME
    second_dir = tmp_path / "other" / INDEX_DOCS_DIR_NAME
    first_dir.mkdir(parents=True)
    second_dir.mkdir(parents=True)
    assert run([INDEX_COMMAND, str(first_dir)]) is None
    assert run([INDEX_COMMAND, str(second_dir)]) is None
    output = capsys.readouterr().out
    assert f"Indexed '{INDEX_DOCS_DIR_NAME}'" in output
    assert f"Indexed '{INDEX_DOCS_DIR_NAME}-2'" in output
    assert set(load_indexes_registry()) == {
        INDEX_DOCS_DIR_NAME,
        f"{INDEX_DOCS_DIR_NAME}-2",
    }


def test_run_index_rejects_non_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    missing = tmp_path / "missing-docs"
    with pytest.raises(SystemExit, match="Not a directory"):
        run([INDEX_COMMAND, str(missing)])


def test_run_index_remove_deletes_entry(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    assert run([INDEX_COMMAND, str(docs_dir)]) is None
    capsys.readouterr()
    assert run([INDEX_COMMAND, INDEX_REMOVE_COMMAND, INDEX_DOCS_DIR_NAME]) is None
    assert capsys.readouterr().out.strip() == f"Removed '{INDEX_DOCS_DIR_NAME}'"
    assert INDEX_DOCS_DIR_NAME not in load_indexes_registry()


def test_run_index_remove_rejects_unknown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match="not registered"):
        run([INDEX_COMMAND, INDEX_REMOVE_COMMAND, "missing-index"])


def test_config_help_omits_set_metavar(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exited:
        run([CONFIG_COMMAND, HELP_FLAG])
    assert exited.value.code == 0
    output = capsys.readouterr().out
    assert "{set,unset}" not in output
    assert "Set a config value" in output
    assert "Unset a config value" in output


def test_set_parser_intakes_assignment() -> None:
    parser = build_parser()
    args = parser.parse_args([CONFIG_COMMAND, SET_COMMAND, SET_ASSIGNMENT])
    assert args.command == CONFIG_COMMAND
    assert args.config_command == SET_COMMAND
    assert args.assignment == [SET_ASSIGNMENT]


def test_set_parser_intakes_multiple_assignments() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            CONFIG_COMMAND,
            SET_COMMAND,
            SET_GLOBAL_USER_CONTEXT_ASSIGNMENT,
            SET_OLLAMA_HOST_ASSIGNMENT,
        ]
    )
    assert args.assignment == [
        SET_GLOBAL_USER_CONTEXT_ASSIGNMENT,
        SET_OLLAMA_HOST_ASSIGNMENT,
    ]


def test_unset_parser_intakes_key() -> None:
    parser = build_parser()
    args = parser.parse_args([CONFIG_COMMAND, UNSET_COMMAND, UNSET_KEY])
    assert args.command == CONFIG_COMMAND
    assert args.config_command == UNSET_COMMAND
    assert args.key == [UNSET_KEY]


def test_unset_parser_intakes_multiple_keys() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [CONFIG_COMMAND, UNSET_COMMAND, SET_GLOBAL_USER_CONTEXT_KEY, UNSET_KEY]
    )
    assert args.key == [SET_GLOBAL_USER_CONTEXT_KEY, UNSET_KEY]


def test_run_set_writes_config(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert run([CONFIG_COMMAND, SET_COMMAND, f"TAVILY_API_KEY={FILE_TAVILY_API_KEY}"]) is None
    stored = read_config()
    assert stored.TAVILY_API_KEY == FILE_TAVILY_API_KEY
    assert f"Set TAVILY_API_KEY={FILE_TAVILY_API_KEY}" in capsys.readouterr().out


def test_run_set_writes_multiple_config_values(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert (
        run(
            [
                CONFIG_COMMAND,
                SET_COMMAND,
                SET_GLOBAL_USER_CONTEXT_ASSIGNMENT,
                SET_OLLAMA_HOST_ASSIGNMENT,
            ]
        )
        is None
    )
    stored = read_config()
    output = capsys.readouterr().out
    assert stored.GLOBAL_USER_CONTEXT == SET_GLOBAL_USER_CONTEXT_VALUE
    assert stored.OLLAMA_HOST == SET_OLLAMA_HOST_VALUE
    assert f"Set {SET_GLOBAL_USER_CONTEXT_ASSIGNMENT}" in output
    assert f"Set {SET_OLLAMA_HOST_ASSIGNMENT}" in output


def test_run_unset_removes_config_value(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert run([CONFIG_COMMAND, SET_COMMAND, f"TAVILY_API_KEY={FILE_TAVILY_API_KEY}"]) is None
    capsys.readouterr()
    assert run([CONFIG_COMMAND, UNSET_COMMAND, UNSET_KEY]) is None
    stored = read_config()
    file_data = read_json(get_selene_config_dir() / "config.json")
    assert stored.TAVILY_API_KEY is None
    assert isinstance(file_data, dict)
    assert UNSET_KEY not in file_data
    assert f"Unset {UNSET_KEY}" in capsys.readouterr().out


def test_run_unset_removes_multiple_config_values(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert (
        run(
            [
                CONFIG_COMMAND,
                SET_COMMAND,
                SET_GLOBAL_USER_CONTEXT_ASSIGNMENT,
                f"{UNSET_KEY}={FILE_TAVILY_API_KEY}",
            ]
        )
        is None
    )
    capsys.readouterr()
    assert run([CONFIG_COMMAND, UNSET_COMMAND, SET_GLOBAL_USER_CONTEXT_KEY, UNSET_KEY]) is None
    stored = read_config()
    file_data = read_json(get_selene_config_dir() / "config.json")
    output = capsys.readouterr().out
    assert stored.GLOBAL_USER_CONTEXT is None
    assert stored.TAVILY_API_KEY is None
    assert isinstance(file_data, dict)
    assert SET_GLOBAL_USER_CONTEXT_KEY not in file_data
    assert UNSET_KEY not in file_data
    assert f"Unset {SET_GLOBAL_USER_CONTEXT_KEY}" in output
    assert f"Unset {UNSET_KEY}" in output


def test_run_unset_ollama_model_reasoning_effort_leaves_none(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert (
        run(
            [
                CONFIG_COMMAND,
                SET_COMMAND,
                f"{UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY}={FILE_OLLAMA_MODEL_REASONING_EFFORT}",
            ]
        )
        is None
    )
    capsys.readouterr()
    assert run([CONFIG_COMMAND, UNSET_COMMAND, UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY]) is None
    stored = read_config()
    file_data = read_json(get_selene_config_dir() / "config.json")
    assert stored.OLLAMA_MODEL_REASONING_EFFORT is None
    assert isinstance(file_data, dict)
    assert UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY not in file_data
    assert f"Unset {UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY}" in capsys.readouterr().out


def test_run_set_lowers_ollama_model_reasoning_effort(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert (
        run(
            [
                CONFIG_COMMAND,
                SET_COMMAND,
                f"{UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY}={FILE_OLLAMA_MODEL_REASONING_EFFORT_UPPER}",
            ]
        )
        is None
    )
    stored = read_config()
    assert stored.OLLAMA_MODEL_REASONING_EFFORT == FILE_OLLAMA_MODEL_REASONING_EFFORT
    assert (
        f"Set {UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY}={FILE_OLLAMA_MODEL_REASONING_EFFORT_UPPER}"
        in capsys.readouterr().out
    )


def test_run_set_rejects_invalid_ollama_model_reasoning_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match=OLLAMA_MODEL_REASONING_EFFORT_ERROR):
        run(
            [
                CONFIG_COMMAND,
                SET_COMMAND,
                f"{UNSET_OLLAMA_MODEL_REASONING_EFFORT_KEY}={FILE_OLLAMA_MODEL_REASONING_EFFORT_INVALID}",
            ]
        )


def test_run_set_rejects_invalid_required_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match=OLLAMA_MODEL_TYPE_ERROR):
        run([CONFIG_COMMAND, SET_COMMAND, "OLLAMA_MODEL="])


def test_run_set_rejects_invalid_assignment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match="Expected KEY=VALUE"):
        run([CONFIG_COMMAND, SET_COMMAND, "TAVILY_API_KEY"])


def test_run_unset_rejects_unknown_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match="Unknown config key"):
        run([CONFIG_COMMAND, UNSET_COMMAND, "LOG_LEVEL"])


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


def test_run_config_command_prints_config(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    write_json(
        get_selene_config_dir() / "config.json",
        {"OLLAMA_MODEL": FILE_OLLAMA_MODEL, "OLLAMA_HOST": FILE_OLLAMA_HOST},
    )
    _stub_config_tools(monkeypatch)
    assert run([CONFIG_COMMAND]) is None
    output = capsys.readouterr().out
    header_lengths = {len(header) for header in CONFIG_SECTION_HEADERS}
    assert header_lengths == {26}
    assert output.startswith(f"{PATHS_HEADER}\n")
    assert BINARY_PATH_PREFIX in output
    assert CONFIG_DIR_PREFIX in output
    assert str(tmp_path / ".config" / "selene") in output
    assert f"\n\n{CONFIG_VALUES_HEADER}\n" in output
    assert output.index(PATHS_HEADER) < output.index(CONFIG_VALUES_HEADER)
    assert output.index(CONFIG_DIR_PREFIX) < output.index(CONFIG_VALUES_HEADER)
    assert output.index(CONFIG_VALUES_HEADER) < output.index("OLLAMA_MODEL:")
    assert output.index("OLLAMA_MODEL:") < output.index("OLLAMA_MODEL_REASONING_EFFORT:")
    assert output.index("OLLAMA_MODEL_REASONING_EFFORT:") < output.index("OLLAMA_HOST:")
    assert f"OLLAMA_MODEL: {FILE_OLLAMA_MODEL}" in output
    assert f"OLLAMA_HOST: {FILE_OLLAMA_HOST}" in output
    assert "LOG_LEVEL" not in output
    assert WEB_SEARCH_DISABLE_KEY not in output
    assert KNOWLEDGE_SEARCH_DISABLE_KEY not in output
    assert FILE_CONTENT_SEARCH_DISABLE_KEY not in output
    assert READ_FILE_DISABLE_KEY not in output
    assert QUERY_FILE_DISABLE_KEY not in output
    assert f"\n\n{AVAILABLE_TOOLS_HEADER}\n" in output
    assert output.index(CONFIG_VALUES_HEADER) < output.index(AVAILABLE_TOOLS_HEADER)
    assert NO_TOOLS_MESSAGE in output
    assert f"\n\n{INDEXES_HEADER}\n" in output
    assert output.index(AVAILABLE_TOOLS_HEADER) < output.index(INDEXES_HEADER)
    assert NO_INDEXES_MESSAGE in output


def test_run_config_lists_registered_indexes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    assert run([INDEX_COMMAND, str(docs_dir)]) is None
    capsys.readouterr()
    _stub_config_tools(monkeypatch)
    assert run([CONFIG_COMMAND]) is None
    output = capsys.readouterr().out
    assert f"\n\n{INDEXES_HEADER}\n" in output
    assert output.index(AVAILABLE_TOOLS_HEADER) < output.index(INDEXES_HEADER)
    assert f"{INDEX_DOCS_DIR_NAME}  {docs_dir.resolve()}" in output
    assert NO_INDEXES_MESSAGE not in output


def test_run_config_lists_available_tools(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _stub_config_tools(
        monkeypatch,
        tavily_key=TAVILY_API_KEY,
        rg="/usr/bin/rg",
        duckdb="/usr/bin/duckdb",
    )
    assert run([CONFIG_COMMAND]) is None
    output = capsys.readouterr().out
    tools_section = output.split(AVAILABLE_TOOLS_HEADER, 1)[1].split(INDEXES_HEADER, 1)[0]
    assert WEB_SEARCH_NAME in tools_section
    assert FILE_CONTENT_SEARCH_TOOL_NAME in tools_section
    assert READ_FILE_TOOL_NAME in tools_section
    assert QUERY_FILE_TOOL_NAME in tools_section
    assert KNOWLEDGE_SEARCH_NAME not in tools_section
    assert NO_TOOLS_MESSAGE not in tools_section
    assert tools_section.index(WEB_SEARCH_NAME) < tools_section.index(FILE_CONTENT_SEARCH_TOOL_NAME)
    assert tools_section.index(FILE_CONTENT_SEARCH_TOOL_NAME) < tools_section.index(
        READ_FILE_TOOL_NAME
    )
    assert tools_section.index(READ_FILE_TOOL_NAME) < tools_section.index(QUERY_FILE_TOOL_NAME)
    assert f"{WEB_SEARCH_DISABLE_KEY}: False" in output
    assert f"{FILE_CONTENT_SEARCH_DISABLE_KEY}: False" in output
    assert f"{READ_FILE_DISABLE_KEY}: False" in output
    assert f"{QUERY_FILE_DISABLE_KEY}: False" in output
    assert KNOWLEDGE_SEARCH_DISABLE_KEY not in output


def test_run_config_hides_disabled_available_tool(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _stub_config_tools(monkeypatch, tavily_key=TAVILY_API_KEY)
    assert (
        run([CONFIG_COMMAND, SET_COMMAND, f"{WEB_SEARCH_DISABLE_KEY}={TOOL_DISABLE_TRUE}"]) is None
    )
    capsys.readouterr()
    assert run([CONFIG_COMMAND]) is None
    output = capsys.readouterr().out
    tools_section = output.split(AVAILABLE_TOOLS_HEADER, 1)[1].split(INDEXES_HEADER, 1)[0]
    assert f"{WEB_SEARCH_DISABLE_KEY}: True" in output
    assert WEB_SEARCH_NAME not in tools_section
    assert NO_TOOLS_MESSAGE in tools_section


def test_run_config_omits_tool_after_requirement_is_gone(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _stub_config_tools(monkeypatch, tavily_key=TAVILY_API_KEY)
    assert run([CONFIG_COMMAND]) is None
    first = capsys.readouterr().out
    assert WEB_SEARCH_NAME in first
    _stub_config_tools(monkeypatch, tavily_key=None)
    assert run([CONFIG_COMMAND]) is None
    second = capsys.readouterr().out
    assert WEB_SEARCH_NAME not in second
    assert NO_TOOLS_MESSAGE in second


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


def test_selene_binary_config_command_prints_config() -> None:
    binary = SELENE_WRAPPER
    result = subprocess.run(
        [str(binary), CONFIG_COMMAND],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert BINARY_PATH_PREFIX in result.stdout
    assert CONFIG_DIR_PREFIX in result.stdout
    assert result.stdout.startswith(f"{PATHS_HEADER}\n")
    assert f"\n\n{CONFIG_VALUES_HEADER}\n" in result.stdout
    assert f"\n\n{AVAILABLE_TOOLS_HEADER}\n" in result.stdout
    assert f"\n\n{INDEXES_HEADER}\n" in result.stdout
    assert result.stdout.index(CONFIG_VALUES_HEADER) < result.stdout.index("OLLAMA_MODEL:")
    assert result.stdout.index(AVAILABLE_TOOLS_HEADER) < result.stdout.index(INDEXES_HEADER)
    assert "OLLAMA_MODEL:" in result.stdout
    assert "OLLAMA_HOST:" in result.stdout
    assert "LOG_LEVEL" not in result.stdout
