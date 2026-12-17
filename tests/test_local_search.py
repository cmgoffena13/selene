import sys
from contextlib import nullcontext
from types import SimpleNamespace
from typing import ClassVar

import pytest
from thoughtflow import TOOL

from src.core.indexes.registry import IndexRegistryEntry
from src.core.tools.local_search import (
    LocalSearchArgs,
    get_local_search_tool,
    local_search,
)
from tests.fixtures.tools import (
    EMPTY_SEARCH_TEXT,
    FORMATTED_LOCAL_SEARCH_TEXT,
    LOCAL_SEARCH_DOCS_DIR,
    LOCAL_SEARCH_FAILED_TEXT,
    LOCAL_SEARCH_HIT_ID,
    LOCAL_SEARCH_HIT_SCORE,
    LOCAL_SEARCH_HIT_SOURCE,
    LOCAL_SEARCH_HIT_TEXT,
    LOCAL_SEARCH_INDEX_NAME,
    LOCAL_SEARCH_INDEX_PATH,
    LOCAL_SEARCH_LONG_TEXT,
    LOCAL_SEARCH_NAME,
    LOCAL_SEARCH_QUERY,
)


def _index_entry() -> IndexRegistryEntry:
    return IndexRegistryEntry(
        name=LOCAL_SEARCH_INDEX_NAME,
        path=LOCAL_SEARCH_INDEX_PATH,
        docs_dir=LOCAL_SEARCH_DOCS_DIR,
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


def test_local_search_args_schema_includes_required_fields() -> None:
    schema = LocalSearchArgs.model_json_schema()
    assert schema["type"] == "object"
    assert set(schema["required"]) == {"query", "use_grep"}


def test_get_local_search_tool_returns_none_without_indexes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.local_search.config.OLLAMA_EMBEDDING_MODEL",
        "nomic-embed-text",
    )
    monkeypatch.setattr("src.core.tools.local_search.list_indexes", list)
    assert get_local_search_tool() is None


def test_get_local_search_tool_returns_none_without_embedding_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.tools.local_search.config.OLLAMA_EMBEDDING_MODEL", None)
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    assert get_local_search_tool() is None


def test_get_local_search_tool_builds_tool_with_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.local_search.config.OLLAMA_EMBEDDING_MODEL",
        "nomic-embed-text",
    )
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    tool = get_local_search_tool()
    assert isinstance(tool, TOOL)
    assert tool is not None
    assert tool.name == LOCAL_SEARCH_NAME
    assert tool.parameters == LocalSearchArgs.model_json_schema()
    assert tool.fn is local_search


def test_local_search_returns_plain_text_for_blank_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    assert local_search(query="  ", use_grep=False) == EMPTY_SEARCH_TEXT


def test_local_search_survives_stdio_without_encoding(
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

    _FakeSearcher.hits_by_path[LOCAL_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id=LOCAL_SEARCH_HIT_ID,
            score=LOCAL_SEARCH_HIT_SCORE,
            text=LOCAL_SEARCH_HIT_TEXT,
            metadata={"file_path": LOCAL_SEARCH_HIT_SOURCE},
        )
    ]
    monkeypatch.setattr(sys, "stdout", _PrintCapture())
    monkeypatch.setattr(sys, "stderr", _PrintCapture())
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.local_search.LeannSearcher", _FakeSearcher)
    assert local_search(query=LOCAL_SEARCH_QUERY, use_grep=False) == FORMATTED_LOCAL_SEARCH_TEXT


def test_local_search_queries_indexes_and_returns_plain_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.hits_by_path[LOCAL_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id=LOCAL_SEARCH_HIT_ID,
            score=LOCAL_SEARCH_HIT_SCORE,
            text=LOCAL_SEARCH_HIT_TEXT,
            metadata={"file_path": LOCAL_SEARCH_HIT_SOURCE},
        )
    ]
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.local_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.local_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    raw = local_search(query=LOCAL_SEARCH_QUERY, use_grep=False)
    assert raw == FORMATTED_LOCAL_SEARCH_TEXT
    assert len(_FakeSearcher.instances) == 1
    assert _FakeSearcher.instances[0].kwargs == {
        "enable_warmup": False,
        "recompute_embeddings": False,
        "use_daemon": False,
    }
    assert _FakeSearcher.instances[0].calls == [
        {"query": LOCAL_SEARCH_QUERY, "top_k": 25, "use_grep": False}
    ]


