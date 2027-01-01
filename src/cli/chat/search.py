from collections.abc import Sequence

from textual.widget import Widget
from textual.widgets import Input

CHAT_SEARCH_INPUT_ID = "chat_search"
CHAT_SEARCH_ROW_ID = "chat_search_row"
CHAT_SEARCH_HIT_CLASS = "search_hit"
CHAT_SEARCH_PLACEHOLDER = "Find"


def matching_row_indexes(texts: Sequence[str], query: str) -> list[int]:
    needle = query.casefold().strip()
    indexes: list[int] = []
    if needle:
        indexes = [index for index, text in enumerate(texts) if needle in text.casefold()]
    return indexes


def visible_widget_text(widget: Widget) -> str:
    chunks: list[str] = []
    children = list(widget.children)
    if children:
        for child in children:
            text = visible_widget_text(child)
            if text:
                chunks.append(text)
    else:
        height = widget.size.height
        if height > 0:
            lines = [
                "".join(segment.text for segment in widget.render_line(line_index)).rstrip()
                for line_index in range(height)
            ]
            rendered = "\n".join(lines).strip()
        else:
            visual = widget.render()
            rendered = str(getattr(visual, "plain", visual)).strip()
        if rendered:
            chunks.append(rendered)
    return "\n".join(chunks)


class ChatSearchInput(Input):
    def __init__(self) -> None:
        super().__init__(
            placeholder=CHAT_SEARCH_PLACEHOLDER,
            id=CHAT_SEARCH_INPUT_ID,
        )
