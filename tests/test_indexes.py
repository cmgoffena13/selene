from pathlib import Path

import pytest

from src.core.indexes.builder import build_index, run_incremental_update
from src.core.indexes.registry import (
    get_indexes_dir,
    get_indexes_registry_path,
    list_indexes,
    load_indexes_registry,
)
from tests.fixtures.indexes import INDEX_DOCS_DIR_NAME, INDEXES_REGISTRY_FILENAME


def test_build_index_registers_basename_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    entry = build_index(str(docs_dir))
    assert entry.name == INDEX_DOCS_DIR_NAME
    assert entry.docs_dir == str(docs_dir.resolve())
    assert entry.path == str(get_indexes_dir() / INDEX_DOCS_DIR_NAME / "index")
    assert get_indexes_registry_path().name == INDEXES_REGISTRY_FILENAME
    registry = load_indexes_registry()
    assert INDEX_DOCS_DIR_NAME in registry
    assert list_indexes() == [entry]


def test_build_index_rejects_duplicate_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    build_index(str(docs_dir))
    with pytest.raises(ValueError, match="already exists"):
        build_index(str(docs_dir))


def test_build_index_rejects_non_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    missing = tmp_path / "missing-docs"
    with pytest.raises(NotADirectoryError):
        build_index(str(missing))


def test_run_incremental_update_is_stubbed() -> None:
    with pytest.raises(NotImplementedError):
        run_incremental_update("my-docs")
