from pathlib import Path

import pytest

from src.core.config import read_config, set_config_value, unset_config_value
from src.settings import get_config
from src.utils import get_selene_config_dir, read_json, write_json
from tests.fixtures.config import (
    ENV_TAVILY_API_KEY,
    FILE_CONFIG_EMPTY_VALUE,
    FILE_OLLAMA_MODEL,
    FILE_OLLAMA_MODEL_REASONING_EFFORT,
    FILE_OLLAMA_MODEL_REASONING_EFFORT_INVALID,
    FILE_OLLAMA_MODEL_REASONING_EFFORT_UPPER,
    FILE_TAVILY_API_KEY,
    OLLAMA_MODEL_REASONING_EFFORT_ERROR,
    OLLAMA_MODEL_TYPE_ERROR,
    TOOL_DISABLE_FALSE,
    TOOL_DISABLE_INVALID,
    TOOL_DISABLE_TRUE,
    WEB_SEARCH_DISABLE_KEY,
    WEB_SEARCH_DISABLE_TYPE_ERROR,
)
from tests.fixtures.settings import (
    DEFAULT_OLLAMA_EMBEDDING_MODEL,
    DEFAULT_OLLAMA_HOST,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
    ENV_LOG_LEVEL,
    FILE_LOG_LEVEL,
)


def test_read_config_writes_defaults_when_file_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = read_config()
    stored = read_json(get_selene_config_dir() / "config.json")
    assert result.OLLAMA_MODEL == DEFAULT_OLLAMA_MODEL
    assert result.OLLAMA_HOST == DEFAULT_OLLAMA_HOST
    assert result.OLLAMA_EMBEDDING_MODEL is None
    assert result.TAVILY_API_KEY is None
    assert result.GLOBAL_USER_CONTEXT is None
    assert result.OLLAMA_MODEL_REASONING_EFFORT is DEFAULT_OLLAMA_MODEL_REASONING_EFFORT
    assert stored == {
        "OLLAMA_MODEL": DEFAULT_OLLAMA_MODEL,
        "OLLAMA_MODEL_REASONING_EFFORT": DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
        "OLLAMA_HOST": DEFAULT_OLLAMA_HOST,
        "OLLAMA_EMBEDDING_MODEL": None,
        "TAVILY_API_KEY": None,
        "GLOBAL_USER_CONTEXT": None,
        "TOOL_WEB_SEARCH_DISABLE": False,
        "TOOL_KNOWLEDGE_SEARCH_DISABLE": False,
        "TOOL_FILE_CONTENT_SEARCH_DISABLE": False,
        "TOOL_READ_FILE_DISABLE": False,
        "TOOL_QUERY_FILE_DISABLE": False,
    }
    assert isinstance(stored, dict)
    assert list(stored)[:2] == ["OLLAMA_MODEL", "OLLAMA_MODEL_REASONING_EFFORT"]


def test_read_config_loads_model_and_drops_log_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    write_json(
        get_selene_config_dir() / "config.json",
        {"OLLAMA_MODEL": FILE_OLLAMA_MODEL, "LOG_LEVEL": FILE_LOG_LEVEL},
    )
    result = read_config()
    assert result.OLLAMA_MODEL == FILE_OLLAMA_MODEL
    assert result.OLLAMA_HOST == DEFAULT_OLLAMA_HOST
    assert result.OLLAMA_MODEL_REASONING_EFFORT is DEFAULT_OLLAMA_MODEL_REASONING_EFFORT
    assert "LOG_LEVEL" not in result.__class__.model_fields


