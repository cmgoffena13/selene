from pathlib import Path
from types import SimpleNamespace

import pytest

from src.core.indexes.builder import (
    _ensure_ivf_backend,
    _leann_cli,
    build_index,
    ivf_nlist,
    refresh_indexes,
    run_incremental_update,
)
from src.core.indexes.registry import (
    get_indexes_dir,
    get_indexes_registry_path,
    list_indexes,
    load_indexes_registry,
    remove_index,
)
from src.settings import get_config
from tests.fixtures.indexes import (
    INDEX_DOC_FILENAME,
    INDEX_DOC_TEXT,
    INDEX_DOC_UPDATED_TEXT,
    INDEX_DOCS_DIR_NAME,
    INDEX_READER_EXCLUDE,
    INDEXES_REGISTRY_FILENAME,
    IVF_BACKEND_NAME,
    STUB_EMBED_BATCHES,
    SYNC_SNAPSHOT_FILENAME,
    install_leann_build_stubs,
)
from tests.fixtures.settings import DEFAULT_OLLAMA_EMBEDDING_MODEL, DEFAULT_OLLAMA_HOST


@pytest.fixture(autouse=True)
def _stub_embedding_config(monkeypatch: pytest.MonkeyPatch) -> None:
    real_get_config = get_config

    def with_embedding():
        cfg = real_get_config()
        return SimpleNamespace(
            OLLAMA_MODEL=cfg.OLLAMA_MODEL,
            OLLAMA_HOST=cfg.OLLAMA_HOST,
            OLLAMA_EMBEDDING_MODEL=DEFAULT_OLLAMA_EMBEDDING_MODEL,
            TAVILY_API_KEY=cfg.TAVILY_API_KEY,
        )

    monkeypatch.setattr("src.core.indexes.builder.get_config", with_embedding)


def test_ivf_nlist_fits_faiss_training_requirement() -> None:
    assert ivf_nlist(0) == 1
    assert ivf_nlist(1) == 1
    assert ivf_nlist(50) == 50
    assert ivf_nlist(100) == 100
    assert ivf_nlist(500) == 100


def test_ensure_ivf_backend_registers_ivf() -> None:
    from leann.api import get_registered_backends

    _ensure_ivf_backend()
    assert IVF_BACKEND_NAME in get_registered_backends()


def test_build_index_registers_basename_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    builders, _synchronizers, _changes, readers = install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    entry = build_index(str(docs_dir), show_progress=False)
    assert readers[0]["exclude"] == INDEX_READER_EXCLUDE
    assert entry.name == INDEX_DOCS_DIR_NAME
    assert entry.docs_dir == str(docs_dir.resolve())
    assert entry.path == str(get_indexes_dir() / INDEX_DOCS_DIR_NAME / "documents.leann")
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


def test_leann_cli_wipes_default_indexes_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()

    class FakeLeannCLI:
        def __init__(self) -> None:
            self.indexes_dir = Path.cwd() / ".leann" / "indexes"
            self.indexes_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr("leann.cli.LeannCLI", FakeLeannCLI)
    cli = _leann_cli()
    assert cli.indexes_dir == get_indexes_dir()
    assert not (tmp_path / ".leann").exists()


def test_leann_cli_keeps_preexisting_leann_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    marker = tmp_path / ".leann" / "keep.txt"
    marker.parent.mkdir(parents=True)
    marker.write_text("keep", encoding="utf-8")

    class FakeLeannCLI:
        def __init__(self) -> None:
            self.indexes_dir = Path.cwd() / ".leann" / "indexes"
            self.indexes_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr("leann.cli.LeannCLI", FakeLeannCLI)
    _leann_cli()
    assert marker.read_text(encoding="utf-8") == "keep"


def test_run_incremental_update_rejects_unknown_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    with pytest.raises(ValueError, match="not registered"):
        run_incremental_update("missing-index")


def test_refresh_indexes_updates_each_registered_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    install_leann_build_stubs(monkeypatch)
    entry = build_index(str(docs_dir), show_progress=False)
    updated: list[tuple[str, bool]] = []

    def fake_update(name: str, *, show_progress: bool = True) -> object:
        updated.append((name, show_progress))
        return entry

    monkeypatch.setattr(
        "src.core.indexes.builder.run_incremental_update",
        fake_update,
    )
    refresh_indexes()
    assert updated == [(INDEX_DOCS_DIR_NAME, False)]


def test_run_incremental_update_noops_without_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    note_path = str((docs_dir / INDEX_DOC_FILENAME).resolve())
    builders, synchronizers, _changes, _readers = install_leann_build_stubs(
        monkeypatch,
        documents=[
            SimpleNamespace(
                text=INDEX_DOC_TEXT,
                metadata={"file_name": INDEX_DOC_FILENAME, "file_path": note_path},
            )
        ],
    )
    entry = build_index(str(docs_dir), show_progress=False)
    result = run_incremental_update(entry.name, show_progress=False)
    assert result == entry
    assert builders[-1].updates == []
    assert synchronizers[-1].committed is False


def test_run_incremental_update_applies_modified_and_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    note = docs_dir / INDEX_DOC_FILENAME
    note.write_text(INDEX_DOC_UPDATED_TEXT, encoding="utf-8")
    note_path = str(note.resolve())
    gone_path = str((docs_dir / "gone.txt").resolve())
    docs = [
        SimpleNamespace(
            text=INDEX_DOC_TEXT,
            metadata={"file_name": INDEX_DOC_FILENAME, "file_path": note_path},
        ),
        SimpleNamespace(
            text="obsolete",
            metadata={"file_name": "gone.txt", "file_path": gone_path},
        ),
    ]
    builders, synchronizers, changes, _readers = install_leann_build_stubs(
        monkeypatch, documents=docs
    )
    entry = build_index(str(docs_dir), show_progress=False)
    docs.clear()
    docs.append(
        SimpleNamespace(
            text=INDEX_DOC_UPDATED_TEXT,
            metadata={"file_name": INDEX_DOC_FILENAME, "file_path": note_path},
        )
    )
    changes["removed"] = [gone_path]
    changes["modified"] = [note_path]
    result = run_incremental_update(entry.name, show_progress=False)
    assert result == entry
    assert len(builders) >= 2
    update_builder = builders[-1]
    assert len(update_builder.updates) == 1
    assert update_builder.updates[0][0] == entry.path
    assert set(update_builder.updates[0][1] or []) == {"0", "1"}
    assert len(update_builder.texts) == 1
    assert update_builder.texts[0][0] == INDEX_DOC_UPDATED_TEXT
    assert update_builder.texts[0][1]["file_path"] == note_path
    assert synchronizers[-1].committed is True
