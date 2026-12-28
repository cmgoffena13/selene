import io
import os
import sys
from collections.abc import Iterable, Iterator, Sized
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Self, TextIO, cast

from src.cli.waiting import ProgressBar
from src.core.config import require_config_value
from src.core.indexes.registry import (
    IndexRegistryEntry,
    allocate_index_name,
    get_indexes_dir,
    index_for_docs_dir,
    list_indexes,
    load_indexes_registry,
    register_index,
)
from src.settings import get_config

CHUNK_SIZE = 256
CHUNK_OVERLAP = 128
SYNC_SNAPSHOT_FILENAME = "sync_context.pickle"
INDEX_BACKEND_NAME = "ivf"
INDEX_FILENAME = "documents.leann"
DEFAULT_IVF_NLIST = 100
INDEX_READER_EXCLUDE = ["**/__pycache__/**", "**/*.pyc", "**/*.pyo"]
INDEX_RTF_SUFFIX = ".rtf"
INDEX_SYNC_EXTRA_EXTENSIONS = (".rtf", ".rst", ".tsv")


def ivf_nlist(vector_count: int) -> int:
    result = 1
    if vector_count > 1:
        result = min(DEFAULT_IVF_NLIST, vector_count)
    return result


def _ensure_ivf_backend() -> None:
    import importlib

    importlib.import_module("leann_backend_ivf")


def _load_index_deps() -> SimpleNamespace:
    from leann import LeannBuilder
    from leann.chunking_utils import create_traditional_chunks
    from leann.sync import FileSynchronizer
    from llama_index.core import SimpleDirectoryReader

    _ensure_ivf_backend()
    return SimpleNamespace(
        LeannBuilder=LeannBuilder,
        create_traditional_chunks=create_traditional_chunks,
        FileSynchronizer=FileSynchronizer,
        SimpleDirectoryReader=SimpleDirectoryReader,
    )


def index_sync_extensions() -> list[str]:
    from leann.sync import DEFAULT_INDEX_EXTENSIONS
    from llama_index.core import SimpleDirectoryReader

    suffixes = {
        *(ext.lower() for ext in DEFAULT_INDEX_EXTENSIONS),
        *(ext.lower() for ext in SimpleDirectoryReader.supported_suffix_fn()),
        *INDEX_SYNC_EXTRA_EXTENSIONS,
    }
    return sorted(suffixes)


def _index_file_extractor() -> dict[str, object]:
    from llama_index.readers.file.rtf import RTFReader

    return {INDEX_RTF_SUFFIX: RTFReader()}


def _reader_kwargs() -> dict[str, object]:
    return {
        "filename_as_id": True,
        "exclude_hidden": True,
        "file_extractor": _index_file_extractor(),
    }


def _load_files_individually(paths: list[object], file_extractor: object) -> list[object]:
    deps = _load_index_deps()
    documents: list[object] = []
    for path in paths:
        try:
            documents.extend(
                deps.SimpleDirectoryReader(
                    input_files=[str(path)],
                    filename_as_id=True,
                    exclude_hidden=True,
                    file_extractor=file_extractor,
                ).load_data()
            )
        except ImportError:
            continue
    return documents


def _load_with_reader(kwargs: dict[str, object]) -> list[object]:
    deps = _load_index_deps()
    reader = deps.SimpleDirectoryReader(**kwargs)
    documents: list[object]
    try:
        documents = list(reader.load_data())
    except ImportError:
        documents = _load_files_individually(
            list(getattr(reader, "input_files", [])),
            kwargs.get("file_extractor"),
        )
    return documents


def _load_documents(docs_path: Path) -> list[object]:
    kwargs = {
        **_reader_kwargs(),
        "input_dir": str(docs_path),
        "recursive": True,
        "exclude": INDEX_READER_EXCLUDE,
    }
    return _load_with_reader(kwargs)


def _load_documents_from_files(paths: list[str]) -> list[object]:
    kwargs = {
        **_reader_kwargs(),
        "input_files": paths,
    }
    return _load_with_reader(kwargs)


