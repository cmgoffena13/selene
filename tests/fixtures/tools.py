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
