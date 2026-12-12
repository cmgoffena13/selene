import io
import os
import sys
from collections.abc import Iterable, Iterator, Sized
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Self, TextIO, cast

from src.cli.waiting import ProgressBar
from src.core.indexes.registry import (
    IndexRegistryEntry,
    get_indexes_dir,
    load_indexes_registry,
    register_index,
)
from src.settings import get_config

CHUNK_SIZE = 256
CHUNK_OVERLAP = 128
SYNC_SNAPSHOT_FILENAME = "sync_context.pickle"
INDEX_BACKEND_NAME = "ivf"
DEFAULT_IVF_NLIST = 100


def ivf_nlist(vector_count: int) -> int:
    result = 1
    if vector_count > 1:
        result = min(DEFAULT_IVF_NLIST, vector_count)
    return result


def _load_index_deps() -> SimpleNamespace:
    from leann import LeannBuilder
    from leann.chunking_utils import create_traditional_chunks
    from leann.sync import FileSynchronizer
    from llama_index.core import SimpleDirectoryReader

    return SimpleNamespace(
        LeannBuilder=LeannBuilder,
        create_traditional_chunks=create_traditional_chunks,
        FileSynchronizer=FileSynchronizer,
        SimpleDirectoryReader=SimpleDirectoryReader,
    )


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
    name = docs_path.name
    if name in load_indexes_registry():
        raise ValueError(
            f"Index '{name}' already exists. Use a different directory name or remove it first."
        )
    deps = _load_index_deps()
    index_dir = get_indexes_dir() / name
    index_dir.mkdir(parents=True, exist_ok=True)
    index_path = str(index_dir / "index")
    documents = deps.SimpleDirectoryReader(
        input_dir=str(docs_path),
        recursive=True,
        filename_as_id=True,
        exclude_hidden=True,
    ).load_data()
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
        embedding_model=cfg.OLLAMA_EMBEDDING_MODEL,
        embedding_mode="ollama",
        embedding_options={"host": cfg.OLLAMA_HOST},
        nlist=ivf_nlist(len(chunks)),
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
    ).create_snapshot()
    return entry


def run_incremental_update(index_name: str) -> IndexRegistryEntry:
    raise NotImplementedError(f"Incremental update is not implemented for '{index_name}'")