@contextmanager
def _silence_leann_output(*, show_progress: bool = False):
    import tqdm as tqdm_mod

    previous_tqdm = tqdm_mod.tqdm
    previous_disable = os.environ.get("TQDM_DISABLE")
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    sink = io.StringIO()
    progress_stream: TextIO = old_stderr
    py_stderr: io.TextIOWrapper | None = None
    saved_out = None
    saved_err = None
    try:
        saved_out = os.dup(1)
        saved_err = os.dup(2)
        py_stderr = io.TextIOWrapper(
            io.FileIO(saved_err, mode="w", closefd=False),
            encoding=getattr(old_stderr, "encoding", None) or "utf-8",
            line_buffering=True,
        )
        progress_stream = py_stderr
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        os.close(devnull)
    except OSError:
        saved_out = None
        saved_err = None

    class TrackingTqdm:
        def __init__(
            self,
            iterable: object | None = None,
            *args: object,
            total: int | None = None,
            desc: str = "",
            disable: bool = False,
            **kwargs: object,
        ) -> None:
            del args, kwargs
            self._iterable = range(0) if iterable is None else iterable
            resolved_total = total
            if resolved_total is None:
                try:
                    resolved_total = len(cast(Sized, self._iterable))
                except TypeError:
                    resolved_total = 0
            self.total = 0 if resolved_total is None else resolved_total
            self.n = 0
            self._bar: ProgressBar | None = None
            if (
                show_progress
                and not disable
                and self.total > 0
                and "embeddings" in (desc or "").lower()
            ):
                self._bar = ProgressBar(
                    self.total,
                    label="Indexing",
                    stream=progress_stream,
                )
                self._bar.update(0)

        def __iter__(self) -> Iterator[object]:
            for item in cast(Iterable[object], self._iterable):
                yield item
                self.update(1)
            self.close()

        def update(self, n: int = 1) -> None:
            self.n += n
            if self._bar is not None:
                self._bar.update(self.n)

        def close(self) -> None:
            if self._bar is not None:
                self._bar.finish()
                self._bar = None

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_exc: object) -> bool:
            self.close()
            return False

    sys.stdout = sink
    sys.stderr = sink
    tqdm_mod.__dict__["tqdm"] = TrackingTqdm
    os.environ["TQDM_DISABLE"] = "1"
    try:
        yield
    finally:
        tqdm_mod.__dict__["tqdm"] = previous_tqdm
        sys.stdout = old_stdout
        sys.stderr = old_stderr
        if previous_disable is None:
            os.environ.pop("TQDM_DISABLE", None)
        else:
            os.environ["TQDM_DISABLE"] = previous_disable
        if py_stderr is not None:
            py_stderr.flush()
            py_stderr.close()
        if saved_out is not None and saved_err is not None:
            os.dup2(saved_out, 1)
            os.dup2(saved_err, 2)
            os.close(saved_out)
            os.close(saved_err)


def build_index(docs_dir: str | Path, *, show_progress: bool = True) -> IndexRegistryEntry:
    docs_path = Path(docs_dir).resolve()
    entry: IndexRegistryEntry
    if not docs_path.is_dir():
        raise NotADirectoryError(f"Not a directory: {docs_dir}")
    existing = index_for_docs_dir(docs_path)
    if existing is not None:
        raise ValueError(f"Directory already indexed as '{existing.name}'. Remove it first.")
    registry = load_indexes_registry()
    name = allocate_index_name(docs_path.name, registry)
    deps = _load_index_deps()
    index_dir = get_indexes_dir() / name
    index_dir.mkdir(parents=True, exist_ok=True)
    index_path = str(index_dir / INDEX_FILENAME)
    documents = _load_documents(docs_path)
    if not documents:
        raise ValueError(f"No documents found under {docs_path}")
    chunks = [
        chunk
        for chunk in deps.create_traditional_chunks(
            documents,
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )
        if isinstance(chunk.get("text"), str) and chunk["text"].strip()
    ]
    if not chunks:
        raise ValueError(f"No documents found under {docs_path}")
    cfg = get_config()
    builder = deps.LeannBuilder(
        backend_name=INDEX_BACKEND_NAME,
        embedding_model=require_config_value(cfg.OLLAMA_EMBEDDING_MODEL, "OLLAMA_EMBEDDING_MODEL"),
        embedding_mode="ollama",
        embedding_options={"host": cfg.OLLAMA_HOST},
        nlist=ivf_nlist(len(chunks)),
        is_compact=False,
    )
    for chunk in chunks:
        builder.add_text(chunk["text"], metadata=chunk.get("metadata", {}))
    with _silence_leann_output(show_progress=show_progress):
        builder.build_index(index_path)
    entry = register_index(name, index_path, str(docs_path))
    deps.FileSynchronizer(
        root_dir=str(docs_path),
        snapshot_path=str(index_dir / SYNC_SNAPSHOT_FILENAME),
        auto_load=False,
        include_extensions=index_sync_extensions(),
    ).create_snapshot()
    return entry


