from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from src.core.config import OllamaReasoningEffort, read_config

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


def _env_file_paths() -> tuple[str, ...]:
    paths: list[str] = []
    repo_root = Path(__file__).resolve().parent.parent
    # NOTE: Local for Development
    if (repo_root / "pyproject.toml").is_file():
        paths.append(str(repo_root / ".env"))
    return tuple(paths)


class GlobalConfig(BaseSettings):
    LOG_LEVEL: LogLevel = "ERROR"

    # NOTE: Config Defaults
    OLLAMA_MODEL: str
    OLLAMA_HOST: str
    OLLAMA_EMBEDDING_MODEL: str | None = None
    OLLAMA_MODEL_REASONING_EFFORT: OllamaReasoningEffort | None = None
    TAVILY_API_KEY: str | None = None
    GLOBAL_USER_CONTEXT: str | None = None

    model_config = SettingsConfigDict(env_file=_env_file_paths(), extra="ignore")


@lru_cache
def get_config() -> GlobalConfig:
    return GlobalConfig(**read_config().model_dump(exclude_none=True))


config = get_config()
