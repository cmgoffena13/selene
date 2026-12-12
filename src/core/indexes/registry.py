import shutil
from pathlib import Path

from pydantic import BaseModel

from src.utils import JSONDecodeError, get_selene_config_dir, read_json, write_json

INDEXES_REGISTRY_FILENAME = "indexes_registry.json"


class IndexRegistryEntry(BaseModel):
    name: str
    path: str
    docs_dir: str


def get_indexes_dir() -> Path:
    return get_selene_config_dir("indexes")


def get_indexes_registry_path() -> Path:
    return get_indexes_dir() / INDEXES_REGISTRY_FILENAME


def load_indexes_registry() -> dict[str, IndexRegistryEntry]:
    path = get_indexes_registry_path()
    registry: dict[str, IndexRegistryEntry] = {}
    if path.exists():
        try:
            data = read_json(path)
        except (JSONDecodeError, OSError):
            data = {}
        if isinstance(data, dict):
            for name, raw in data.items():
                if isinstance(raw, dict):
                    registry[str(name)] = IndexRegistryEntry.model_validate({**raw, "name": name})
    return registry


def save_indexes_registry(registry: dict[str, IndexRegistryEntry]) -> None:
    write_json(
        get_indexes_registry_path(),
        {name: entry.model_dump() for name, entry in registry.items()},
    )


def register_index(name: str, path: str, docs_dir: str) -> IndexRegistryEntry:
    registry = load_indexes_registry()
    entry = IndexRegistryEntry(
        name=name,
        path=str(Path(path).resolve()),
        docs_dir=str(Path(docs_dir).resolve()),
    )
    registry[name] = entry
    save_indexes_registry(registry)
    return entry


def list_indexes() -> list[IndexRegistryEntry]:
    return list(load_indexes_registry().values())


def remove_index(name: str) -> IndexRegistryEntry:
    registry = load_indexes_registry()
    if name not in registry:
        raise ValueError(f"Index '{name}' is not registered.")
    entry = registry.pop(name)
    save_indexes_registry(registry)
    index_dir = get_indexes_dir() / name
    if index_dir.exists():
        shutil.rmtree(index_dir)
    return entry
