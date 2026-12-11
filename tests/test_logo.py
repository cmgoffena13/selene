from pathlib import Path

from tests.fixtures.logo import (
    CENTER_ANCHOR,
    CENTER_X,
    LOGO_LINE_WIDTH,
    LOGO_PATH,
    PADDED_LOGO_LINES,
    README_BADGES_START,
    README_CENTER,
    README_CENTERED_NOTE,
    README_LOGO_END,
    README_LOGO_SRC,
    README_MARKDOWN_NOTE,
    README_PATH,
    README_QUOTE,
    SQLPARSE_LOGO_X,
    VIEWBOX_WIDTH,
)


def test_readme_logo_markup_is_centered() -> None:
    readme = Path(README_PATH).read_text(encoding="utf-8")
    assert README_CENTER in readme
    assert README_LOGO_SRC in readme


def test_readme_quote_is_markdown_note_above_badges() -> None:
    readme = Path(README_PATH).read_text(encoding="utf-8")
    assert README_QUOTE in readme
    assert README_MARKDOWN_NOTE in readme
    assert README_CENTERED_NOTE in readme
    assert readme.index(README_LOGO_END) < readme.index(README_MARKDOWN_NOTE)
    assert readme.index(README_MARKDOWN_NOTE) < readme.index(README_BADGES_START)


def test_logo_svg_is_centered_in_viewbox() -> None:
    logo = Path(LOGO_PATH).read_text(encoding="utf-8")
    assert VIEWBOX_WIDTH in logo
    assert SQLPARSE_LOGO_X not in logo
    assert CENTER_ANCHOR in logo
    assert CENTER_X in logo
    assert all(len(line) == LOGO_LINE_WIDTH for line in PADDED_LOGO_LINES)
    assert all(line in logo for line in PADDED_LOGO_LINES)