def _leann_cli():
    from leann.cli import LeannCLI

    _ensure_ivf_backend()
    leann_dir = Path.cwd() / ".leann"
    indexes_dir = leann_dir / "indexes"
    leann_existed = leann_dir.exists()
    indexes_existed = indexes_dir.exists()
    cli = LeannCLI()
    cli.indexes_dir = get_indexes_dir()
    if not indexes_existed and indexes_dir.exists() and not any(indexes_dir.iterdir()):
        indexes_dir.rmdir()
    if not leann_existed and leann_dir.exists() and not any(leann_dir.iterdir()):
        leann_dir.rmdir()
    return cli


def _incremental_args(index_name: str) -> SimpleNamespace:
    cfg = get_config()
    return SimpleNamespace(
        index_name=index_name,
        backend_name=INDEX_BACKEND_NAME,
        embedding_model=require_config_value(cfg.OLLAMA_EMBEDDING_MODEL, "OLLAMA_EMBEDDING_MODEL"),
        embedding_mode="ollama",
        embedding_host=cfg.OLLAMA_HOST,
        embedding_api_base=None,
        embedding_api_key=None,
        embedding_batch_size=None,
        embedding_prompt_template=None,
        query_prompt_template=None,
        graph_degree=32,
        complexity=64,
        compact=False,
        recompute=True,
        num_threads=1,
        id_scheme="sequential",
    )


def refresh_indexes(*, show_progress: bool = False) -> None:
    for entry in list_indexes():
        run_incremental_update(entry.name, show_progress=show_progress)


def run_incremental_update(index_name: str, *, show_progress: bool = False) -> IndexRegistryEntry:
    result: IndexRegistryEntry
    registry = load_indexes_registry()
    if index_name not in registry:
        raise ValueError(f"Index '{index_name}' is not registered.")
    entry = registry[index_name]
    if Path(entry.docs_dir).is_dir():
        deps = _load_index_deps()
        index_dir = get_indexes_dir() / index_name
        synchronizer = deps.FileSynchronizer(
            root_dir=entry.docs_dir,
            snapshot_path=str(index_dir / SYNC_SNAPSHOT_FILENAME),
            auto_load=True,
            include_extensions=index_sync_extensions(),
        )
        added, removed, modified = synchronizer.detect_changes()
        added_paths = {str(Path(path).resolve()) for path in added}
        removed_paths = {str(Path(path).resolve()) for path in removed}
        modified_paths = {str(Path(path).resolve()) for path in modified}
        if not added_paths and not removed_paths and not modified_paths:
            result = entry
        else:
            paths_to_load = sorted(
                path for path in (added_paths | modified_paths) if Path(path).is_file()
            )
            all_texts: list[dict[str, object]] = []
            if paths_to_load:
                documents = _load_documents_from_files(paths_to_load)
                all_texts = [
                    chunk
                    for chunk in deps.create_traditional_chunks(
                        documents,
                        chunk_size=CHUNK_SIZE,
                        chunk_overlap=CHUNK_OVERLAP,
                    )
                    if isinstance(chunk.get("text"), str) and chunk["text"].strip()
                ]
            cli = _leann_cli()
            with _silence_leann_output(show_progress=show_progress):
                updated = cli._incremental_ivf_update(
                    entry.path,
                    index_dir,
                    all_texts,
                    _incremental_args(index_name),
                    added_paths,
                    removed_paths,
                    modified_paths,
                    [entry.docs_dir],
                )
            if updated:
                synchronizer.commit()
            result = entry
    else:
        print(
            f"Warning: skipping index incremental for '{entry.name}';"
            f" docs directory is missing: {entry.docs_dir}"
        )
        result = entry
    return result