def test_local_search_ranks_vector_hits_by_ascending_distance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = IndexRegistryEntry(
        name="other-docs",
        path="/indexes/other-docs/documents.leann",
        docs_dir="/docs/other-docs",
    )
    _FakeSearcher.hits_by_path[LOCAL_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id="1",
            score=0.95,
            text="farther match",
            metadata={"file_name": "far.txt"},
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
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry(), other],
    )
    monkeypatch.setattr("src.core.tools.local_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.local_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    raw = local_search(query=LOCAL_SEARCH_QUERY, use_grep=False)
    assert raw.startswith("[1] other-docs (score=0.400)")
    assert "Source: /docs/other-docs/near.txt" in raw
    assert "[2] my-docs (score=0.950)" in raw


def test_local_search_ranks_grep_hits_by_descending_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = IndexRegistryEntry(
        name="other-docs",
        path="/indexes/other-docs/documents.leann",
        docs_dir="/docs/other-docs",
    )
    _FakeSearcher.hits_by_path[LOCAL_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id="1",
            score=0.4,
            text="low score",
            metadata={"file_name": "low.txt"},
        )
    ]
    _FakeSearcher.hits_by_path[other.path] = [
        SimpleNamespace(
            id="2",
            score=0.95,
            text=LOCAL_SEARCH_LONG_TEXT,
            metadata={"file_path": "/docs/other-docs/high.txt"},
        )
    ]
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry(), other],
    )
    monkeypatch.setattr("src.core.tools.local_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.local_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    raw = local_search(query=LOCAL_SEARCH_QUERY, use_grep=True)
    assert raw.startswith("[1] other-docs (score=0.950)")
    assert "Source: /docs/other-docs/high.txt" in raw
    assert "x" * 600 + "…" in raw
    assert "[2] my-docs (score=0.400)" in raw
    assert _FakeSearcher.instances[0].calls[0]["use_grep"] is True


def test_local_search_skips_pycache_hits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.hits_by_path[LOCAL_SEARCH_INDEX_PATH] = [
        SimpleNamespace(
            id="1",
            score=0.1,
            text="bytecode",
            metadata={"file_path": "/docs/my-docs/__pycache__/note.cpython-312.pyc"},
        ),
        SimpleNamespace(
            id="2",
            score=0.2,
            text=LOCAL_SEARCH_HIT_TEXT,
            metadata={"file_path": LOCAL_SEARCH_HIT_SOURCE},
        ),
    ]
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.local_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.local_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    assert local_search(query=LOCAL_SEARCH_QUERY, use_grep=False) == (
        f"[1] {LOCAL_SEARCH_INDEX_NAME} (score=0.200)\n"
        f"Source: {LOCAL_SEARCH_HIT_SOURCE}\n"
        f"{LOCAL_SEARCH_HIT_TEXT}"
    )


def test_local_search_skips_failed_indexes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _FakeSearcher.errors_by_path[LOCAL_SEARCH_INDEX_PATH] = RuntimeError("boom")
    monkeypatch.setattr(
        "src.core.tools.local_search.list_indexes",
        lambda: [_index_entry()],
    )
    monkeypatch.setattr("src.core.tools.local_search.LeannSearcher", _FakeSearcher)
    monkeypatch.setattr(
        "src.core.tools.local_search._silence_leann_output",
        lambda **_kwargs: nullcontext(),
    )
    assert local_search(query=LOCAL_SEARCH_QUERY, use_grep=False) == LOCAL_SEARCH_FAILED_TEXT
