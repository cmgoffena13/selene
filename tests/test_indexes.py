from pathlib import Path
from types import SimpleNamespace

import pytest

from src.core.indexes.builder import (
    _ensure_ivf_backend,
    _leann_cli,
    _load_documents,
    build_index,
    index_sync_extensions,
    ivf_nlist,
    refresh_indexes,
    run_incremental_update,
)
from src.core.indexes.registry import (
    IndexRegistryEntry,
    allocate_index_name,
    get_indexes_dir,
    get_indexes_registry_path,
    list_indexes,
    load_indexes_registry,
    register_index,
    remove_index,
)
from src.settings import get_config
from tests.fixtures.indexes import (
    INDEX_CSV_TEXT,
    INDEX_DOC_FILENAME,
    INDEX_DOC_TEXT,
    INDEX_DOC_UPDATED_TEXT,
    INDEX_DOCS_DIR_NAME,
    INDEX_DOCX_TEXT,
    INDEX_MP3_FILENAME,
    INDEX_PDF_TEXT,
    INDEX_PPTX_TEXT,
    INDEX_READER_EXCLUDE,
    INDEX_RTF_TEXT,
    INDEX_SYNC_REQUIRED_EXTENSIONS,
    INDEX_TXT_TEXT,
    INDEX_XLSX_TEXT,
    INDEXES_REGISTRY_FILENAME,
    IVF_BACKEND_NAME,
    MISSING_INDEX_DOCS_DIR,
    MISSING_INDEX_NAME,
    MISSING_INDEX_PATH,
    MISSING_INDEX_WARNING,
    STUB_EMBED_BATCHES,
    SYNC_SNAPSHOT_FILENAME,
    install_leann_build_stubs,
    stub_builder_embedding_config,
    write_supported_index_docs,
)
from tests.fixtures.settings import DEFAULT_OLLAMA_EMBEDDING_MODEL, DEFAULT_OLLAMA_HOST


@pytest.fixture(autouse=True)
def _stub_embedding_config(monkeypatch: pytest.MonkeyPatch) -> None:
    stub_builder_embedding_config(monkeypatch)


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
    builders, synchronizers, _changes, readers = install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    entry = build_index(str(docs_dir), show_progress=False)
    assert readers[0]["exclude"] == INDEX_READER_EXCLUDE
    include_extensions = synchronizers[0].kwargs["include_extensions"]
    assert isinstance(include_extensions, list)
    assert set(INDEX_SYNC_REQUIRED_EXTENSIONS) <= set(include_extensions)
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


def test_allocate_index_name_appends_increasing_suffixes() -> None:
    registry = {
        "docs": IndexRegistryEntry(name="docs", path="/a", docs_dir="/a"),
        "docs-2": IndexRegistryEntry(name="docs-2", path="/b", docs_dir="/b"),
    }
    assert allocate_index_name("fresh", registry) == "fresh"
    assert allocate_index_name("docs", registry) == "docs-3"


def test_build_index_rejects_same_docs_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    install_leann_build_stubs(monkeypatch)
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    first = build_index(str(docs_dir), show_progress=False)
    with pytest.raises(ValueError, match="already indexed"):
        build_index(str(docs_dir), show_progress=False)
    assert first.name == INDEX_DOCS_DIR_NAME


def test_build_index_appends_number_for_duplicate_basename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    install_leann_build_stubs(monkeypatch)
    first_dir = tmp_path / "projects" / INDEX_DOCS_DIR_NAME
    second_dir = tmp_path / "other" / INDEX_DOCS_DIR_NAME
    first_dir.mkdir(parents=True)
    second_dir.mkdir(parents=True)
    first = build_index(str(first_dir), show_progress=False)
    second = build_index(str(second_dir), show_progress=False)
    assert first.name == INDEX_DOCS_DIR_NAME
    assert second.name == f"{INDEX_DOCS_DIR_NAME}-2"
    assert {entry.name for entry in list_indexes()} == {
        INDEX_DOCS_DIR_NAME,
        f"{INDEX_DOCS_DIR_NAME}-2",
    }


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


def test_run_incremental_update_returns_entry_when_docs_dir_is_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    stale = register_index(MISSING_INDEX_NAME, MISSING_INDEX_PATH, MISSING_INDEX_DOCS_DIR)
    assert run_incremental_update(MISSING_INDEX_NAME, show_progress=False) == stale
    assert MISSING_INDEX_WARNING in capsys.readouterr().out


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


def test_refresh_indexes_skips_missing_docs_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    stale = register_index(MISSING_INDEX_NAME, MISSING_INDEX_PATH, MISSING_INDEX_DOCS_DIR)
    refresh_indexes()
    assert load_indexes_registry()[MISSING_INDEX_NAME] == stale
    assert MISSING_INDEX_WARNING in capsys.readouterr().out


def test_refresh_indexes_updates_valid_index_when_another_docs_dir_is_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("SELENE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    get_config.cache_clear()
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    install_leann_build_stubs(monkeypatch)
    entry = build_index(str(docs_dir), show_progress=False)
    register_index(MISSING_INDEX_NAME, MISSING_INDEX_PATH, MISSING_INDEX_DOCS_DIR)
    refresh_indexes()
    assert load_indexes_registry()[entry.name] == entry
    assert MISSING_INDEX_NAME in load_indexes_registry()
    assert MISSING_INDEX_WARNING in capsys.readouterr().out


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
    include_extensions = synchronizers[-1].kwargs["include_extensions"]
    assert isinstance(include_extensions, list)
    assert set(INDEX_SYNC_REQUIRED_EXTENSIONS) <= set(include_extensions)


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


def test_index_sync_extensions_include_office_and_tabular_types() -> None:
    assert set(INDEX_SYNC_REQUIRED_EXTENSIONS) <= set(index_sync_extensions())


def test_load_documents_reads_pdf_office_rtf_csv_and_text(tmp_path: Path) -> None:
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    write_supported_index_docs(docs_dir)
    texts = "\n".join(str(getattr(doc, "text", "")) for doc in _load_documents(docs_dir))
    assert INDEX_PDF_TEXT in texts
    assert INDEX_DOCX_TEXT in texts
    assert INDEX_XLSX_TEXT in texts
    assert INDEX_PPTX_TEXT in texts
    assert INDEX_RTF_TEXT in texts
    assert INDEX_CSV_TEXT in texts
    assert INDEX_TXT_TEXT in texts


def test_load_documents_skips_files_with_missing_optional_readers(tmp_path: Path) -> None:
    docs_dir = tmp_path / INDEX_DOCS_DIR_NAME
    docs_dir.mkdir()
    (docs_dir / INDEX_DOC_FILENAME).write_text(INDEX_DOC_TEXT, encoding="utf-8")
    (docs_dir / INDEX_MP3_FILENAME).write_bytes(b"ID3")
    texts = [str(getattr(doc, "text", "")) for doc in _load_documents(docs_dir)]
    assert INDEX_DOC_TEXT in texts
