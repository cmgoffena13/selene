import json
import pickle
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.settings import get_config
from tests.fixtures.settings import DEFAULT_OLLAMA_EMBEDDING_MODEL

INDEX_COMMAND = "index"
INDEX_REMOVE_COMMAND = "remove"
INDEX_DOCS_DIR_NAME = "my-docs"
INDEX_DOC_FILENAME = "note.txt"
INDEX_DOC_TEXT = "Selene indexes local documents."
INDEX_DOC_UPDATED_TEXT = "Selene indexes updated local documents."
INDEXES_HEADER = "----LOCAL INDEXES-----"
INDEXES_REGISTRY_FILENAME = "indexes_registry.json"
NO_INDEXES_MESSAGE = "No indexes registered."
SYNC_SNAPSHOT_FILENAME = "sync_context.pickle"
STUB_EMBED_BATCHES = 3
INDEX_READER_EXCLUDE = ["**/__pycache__/**", "**/*.pyc", "**/*.pyo"]
IVF_BACKEND_NAME = "ivf"


def stub_builder_embedding_config(monkeypatch: pytest.MonkeyPatch) -> None:
    real_get_config = get_config

    def with_embedding():
        cfg = real_get_config()
        return SimpleNamespace(
            OLLAMA_MODEL=cfg.OLLAMA_MODEL,
            OLLAMA_HOST=cfg.OLLAMA_HOST,
            OLLAMA_EMBEDDING_MODEL=DEFAULT_OLLAMA_EMBEDDING_MODEL,
            TAVILY_API_KEY=cfg.TAVILY_API_KEY,
            GLOBAL_USER_CONTEXT=cfg.GLOBAL_USER_CONTEXT,
        )

    monkeypatch.setattr("src.core.indexes.builder.get_config", with_embedding)


class StubLeannBuilder:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.texts: list[tuple[str, dict[str, object]]] = []
        self.updates: list[tuple[str, list[str] | None]] = []

    def add_text(self, text: str, metadata: object | None = None) -> None:
        resolved: dict[str, object] = {}
        if isinstance(metadata, dict):
            resolved = {str(key): value for key, value in metadata.items()}
        self.texts.append((text, resolved))

    def build_index(self, index_path: str) -> None:
        from tqdm import tqdm

        print("Warning: Skipping 1 empty/invalid text chunk(s).")
        for _ in tqdm(range(len(self.texts) or 1), desc="Writing passages"):
            pass
        for _ in tqdm(
            range(STUB_EMBED_BATCHES),
            desc="Computing Ollama embeddings (batched)",
        ):
            pass
        Path(index_path).parent.mkdir(parents=True, exist_ok=True)
        Path(f"{index_path}.meta.json").write_text("{}", encoding="utf-8")
        offset_map: dict[str, int] = {}
        passages_path = Path(f"{index_path}.passages.jsonl")
        with passages_path.open("w", encoding="utf-8") as handle:
            for index, (text, metadata) in enumerate(self.texts):
                passage_id = str(index)
                offset_map[passage_id] = handle.tell()
                handle.write(
                    json.dumps(
                        {
                            "id": passage_id,
                            "text": text,
                            "metadata": metadata,
                        },
                        ensure_ascii=False,
                    )
                )
                handle.write("\n")
        Path(f"{index_path}.passages.idx").write_bytes(pickle.dumps(offset_map))

    def update_index(self, index_path: str, remove_passage_ids: list[str] | None = None) -> None:
        self.updates.append((index_path, remove_passage_ids))


class FakeSynchronizer:
    def __init__(
        self,
        *,
        change_state: dict[str, list[str]],
        **kwargs: object,
    ) -> None:
        self.kwargs = kwargs
        self.committed = False
        self._change_state = change_state

    def create_snapshot(self) -> None:
        snapshot_path = Path(str(self.kwargs["snapshot_path"]))
        snapshot_path.write_bytes(b"stub-snapshot")

    def detect_changes(self) -> tuple[list[str], list[str], list[str]]:
        return (
            list(self._change_state["added"]),
            list(self._change_state["removed"]),
            list(self._change_state["modified"]),
        )

    def commit(self) -> None:
        self.committed = True


def install_leann_build_stubs(
    monkeypatch,
    *,
    documents: list[SimpleNamespace] | None = None,
) -> tuple[
    list[StubLeannBuilder],
    list[FakeSynchronizer],
    dict[str, list[str]],
    list[dict[str, object]],
]:
    docs: list[SimpleNamespace]
    if documents is None:
        docs = [
            SimpleNamespace(
                text=INDEX_DOC_TEXT,
                metadata={"file_name": INDEX_DOC_FILENAME},
            )
        ]
    else:
        docs = documents
    builders: list[StubLeannBuilder] = []
    synchronizers: list[FakeSynchronizer] = []
    reader_kwargs: list[dict[str, object]] = []
    change_state: dict[str, list[str]] = {
        "added": [],
        "removed": [],
        "modified": [],
    }

    class FakeReader:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs
            reader_kwargs.append(kwargs)

        def load_data(self) -> list[SimpleNamespace]:
            input_files = self.kwargs.get("input_files")
            result = list(docs)
            if isinstance(input_files, list):
                wanted = {str(Path(str(path)).resolve()) for path in input_files}
                matched: list[SimpleNamespace] = []
                for doc in docs:
                    metadata = getattr(doc, "metadata", {})
                    file_path = metadata.get("file_path") if isinstance(metadata, dict) else None
                    if file_path is not None and str(Path(str(file_path)).resolve()) in wanted:
                        matched.append(doc)
                result = matched
            return result

    def fake_builder(**kwargs: object) -> StubLeannBuilder:
        builder = StubLeannBuilder(**kwargs)
        builders.append(builder)
        return builder

    def fake_chunks(
        loaded_docs: list[SimpleNamespace], *_args: object, **_kwargs: object
    ) -> list[dict[str, object]]:
        return [
            {
                "text": getattr(doc, "text", ""),
                "metadata": getattr(doc, "metadata", {}),
            }
            for doc in loaded_docs
        ]

    def fake_synchronizer(**kwargs: object) -> FakeSynchronizer:
        sync = FakeSynchronizer(change_state=change_state, **kwargs)
        synchronizers.append(sync)
        return sync

    def fake_deps() -> SimpleNamespace:
        return SimpleNamespace(
            LeannBuilder=fake_builder,
            create_traditional_chunks=fake_chunks,
            FileSynchronizer=fake_synchronizer,
            SimpleDirectoryReader=FakeReader,
        )

    import leann.cli as leann_cli

    stub_builder_embedding_config(monkeypatch)
    monkeypatch.setattr("src.core.indexes.builder._load_index_deps", fake_deps)
    monkeypatch.setattr(leann_cli, "LeannBuilder", fake_builder)
    return builders, synchronizers, change_state, reader_kwargs
