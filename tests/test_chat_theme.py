from pathlib import Path

from src.cli.chat.theme import MAIN_COLOR, textual_palette

CHAT_CSS = Path("src/cli/chat/chat_app.tcss")


def test_textual_palette_uses_brand_colors_for_truecolor() -> None:
    palette = textual_palette("truecolor")
    assert palette["main"] == MAIN_COLOR


def test_textual_palette_uses_ansi_names_without_truecolor() -> None:
    palette = textual_palette("standard")
    assert palette["main"] == "ansi_white"


def test_assistant_markdown_keeps_even_bubble_spacing() -> None:
    css = CHAT_CSS.read_text(encoding="utf-8")
    assert "Markdown.bubble_body {\n    padding: 0;\n}" in css
    assert "Markdown.bubble_body MarkdownParagraph {\n    margin: 0;\n}" in css