def test_get_config_uses_file_for_model_and_env_for_log_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("LOG_LEVEL", ENV_LOG_LEVEL)
    monkeypatch.setenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    write_json(
        get_selene_config_dir() / "config.json",
        {"OLLAMA_MODEL": FILE_OLLAMA_MODEL, "LOG_LEVEL": FILE_LOG_LEVEL},
    )
    get_config.cache_clear()
    stored = read_config()
    result = get_config()
    get_config.cache_clear()
    stored_fields = stored.__class__.model_fields
    assert set(stored_fields).issubset(result.__class__.model_fields)
    assert all(
        getattr(result, name) == getattr(stored, name)
        for name in stored_fields
        if getattr(stored, name) is not None
    )
    assert result.LOG_LEVEL == ENV_LOG_LEVEL
    assert "LOG_LEVEL" not in stored.__class__.model_fields


def test_get_config_picks_up_tavily_key_from_config_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    write_json(
        get_selene_config_dir() / "config.json",
        {
            "OLLAMA_MODEL": FILE_OLLAMA_MODEL,
            "OLLAMA_HOST": DEFAULT_OLLAMA_HOST,
            "TAVILY_API_KEY": FILE_TAVILY_API_KEY,
        },
    )
    get_config.cache_clear()
    stored = read_config()
    result = get_config()
    get_config.cache_clear()
    assert stored.TAVILY_API_KEY == FILE_TAVILY_API_KEY
    assert result.TAVILY_API_KEY == FILE_TAVILY_API_KEY


def test_get_config_uses_env_tavily_key_when_config_json_is_null(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("TAVILY_API_KEY", ENV_TAVILY_API_KEY)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    write_json(
        get_selene_config_dir() / "config.json",
        {
            "OLLAMA_MODEL": FILE_OLLAMA_MODEL,
            "OLLAMA_HOST": DEFAULT_OLLAMA_HOST,
            "TAVILY_API_KEY": None,
        },
    )
    get_config.cache_clear()
    stored = read_config()
    result = get_config()
    get_config.cache_clear()
    assert stored.TAVILY_API_KEY is None
    assert result.TAVILY_API_KEY == ENV_TAVILY_API_KEY


def test_set_config_value_writes_known_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = set_config_value("TAVILY_API_KEY", FILE_TAVILY_API_KEY)
    stored = read_config()
    assert result.TAVILY_API_KEY == FILE_TAVILY_API_KEY
    assert stored.TAVILY_API_KEY == FILE_TAVILY_API_KEY


def test_set_config_value_writes_ollama_model_reasoning_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = set_config_value("OLLAMA_MODEL_REASONING_EFFORT", FILE_OLLAMA_MODEL_REASONING_EFFORT)
    stored = read_config()
    assert result.OLLAMA_MODEL_REASONING_EFFORT == FILE_OLLAMA_MODEL_REASONING_EFFORT
    assert stored.OLLAMA_MODEL_REASONING_EFFORT == FILE_OLLAMA_MODEL_REASONING_EFFORT


def test_set_config_value_lowers_ollama_model_reasoning_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = set_config_value(
        "OLLAMA_MODEL_REASONING_EFFORT", FILE_OLLAMA_MODEL_REASONING_EFFORT_UPPER
    )
    stored = read_json(get_selene_config_dir() / "config.json")
    assert result.OLLAMA_MODEL_REASONING_EFFORT == FILE_OLLAMA_MODEL_REASONING_EFFORT
    assert isinstance(stored, dict)
    assert stored["OLLAMA_MODEL_REASONING_EFFORT"] == FILE_OLLAMA_MODEL_REASONING_EFFORT


def test_read_config_lowers_ollama_model_reasoning_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    write_json(
        get_selene_config_dir() / "config.json",
        {
            "OLLAMA_MODEL": FILE_OLLAMA_MODEL,
            "OLLAMA_HOST": DEFAULT_OLLAMA_HOST,
            "OLLAMA_MODEL_REASONING_EFFORT": FILE_OLLAMA_MODEL_REASONING_EFFORT_UPPER,
        },
    )
    result = read_config()
    assert result.OLLAMA_MODEL_REASONING_EFFORT == FILE_OLLAMA_MODEL_REASONING_EFFORT


def test_set_config_value_rejects_invalid_ollama_model_reasoning_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match=OLLAMA_MODEL_REASONING_EFFORT_ERROR):
        set_config_value(
            "OLLAMA_MODEL_REASONING_EFFORT", FILE_OLLAMA_MODEL_REASONING_EFFORT_INVALID
        )


