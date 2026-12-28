from typing import Literal

from pydantic import BaseModel, ConfigDict

from src.utils import get_selene_config_dir, read_json, write_json

OllamaReasoningEffort = Literal["low", "medium", "high", "none"]


class Config(BaseModel):
    OLLAMA_MODEL: str = "gemma4:12b"
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_EMBEDDING_MODEL: str | None = None
    OLLAMA_MODEL_REASONING_EFFORT: OllamaReasoningEffort | None = None
    TAVILY_API_KEY: str | None = None
    GLOBAL_USER_CONTEXT: str | None = None

    model_config = ConfigDict(extra="ignore")


def require_config_value(value: str | None, key: str) -> str:
    if not value:
        raise ValueError(f"Config {key} is not set. Run: selene config set {key}=...")
    return value


def read_config() -> Config:
    path = get_selene_config_dir() / "config.json"
    if not path.is_file():
        write_json(path, Config().model_dump())
    return Config.model_validate(read_json(path))


def write_config(config: Config) -> None:
    write_json(get_selene_config_dir() / "config.json", config.model_dump())


def set_config_value(key: str, value: str) -> Config:
    if key not in Config.model_fields:
        raise ValueError(f"Unknown config key: {key}")
    data = read_config().model_dump()
    data[key] = None if value == "" else value
    config = Config.model_validate(data)
    write_config(config)
    return config


def unset_config_value(key: str) -> Config:
    if key not in Config.model_fields:
        raise ValueError(f"Unknown config key: {key}")
    data = read_config().model_dump()
    data[key] = None
    config = Config.model_validate(data)
    write_json(
        get_selene_config_dir() / "config.json",
        config.model_dump(exclude_none=True),
    )
    return config
