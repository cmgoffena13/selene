from collections.abc import Sequence

from src.core.config import set_config_value
from src.settings import get_config


def parse_assignment(raw: str) -> tuple[str, str]:
    if "=" not in raw:
        raise ValueError("Expected KEY=VALUE")
    key, value = raw.split("=", 1)
    key = key.strip()
    if not key:
        raise ValueError("Expected KEY=VALUE")
    return key, value


def set_config(assignments: Sequence[str]) -> None:
    for assignment in assignments:
        key, value = parse_assignment(assignment)
        set_config_value(key, value)
        print(f"Set {key}={value}")
    get_config.cache_clear()
