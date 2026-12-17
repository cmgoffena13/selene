from src.core.config import unset_config_value
from src.settings import get_config


def unset_config(key: str) -> None:
    unset_config_value(key)
    get_config.cache_clear()
    print(f"Unset {key}")
