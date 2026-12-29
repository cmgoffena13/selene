from collections.abc import Sequence

from src.core.config import unset_config_value
from src.settings import get_config


def unset_config(keys: Sequence[str]) -> None:
    for key in keys:
        unset_config_value(key)
        print(f"Unset {key}")
    get_config.cache_clear()
