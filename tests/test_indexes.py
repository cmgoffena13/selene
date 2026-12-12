from pathlib import Path

import pytest

from src.core.indexes.builder import build_index, ivf_nlist, run_incremental_update
from src.core.indexes.registry import (
    get_indexes_dir,
    get_indexes_registry_path,
    list_indexes,
    load_indexes_registry,
    remove_index,
)
from src.settings import get_config
from tests.fixtures.indexes import (
    INDEX_DOCS_DIR_NAME,
    INDEXES_REGISTRY_FILENAME,
    STUB_EMBED_BATCHES,
    SYNC_SNAPSHOT_FILENAME,
    install_leann_build_stubs,
)
from tests.fixtures.settings import DEFAULT_OLLAMA_EMBEDDING_MODEL, DEFAULT_OLLAMA_HOST


def test_ivf_nlist_fits_faiss_training_requirement() -> None:
    assert ivf_nlist(0) == 1
    assert ivf_nlist(1) == 1
    assert ivf_nlist(50) == 50
    assert ivf_nlist(100) == 100
    assert ivf_nlist(500) == 100


def test_build_index_registers_basename_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    builders = install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    entry = build_index(str(docs_dir), show_progress=False)
    assert entry.name == INDEX_DOCS_DIR_NAME
    assert entry.docs_dir == str(docs_dir.resolve())
    assert entry.path == str(get_indexes_dir() / INDEX_DOCS_DIR_NAME / "index")
    assert get_indexes_registry_path().name == INDEXES_REGISTRY_FILENAME
    registry = load_indexes_registry()
    assert INDEX_DOCS_DIR_NAME in registry
    assert list_indexes() == [entry]
    assert len(builders) == 1
    assert builders[0].kwargs["backend_name"] == "ivf"
    assert builders[0].kwargs["embedding_mode"] == "ollama"
    assert builders[0].kwargs["embedding_model"] == DEFAULT_OLLAMA_EMBEDDING_MODEL
    assert builders[0].kwargs["embedding_options"] == {"host": DEFAULT_OLLAMA_HOST}
    assert builders[0].kwargs["nlist"] == 1
    assert (get_indexes_dir() / INDEX_DOCS_DIR_NAME / SYNC_SNAPSHOT_FILENAME).is_file()


def test_silence_leann_output_drops_prints_and_tqdm(capsys: pytest.CaptureFixture[str]) -> None:
    from src.core.indexes.builder import _silence_leann_output

    with _silence_leann_output(show_progress=False):
        print("Warning: Skipping 2 empty/invalid text chunk(s).")
        from tqdm import tqdm

        for _ in tqdm(range(3), desc="Computing Ollama embeddings (batched)"):
            pass
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Computing" not in captured.err
    assert "Writing passages" not in captured.err


def test_build_index_drives_progress_bar_from_embeddings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    install_leann_build_stubs(monkeypatch)
    totals: list[int] = []
    updates: list[int] = []
    finished: list[bool] = []

    class FakeProgressBar:
        def __init__(self, total: int, *, label: str = "", **_kwargs: object) -> None:
            self.total = total
            self.label = label
            totals.append(total)

        def update(self, current: int) -> None:
            updates.append(current)

        def finish(self) -> None:
            finished.append(True)

    monkeypatch.setattr("src.core.indexes.builder.ProgressBar", FakeProgressBar)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    build_index(str(docs_dir), show_progress=True)
    assert totals == [STUB_EMBED_BATCHES]
    assert updates == list(range(STUB_EMBED_BATCHES + 1))
    assert finished == [True]


def test_build_index_rejects_duplicate_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    build_index(str(docs_dir), show_progress=False)
    with pytest.raises(ValueError, match="already exists"):
        build_index(str(docs_dir), show_progress=False)


def test_build_index_rejects_non_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    install_leann_build_stubs(monkeypatch)
    missing = tmp_path / "missing-docs"
    with pytest.raises(NotADirectoryError):
        build_index(str(missing), show_progress=False)


def test_build_index_rejects_empty_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    install_leann_build_stubs(monkeypatch, documents=[])
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    with pytest.raises(ValueError, match="No documents found"):
        build_index(str(docs_dir), show_progress=False)


def test_remove_index_deletes_registry_entry_and_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    entry = build_index(str(docs_dir), show_progress=False)
    index_dir = get_indexes_dir() / INDEX_DOCS_DIR_NAME
    assert index_dir.is_dir()
    removed = remove_index(entry.name)
    assert removed.name == INDEX_DOCS_DIR_NAME
    assert INDEX_DOCS_DIR_NAME not in load_indexes_registry()
    assert list_indexes() == []
    assert not index_dir.exists()


def test_remove_index_rejects_unknown_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    with pytest.raises(ValueError, match="not registered"):
        remove_index("missing-index")


def test_run_incremental_update_is_stubbed() -> None:
    with pytest.raises(NotImplementedError):
        run_incremental_update("my-docs")
