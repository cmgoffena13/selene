from pathlib import Path

from src.cli.chat.attach import append_file_to_prompt, extract_file_path
from tests.fixtures.chat import ATTACH_BODY, ATTACH_NAME, FIRST_PROMPT, LONG_PASTE


def test_extract_file_path_accepts_an_existing_file(tmp_path: Path) -> None:
    target = tmp_path / ATTACH_NAME
    target.write_text(ATTACH_BODY, encoding="utf-8")
    assert extract_file_path(str(target)) == target.resolve()


def test_extract_file_path_accepts_a_file_url(tmp_path: Path) -> None:
    target = tmp_path / ATTACH_NAME
    target.write_text(ATTACH_BODY, encoding="utf-8")
    assert extract_file_path(target.as_uri()) == target.resolve()


def test_extract_file_path_ignores_a_missing_path(tmp_path: Path) -> None:
    assert extract_file_path(str(tmp_path / ATTACH_NAME)) is None


def test_extract_file_path_ignores_a_long_paste(tmp_path: Path) -> None:
    target = tmp_path / ATTACH_NAME
    target.write_text(ATTACH_BODY, encoding="utf-8")
    assert extract_file_path(LONG_PASTE) is None


def test_append_file_to_prompt_wraps_the_file_body(tmp_path: Path) -> None:
    target = tmp_path / ATTACH_NAME
    wrapped = append_file_to_prompt(FIRST_PROMPT, target, ATTACH_BODY)
    expected = f"{FIRST_PROMPT}\n\n<file name={ATTACH_NAME}><content>{ATTACH_BODY}</content></file>"
    assert wrapped == expected
