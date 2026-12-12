from pathlib import Path

from src.core.indexes.registry import (
    IndexRegistryEntry,
    get_indexes_dir,
    load_indexes_registry,
    register_index,
)


def build_index(docs_dir: str | Path) -> IndexRegistryEntry:
    docs_path = Path(docs_dir).resolve()
    entry: IndexRegistryEntry
    if not docs_path.is_dir():
        raise NotADirectoryError(f"Not a directory: {docs_dir}")
    name = docs_path.name
    if name in load_indexes_registry():
        raise ValueError(
            f"Index '{name}' already exists. Use a different directory name or remove it first."
        )
    index_dir = get_indexes_dir() / name
    index_dir.mkdir(parents=True, exist_ok=True)
    entry = register_index(name, str(index_dir / "index"), str(docs_path))
    return entry


def run_incremental_update(index_name: str) -> IndexRegistryEntry:
    raise NotImplementedError(f"Incremental update is not implemented for '{index_name}'")
