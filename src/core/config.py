from types import UnionType
from typing import Literal, Union, get_args, get_origin

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from src.utils import get_selene_config_dir, read_json, write_json

OllamaReasoningEffort = Literal["low", "medium", "high", "none"]


class Config(BaseModel):
    OLLAMA_MODEL: str = "gemma4:12b"
    OLLAMA_MODEL_REASONING_EFFORT: OllamaReasoningEffort | None = None
    OLLAMA_HOST: str = "http://localhost:11434"
    OLLAMA_EMBEDDING_MODEL: str | None = None
    TAVILY_API_KEY: str | None = None
    GLOBAL_USER_CONTEXT: str | None = None
    TOOL_WEB_SEARCH_DISABLE: bool = False
    TOOL_KNOWLEDGE_SEARCH_DISABLE: bool = False
    TOOL_FILE_CONTENT_SEARCH_DISABLE: bool = False
    TOOL_READ_FILE_DISABLE: bool = False
    TOOL_QUERY_FILE_DISABLE: bool = False

    model_config = ConfigDict(extra="ignore")

    @field_validator("OLLAMA_MODEL_REASONING_EFFORT", mode="before")
    @classmethod
    def lower_reasoning_effort(cls, value: object) -> object:
        normalized: object = value
        if isinstance(value, str):
            normalized = value.lower()
        return normalized


def join_requirement_choices(values: tuple[object, ...]) -> str:
    labels = [str(value) for value in values]
    joined = ", ".join(labels)
    if len(labels) > 1:
        joined = f"{', '.join(labels[:-1])}, or {labels[-1]}"
    return joined


def field_requirement(annotation: object) -> str:
    origin = get_origin(annotation)
    args = get_args(annotation)
    requirement = "value"
    if origin is Literal:
        requirement = join_requirement_choices(args)
    elif origin in {Union, UnionType}:
        members = tuple(arg for arg in args if arg is not type(None))
        requirement = " or ".join(field_requirement(member) for member in members)
    elif isinstance(annotation, type):
        requirement = annotation.__name__
    return requirement


def config_validation_error(exc: ValidationError) -> ValueError:
    field = str(exc.errors()[0]["loc"][0])
    requirement = field_requirement(Config.model_fields[field].annotation)
    return ValueError(f"{field} must be {requirement}")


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
    try:
        config = Config.model_validate(data)
    except ValidationError as exc:
        raise config_validation_error(exc) from exc
    write_config(config)
    return config


def unset_config_value(key: str) -> Config:
    if key not in Config.model_fields:
        raise ValueError(f"Unknown config key: {key}")
    data = read_config().model_dump()
    field = Config.model_fields[key]
    data[key] = False if field.annotation is bool else None
    try:
        config = Config.model_validate(data)
    except ValidationError as exc:
        raise config_validation_error(exc) from exc
    dumped = (
        config.model_dump() if field.annotation is bool else config.model_dump(exclude_none=True)
    )
    write_json(get_selene_config_dir() / "config.json", dumped)
    return config
