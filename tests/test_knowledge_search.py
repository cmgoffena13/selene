import sys
from contextlib import nullcontext
from types import SimpleNamespace
from typing import ClassVar

import pytest
from thoughtflow import TOOL

from src.core.indexes.registry import IndexRegistryEntry
from src.core.tools.knowledge_search import (
    KnowledgeSearchArgs,
    get_knowledge_search_tool,
    knowledge_search,
)
from tests.fixtures.tools import (
    EMPTY_SEARCH_TEXT,
    FORMATTED_KNOWLEDGE_SEARCH_TEXT,
    KNOWLEDGE_SEARCH_DOCS_DIR,
    KNOWLEDGE_SEARCH_FAILED_TEXT,
    KNOWLEDGE_SEARCH_HIT_ID,
    KNOWLEDGE_SEARCH_HIT_SCORE,
    KNOWLEDGE_SEARCH_HIT_SOURCE,
    KNOWLEDGE_SEARCH_HIT_TEXT,
    KNOWLEDGE_SEARCH_INDEX_NAME,
    KNOWLEDGE_SEARCH_INDEX_PATH,
    KNOWLEDGE_SEARCH_LONG_TEXT,
    KNOWLEDGE_SEARCH_NAME,
    KNOWLEDGE_SEARCH_QUERY,
)


def _index_entry() -> IndexRegistryEntry:
    return IndexRegistryEntry(
        name=KNOWLEDGE_SEARCH_INDEX_NAME,
        path=KNOWLEDGE_SEARCH_INDEX_PATH,
        docs_dir=KNOWLEDGE_SEARCH_DOCS_DIR,
    )


class _FakeSearcher:
    instances: ClassVar[list["_FakeSearcher"]] = []
    hits_by_path: ClassVar[dict[str, list[SimpleNamespace]]] = {}
    errors_by_path: ClassVar[dict[str, Exception]] = {}

    def __init__(self, index_path: str, **kwargs: object) -> None:
        self.index_path = index_path
        self.kwargs = dict(kwargs)
        self.calls: list[dict[str, object]] = []
        type(self).instances.append(self)

    def search(self, query: str, **kwargs: object) -> list[SimpleNamespace]:
        self.calls.append({"query": query, **kwargs})
        if self.index_path in self.errors_by_path:
            raise self.errors_by_path[self.index_path]
        return list(self.hits_by_path.get(self.index_path, []))


@pytest.fixture(autouse=True)
def _reset_fake_searcher() -> None:
    _FakeSearcher.instances.clear()
    _FakeSearcher.hits_by_path.clear()
    _FakeSearcher.errors_by_path.clear()


def test_knowledge_search_args_schema_includes_required_fields() -> None:
    schema = KnowledgeSearchArgs.model_json_schema()
    assert schema["type"] == "object"
    assert set(schema["required"]) == {"query"}
    assert "use_grep" not in schema["properties"]


def test_get_knowledge_search_tool_returns_none_without_indexes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL",
        "nomic-embed-text",
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.list_indexes", list)
    assert get_knowledge_search_tool() is None


def test_get_knowledge_search_tool_returns_none_without_embedding_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    assert get_knowledge_search_tool() is None


def test_get_knowledge_search_tool_builds_tool_with_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.config.OLLAMA_EMBEDDING_MODEL",
        "nomic-embed-text",
    )
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    tool = get_knowledge_search_tool()
    assert isinstance(tool, TOOL)
    assert tool is not None
    assert tool.name == KNOWLEDGE_SEARCH_NAME
    assert tool.parameters == KnowledgeSearchArgs.model_json_schema()
    assert tool.fn is knowledge_search


def test_knowledge_search_returns_plain_text_for_blank_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    assert knowledge_search(query="  ") == EMPTY_SEARCH_TEXT


def test_knowledge_search_survives_stdio_without_encoding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _PrintCapture:
        def write(self, text: str) -> int:
            del text
            return 0

        def flush(self) -> None:
            return None

        def isatty(self) -> bool:
            return True

    _FakeSearcher.hits_by_path[KNOWLEDGE_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id=KNOWLEDGE_SEARCH_HIT_ID,
            score=KNOWLEDGE_SEARCH_HIT_SCORE,
            text=KNOWLEDGE_SEARCH_HIT_TEXT,
            metadata={"file_path": KNOWLEDGE_SEARCH_HIT_SOURCE},
        )
    ]
    monkeypatch.setattr(sys, "stdout", _PrintCapture())
    monkeypatch.setattr(sys, "stderr", _PrintCapture())
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.LeannSearcher", _FakeSearcher)
    assert knowledge_search(query=KNOWLEDGE_SEARCH_QUERY) == FORMATTED_KNOWLEDGE_SEARCH_TEXT


