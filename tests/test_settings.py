import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.core.config import Config
from src.settings import GlobalConfig, _env_file_paths, get_config
from tests.fixtures.settings import (
    DEFAULT_LOG_LEVEL,
    DEFAULT_OLLAMA_HOST,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
    ENV_LOG_LEVEL,
    FILE_LOG_LEVEL,
    IGNORED_ENV_STATE,
)


def test_get_config_defaults_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_EMBEDDING_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL_REASONING_EFFORT", raising=False)
    monkeypatch.delenv("ENV_STATE", raising=False)
    with pytest.raises(ValidationError):
        GlobalConfig(_env_file=None)
    result = GlobalConfig(_env_file=None, **Config().model_dump())
    assert isinstance(result, GlobalConfig)
    assert result.LOG_LEVEL == DEFAULT_LOG_LEVEL
    assert result.OLLAMA_MODEL == DEFAULT_OLLAMA_MODEL
    assert result.OLLAMA_HOST == DEFAULT_OLLAMA_HOST
    assert result.OLLAMA_EMBEDDING_MODEL is None
    assert result.OLLAMA_MODEL_REASONING_EFFORT is DEFAULT_OLLAMA_MODEL_REASONING_EFFORT


def test_get_config_reads_log_level_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", ENV_LOG_LEVEL)
    get_config.cache_clear()
    result = get_config()
    assert result.LOG_LEVEL == ENV_LOG_LEVEL


def test_global_config_ignores_unknown_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV_STATE", IGNORED_ENV_STATE)
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    result = GlobalConfig(_env_file=None, **Config().model_dump())
    assert result.LOG_LEVEL == DEFAULT_LOG_LEVEL


def test_global_config_loads_log_level_from_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(f"LOG_LEVEL={FILE_LOG_LEVEL}\nENV_STATE={IGNORED_ENV_STATE}\n")
    result = GlobalConfig(_env_file=env_file, **Config().model_dump())
    assert result.LOG_LEVEL == FILE_LOG_LEVEL


def test_env_file_paths_include_repo_only() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    result = _env_file_paths()
    assert result == (str(repo_root / ".env"),)


def test_config_imports_without_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    expected = GlobalConfig(**Config().model_dump()).LOG_LEVEL
    env = os.environ.copy()
    env.pop("ENV_STATE", None)
    env.pop("LOG_LEVEL", None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    result = subprocess.run(
        [sys.executable, "-c", "from src.settings import config; print(config.LOG_LEVEL)"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == expected