def test_set_config_value_rejects_invalid_required_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match=OLLAMA_MODEL_TYPE_ERROR):
        set_config_value("OLLAMA_MODEL", FILE_CONFIG_EMPTY_VALUE)


def test_unset_config_value_rejects_required_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match=OLLAMA_MODEL_TYPE_ERROR):
        unset_config_value("OLLAMA_MODEL")


def test_set_config_value_rejects_unknown_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match="Unknown config key"):
        set_config_value("LOG_LEVEL", "DEBUG")


def test_set_config_value_clears_optional_with_empty_string(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    set_config_value("TAVILY_API_KEY", FILE_TAVILY_API_KEY)
    result = set_config_value("TAVILY_API_KEY", "")
    assert result.TAVILY_API_KEY is None


def test_unset_config_value_removes_key_from_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    set_config_value("TAVILY_API_KEY", FILE_TAVILY_API_KEY)
    result = unset_config_value("TAVILY_API_KEY")
    stored = read_json(get_selene_config_dir() / "config.json")
    assert result.TAVILY_API_KEY is None
    assert isinstance(stored, dict)
    assert "TAVILY_API_KEY" not in stored


def test_unset_ollama_model_reasoning_effort_leaves_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    set_config_value("OLLAMA_MODEL_REASONING_EFFORT", FILE_OLLAMA_MODEL_REASONING_EFFORT)
    result = unset_config_value("OLLAMA_MODEL_REASONING_EFFORT")
    stored = read_json(get_selene_config_dir() / "config.json")
    get_config.cache_clear()
    loaded = get_config()
    get_config.cache_clear()
    assert result.OLLAMA_MODEL_REASONING_EFFORT is None
    assert isinstance(stored, dict)
    assert "OLLAMA_MODEL_REASONING_EFFORT" not in stored
    assert loaded.OLLAMA_MODEL_REASONING_EFFORT is None


def test_unset_config_value_rejects_unknown_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match="Unknown config key"):
        unset_config_value("LOG_LEVEL")


def test_set_config_value_writes_web_search_disable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = set_config_value(WEB_SEARCH_DISABLE_KEY, TOOL_DISABLE_TRUE)
    stored = read_config()
    assert result.TOOL_WEB_SEARCH_DISABLE is True
    assert stored.TOOL_WEB_SEARCH_DISABLE is True


def test_set_config_value_rejects_invalid_web_search_disable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(ValueError, match=WEB_SEARCH_DISABLE_TYPE_ERROR):
        set_config_value(WEB_SEARCH_DISABLE_KEY, TOOL_DISABLE_INVALID)


def test_unset_web_search_disable_restores_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    set_config_value(WEB_SEARCH_DISABLE_KEY, TOOL_DISABLE_TRUE)
    result = unset_config_value(WEB_SEARCH_DISABLE_KEY)
    stored = read_json(get_selene_config_dir() / "config.json")
    assert result.TOOL_WEB_SEARCH_DISABLE is False
    assert isinstance(stored, dict)
    assert stored[WEB_SEARCH_DISABLE_KEY] is False
    set_config_value(WEB_SEARCH_DISABLE_KEY, TOOL_DISABLE_FALSE)
    assert read_config().TOOL_WEB_SEARCH_DISABLE is False


def test_require_config_value_rejects_missing_embedding() -> None:
    from src.core.config import require_config_value

    with pytest.raises(ValueError, match="OLLAMA_EMBEDDING_MODEL"):
        require_config_value(None, "OLLAMA_EMBEDDING_MODEL")
    assert (
        require_config_value(DEFAULT_OLLAMA_EMBEDDING_MODEL, "OLLAMA_EMBEDDING_MODEL")
        == DEFAULT_OLLAMA_EMBEDDING_MODEL
    )
