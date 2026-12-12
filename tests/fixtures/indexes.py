from pathlib import Path
from types import SimpleNamespace

INDEX_COMMAND = "index"
INDEX_REMOVE_COMMAND = "remove"
INDEX_DOCS_DIR_NAME = "my-docs"
INDEX_DOC_FILENAME = "note.txt"
INDEX_DOC_TEXT = "Selene indexes local documents."
INDEXES_HEADER = "----INDEXES-----"
INDEXES_REGISTRY_FILENAME = "indexes_registry.json"
NO_INDEXES_MESSAGE = "No indexes registered."
SYNC_SNAPSHOT_FILENAME = "sync_context.pickle"
STUB_EMBED_BATCHES = 3


class StubLeannBuilder:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.texts: list[tuple[str, object]] = []

    def add_text(self, text: str, metadata: object | None = None) -> None:
        self.texts.append((text, metadata or {}))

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


def install_leann_build_stubs(
    monkeypatch, *, documents: list[object] | None = None
) -> list[StubLeannBuilder]:
    docs = documents
    if docs is None:
        docs = [
            SimpleNamespace(
                text=INDEX_DOC_TEXT,
                metadata={"file_name": INDEX_DOC_FILENAME},
            )
        ]
    builders: list[StubLeannBuilder] = []

    class FakeReader:
        def __init__(self, **_kwargs: object) -> None:
            return None

        def load_data(self) -> list[object]:
            return list(docs)

    def fake_builder(**kwargs: object) -> StubLeannBuilder:
        builder = StubLeannBuilder(**kwargs)
        builders.append(builder)
        return builder

    class FakeSynchronizer:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

        def create_snapshot(self) -> None:
            snapshot_path = Path(str(self.kwargs["snapshot_path"]))
            snapshot_path.write_bytes(b"stub-snapshot")

    def fake_chunks(
        loaded_docs: list[object], *_args: object, **_kwargs: object
    ) -> list[dict[str, object]]:
        return [
            {
                "text": getattr(doc, "text", ""),
                "metadata": getattr(doc, "metadata", {}),
            }
            for doc in loaded_docs
        ]

    def fake_deps() -> SimpleNamespace:
        return SimpleNamespace(
            LeannBuilder=fake_builder,
            create_traditional_chunks=fake_chunks,
            FileSynchronizer=FakeSynchronizer,
            SimpleDirectoryReader=FakeReader,
        )

    monkeypatch.setattr("src.core.indexes.builder._load_index_deps", fake_deps)
    return builders