def test_knowledge_search_queries_indexes_and_returns_plain_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.hits_by_path[KNOWLEDGE_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id=KNOWLEDGE_SEARCH_HIT_ID,
            score=KNOWLEDGE_SEARCH_HIT_SCORE,
            text=KNOWLEDGE_SEARCH_HIT_TEXT,
            metadata={"file_path": KNOWLEDGE_SEARCH_HIT_SOURCE},
        )
    ]
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    raw = knowledge_search(query=KNOWLEDGE_SEARCH_QUERY)
    assert raw == FORMATTED_KNOWLEDGE_SEARCH_TEXT
    assert len(_FakeSearcher.instances) == 1
    assert _FakeSearcher.instances[0].kwargs == {
        "enable_warmup": False,
        "recompute_embeddings": False,
        "use_daemon": False,
    }
    assert _FakeSearcher.instances[0].calls == [{"query": KNOWLEDGE_SEARCH_QUERY, "top_k": 25}]


def test_knowledge_search_ranks_vector_hits_by_ascending_distance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = IndexRegistryEntry(
        name="other-docs",
        path="/indexes/other-docs/documents.leann",
        docs_dir="/docs/other-docs",
    )
    _FakeSearcher.hits_by_path[KNOWLEDGE_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id="1",
            score=0.95,
            text="farther match",
            metadata={"file_path": "/docs/my-docs/far.txt"},
        )
    ]
    _FakeSearcher.hits_by_path[other.path] = [
        SimpleNamespace(
            id="2",
            score=0.40,
            text="closer match",
            metadata={"file_path": "/docs/other-docs/near.txt"},
        )
    ]
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry(), other],
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    raw = knowledge_search(query=KNOWLEDGE_SEARCH_QUERY)
    assert raw.startswith("Source: /docs/other-docs/near.txt\nSimilarity Score: 0.400")
    assert "Source: /docs/my-docs/far.txt" in raw
    assert "Similarity Score: 0.950" in raw


def test_knowledge_search_truncates_long_snippets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.hits_by_path[KNOWLEDGE_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id=KNOWLEDGE_SEARCH_HIT_ID,
            score=KNOWLEDGE_SEARCH_HIT_SCORE,
            text=KNOWLEDGE_SEARCH_LONG_TEXT,
            metadata={"file_path": KNOWLEDGE_SEARCH_HIT_SOURCE},
        )
    ]
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    raw = knowledge_search(query=KNOWLEDGE_SEARCH_QUERY)
    assert "x" * 600 + "…" in raw
    assert KNOWLEDGE_SEARCH_LONG_TEXT not in raw


def test_knowledge_search_skips_pycache_hits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.hits_by_path[KNOWLEDGE_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id="1",
            score=0.1,
            text="bytecode",
            metadata={"file_path": "/docs/my-docs/__pycache__/note.cpython-312.pyc"},
        ),
        SimpleNamespace(
            id="2",
            score=0.2,
            text=KNOWLEDGE_SEARCH_HIT_TEXT,
            metadata={"file_path": KNOWLEDGE_SEARCH_HIT_SOURCE},
        ),
    ]
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    assert knowledge_search(query=KNOWLEDGE_SEARCH_QUERY) == (
        f"Source: {KNOWLEDGE_SEARCH_HIT_SOURCE}\n"
        "Similarity Score: 0.200\n"
        f"Content: {KNOWLEDGE_SEARCH_HIT_TEXT}"
    )


def test_knowledge_search_skips_failed_indexes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.errors_by_path[KNOWLEDGE_SEARCH_INDEX_PATH] = RuntimeError("boom")
    monkeypatch.setattr(
        "src.core.tools.knowledge_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.knowledge_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.knowledge_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    assert knowledge_search(query=KNOWLEDGE_SEARCH_QUERY) == KNOWLEDGE_SEARCH_FAILED_TEXT
