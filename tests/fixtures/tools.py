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
    "[1] Night Falls\nURL: https://example.com/night\nDate: 2026-01-01\nThe night is quiet."
)
FORMATTED_SEARCH_TEXT_UNKNOWN_DATE = (
    "[1] Night Falls\nURL: https://example.com/night\nDate: unknown\nThe night is quiet."
)
LOCAL_SEARCH_NAME = "local_search"
LOCAL_SEARCH_QUERY = "local documents"
LOCAL_SEARCH_INDEX_NAME = "my-docs"
LOCAL_SEARCH_INDEX_PATH = "/indexes/my-docs/documents.leann"
LOCAL_SEARCH_DOCS_DIR = "/docs/my-docs"
LOCAL_SEARCH_HIT_ID = "0"
LOCAL_SEARCH_HIT_SCORE = 0.91
LOCAL_SEARCH_HIT_TEXT = "Selene indexes local documents."
LOCAL_SEARCH_HIT_SOURCE = "/docs/my-docs/note.txt"
LOCAL_SEARCH_LONG_TEXT = "x" * 650
LOCAL_SEARCH_FAILED_TEXT = f"Local search failed:\n{LOCAL_SEARCH_INDEX_NAME}: boom"
FORMATTED_LOCAL_SEARCH_TEXT = (
    f"[1] {LOCAL_SEARCH_INDEX_NAME} (score={LOCAL_SEARCH_HIT_SCORE:.3f})\n"
    f"Source: {LOCAL_SEARCH_HIT_SOURCE}\n"
    f"{LOCAL_SEARCH_HIT_TEXT}"
)
