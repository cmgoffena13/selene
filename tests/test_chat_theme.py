from pathlib import Path

from src.cli.chat.theme import (
    FOOTER_TEXT_COLOR,
    MAIN_COLOR,
    footer_theme_variables,
    textual_palette,
)

CHAT_CSS = Path("src/cli/chat/chat_app.tcss")


def test_textual_palette_uses_brand_colors_for_truecolor() -> None:
    palette = textual_palette("truecolor")
    assert palette["main"] == MAIN_COLOR


def test_textual_palette_uses_ansi_names_without_truecolor() -> None:
    palette = textual_palette("standard")
    assert palette["main"] == "ansi_white"


def test_footer_theme_variables_use_soft_keys_and_labels() -> None:
    palette = textual_palette("truecolor")
    variables = footer_theme_variables(palette)
    assert variables["footer-key-foreground"] == FOOTER_TEXT_COLOR
    assert variables["footer-description-foreground"] == FOOTER_TEXT_COLOR
    assert variables["footer-background"] == palette["panel"]


def test_session_dropdown_matches_left_padding_to_the_right() -> None:
    css = CHAT_CSS.read_text(encoding="utf-8")
    assert "width: 1fr;\n    padding: 0 0;\n    margin: 1 1 0 1;" in css
    assert "CommandPrompt {\n    background: $surface;\n    height: 5;\n    margin: 1 1 1 1;" in css
    thinking_select_css = (
        "#thinking_select {\n    width: 24;\n    min-width: 24;\n    margin-right: 0;\n}"
    )
    assert thinking_select_css in css
    assert "#new_session" not in css
    assert "#delete_session" not in css
    assert "#session_select {\n    width: 1fr;\n    margin-left: 0;\n    margin-right: 1;\n}" in css
    assert "border: tall $border-blurred;\n    border-left: none;\n    border-right: none;" in css
    assert "border: tall $border;\n    border-left: none;\n    border-right: none;" in css
    assert "#session_select {\n    width: 1fr;\n    margin-left: 0;\n    margin-right: 1;\n}" in css


def test_prompt_keeps_matching_side_margins() -> None:
    css = CHAT_CSS.read_text(encoding="utf-8")
    assert "CommandPrompt {\n    background: $surface;\n    height: 5;\n    margin: 1 1 1 1;" in css


def test_assistant_markdown_keeps_even_bubble_spacing() -> None:
    css = CHAT_CSS.read_text(encoding="utf-8")
    assert "Markdown.bubble_body {\n    padding: 0;\n}" in css
    assert "Markdown.bubble_body MarkdownParagraph {\n    margin: 0;\n}" in css


def test_token_usage_caption_is_dim_under_bubbles() -> None:
    css = CHAT_CSS.read_text(encoding="utf-8")
    usage_css = (
        ".bubble_usage {\n    width: 100%;\n    color: $footer-description-foreground;\n"
        "    text-style: dim;\n    text-align: right;\n    height: auto;\n    padding: 0 1;\n}"
    )
    timestamp_css = (
        ".bubble_timestamp {\n    width: 80%;\n    color: $footer-description-foreground;\n"
        "    text-style: dim;\n    text-align: left;\n    height: auto;\n    padding: 0 1;\n}"
    )
    assert usage_css in css
    assert timestamp_css in css
