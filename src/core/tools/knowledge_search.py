import structlog
from leann import LeannSearcher
from pydantic import BaseModel
from thoughtflow import TOOL

from src.core.indexes.builder import _ensure_ivf_backend, _silence_leann_output
from src.core.indexes.registry import list_indexes
from src.settings import config

logger = structlog.getLogger(__name__)

KNOWLEDGE_SEARCH_DESCRIPTION = "Semantic search across the user's local knowledge base."
KNOWLEDGE_SEARCH_TOP_K = 5
KNOWLEDGE_SEARCH_FETCH_K = 25
KNOWLEDGE_SEARCH_SNIPPET_CHARS = 600


class KnowledgeSearchArgs(BaseModel):
    query: str


class KnowledgeSearchHit(BaseModel):
    index: str
    score: float
    text: str
    source: str


def _hit_source(metadata: object) -> str:
    source = "unknown"
    if isinstance(metadata, dict):
        for key in ("file_path", "file_name", "source"):
            value = metadata.get(key)
            if isinstance(value, str) and value:
                source = value
                break
    return source


def _is_noise_source(source: str) -> bool:
    return "__pycache__" in source or source.endswith((".pyc", ".pyo"))


def _snippet(text: object) -> str:
    snippet = str(text or "").strip()
    if len(snippet) > KNOWLEDGE_SEARCH_SNIPPET_CHARS:
        snippet = snippet[:KNOWLEDGE_SEARCH_SNIPPET_CHARS] + "…"
    return snippet


def _format_knowledge_results(rows: list[KnowledgeSearchHit]) -> str:
    result: str
    if not rows:
        result = "No search results."
    else:
        blocks = []
        for index, row in enumerate(rows):
            blocks.append(
                "\n".join(
                    [
                        f"[{index + 1}] {row.index} (score={row.score:.3f})",
                        f"Source: {row.source}",
                        row.text,
                    ]
                )
            )
        result = "\n\n".join(blocks)
    return result


def knowledge_search(**kwargs: object) -> str:
    args = KnowledgeSearchArgs.model_validate(kwargs)
    query = args.query.strip()
    hits: list[KnowledgeSearchHit] = []
    errors: list[str] = []
    if query:
        _ensure_ivf_backend()
        for entry in list_indexes():
            try:
                with _silence_leann_output(show_progress=False):
                    searcher = LeannSearcher(
                        entry.path,
                        enable_warmup=False,
                        recompute_embeddings=False,
                        use_daemon=False,
                    )
                    found = searcher.search(
                        query,
                        top_k=KNOWLEDGE_SEARCH_FETCH_K,
                    )
            except Exception as exc:  # noqa: BLE001
                message = str(exc)
                logger.warning(
                    "Knowledge search index failed",
                    index=entry.name,
                    error=message,
                )
                errors.append(f"{entry.name}: {message}")
                continue
            for hit in found:
                source = _hit_source(getattr(hit, "metadata", {}))
                if _is_noise_source(source):
                    continue
                hits.append(
                    KnowledgeSearchHit(
                        index=entry.name,
                        score=float(getattr(hit, "score", 0.0)),
                        text=_snippet(getattr(hit, "text", "")),
                        source=source,
                    )
                )
        hits.sort(key=lambda item: item.score)
        hits = hits[:KNOWLEDGE_SEARCH_TOP_K]
    result: str
    if not hits and errors:
        result = "Knowledge search failed:\n" + "\n".join(errors)
    else:
        result = _format_knowledge_results(hits)
    logger.debug("Knowledge search result", result=result)
    return result


def get_knowledge_search_tool() -> TOOL | None:
    tool: TOOL | None
    if not config.OLLAMA_EMBEDDING_MODEL or not list_indexes():
        tool = None
    else:
        tool = TOOL(
            name="knowledge_search",
            description=KNOWLEDGE_SEARCH_DESCRIPTION,
            parameters=KnowledgeSearchArgs.model_json_schema(),
            fn=knowledge_search,
        )
    return tool
