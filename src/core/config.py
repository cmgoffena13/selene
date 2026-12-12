from pydantic import BaseModel, ConfigDict

from src.utils import get_selene_config_dir, read_json, write_json


class Config(BaseModel):
    OLLAMA_MODEL: str = "gemma4:e2b"
    OLLAMA_HOST: str = "http://localhost:11434"
    TAVILY_API_KEY: str | None = None

    model_config = ConfigDict(extra="ignore")


def read_config() -> Config:
    path = get_selene_config_dir() / "config.json"
    if not path.is_file():
        write_json(path, Config().model_dump())
    return Config.model_validate(read_json(path))
