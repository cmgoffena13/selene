TAVILY_API_KEY = "tvly-test-key"
WEB_SEARCH_NAME = "web_search"
WEB_SEARCH_QUERY = "elder scrolls"
WEB_SEARCH_TOPIC = "general"
WEB_SEARCH_TIME_RANGE = "week"
WEB_SEARCH_MAX_RESULTS = 3
TAVILY_RAW_RESULTS = [
    {
        "title": "Night Falls",
        "url": "https://example.com/night",
        "content": "The night is quiet.",
        "published_date": "2026-01-01",
    }
]
TAVILY_RAW_RESULTS_NULL_DATE = [
    {
        "title": "Night Falls",
        "url": "https://example.com/night",
        "content": "The night is quiet.",
        "published_date": None,
    }
]
EMPTY_SEARCH_TEXT = "No search results."
FORMATTED_SEARCH_TEXT = (
    "Source: https://example.com/night\nTitle: Night Falls\nDate: 2026-01-01\n"
    "Content: The night is quiet."
)
FORMATTED_SEARCH_TEXT_UNKNOWN_DATE = (
    "Source: https://example.com/night\nTitle: Night Falls\nDate: unknown\n"
    "Content: The night is quiet."
)
KNOWLEDGE_SEARCH_NAME = "knowledge_search"
KNOWLEDGE_SEARCH_QUERY = "local documents"
KNOWLEDGE_SEARCH_INDEX_NAME = "my-docs"
KNOWLEDGE_SEARCH_INDEX_PATH = "/indexes/my-docs/documents.leann"
KNOWLEDGE_SEARCH_DOCS_DIR = "/docs/my-docs"
KNOWLEDGE_SEARCH_HIT_ID = "0"
KNOWLEDGE_SEARCH_HIT_SCORE = 0.91
KNOWLEDGE_SEARCH_HIT_TEXT = "Selene indexes local documents."
KNOWLEDGE_SEARCH_HIT_SOURCE = "/docs/my-docs/note.txt"
KNOWLEDGE_SEARCH_LONG_TEXT = "x" * 650
KNOWLEDGE_SEARCH_FAILED_TEXT = f"Knowledge search failed:\n{KNOWLEDGE_SEARCH_INDEX_NAME}: boom"
FORMATTED_KNOWLEDGE_SEARCH_TEXT = (
    f"Source: {KNOWLEDGE_SEARCH_HIT_SOURCE}\n"
    f"Similarity Score: {KNOWLEDGE_SEARCH_HIT_SCORE:.3f}\n"
    f"Content: {KNOWLEDGE_SEARCH_HIT_TEXT}"
)
