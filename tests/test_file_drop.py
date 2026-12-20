from pathlib import Path

from src.cli.chat.file_drop import (
    dropped_paths_from_paste,
    format_dropped_paths,
    rewritten_file_drop_text,
    spaced_file_drop_insertion,
)
from tests.fixtures.chat import (
    FILE_DROP_MISSING_PATH,
    FILE_DROP_PROSE,
    FILE_DROP_QUOTE_NAME,
    FILE_DROP_RELATIVE_PATH,
    FILE_DROP_SECOND_NAME,
    FILE_DROP_SPACED_NAME,
    FILE_DROP_TYPED_PREFIX,
    FILE_DROP_TYPED_SUFFIX,
)


def _write_file(directory: Path, name: str) -> Path:
    path = directory / name
    path.write_text("note", encoding="utf-8")
    return path


def test_dropped_paths_from_paste_unescapes_spaces(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SPACED_NAME)
    escaped = str(path).replace(" ", "\\ ")
    assert dropped_paths_from_paste(escaped) == [str(path)]


def test_dropped_paths_from_paste_accepts_quoted_paths(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SPACED_NAME)
    assert dropped_paths_from_paste(f"'{path}'") == [str(path)]
    assert dropped_paths_from_paste(f'"{path}"') == [str(path)]


def test_dropped_paths_from_paste_decodes_file_uri(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SPACED_NAME)
    assert dropped_paths_from_paste(path.as_uri()) == [str(path)]
    localhost_uri = path.as_uri().replace("file://", "file://localhost", 1)
    assert dropped_paths_from_paste(localhost_uri) == [str(path)]


def test_dropped_paths_from_paste_ignores_trailing_space(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    assert dropped_paths_from_paste(f"{path} ") == [str(path)]


def test_dropped_paths_from_paste_accepts_multiple_files(tmp_path: Path) -> None:
    first = _write_file(tmp_path, FILE_DROP_SPACED_NAME)
    second = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    paste = f"{str(first).replace(' ', '\\ ')} {second}"
    assert dropped_paths_from_paste(paste) == [str(first), str(second)]


def test_dropped_paths_from_paste_accepts_existing_directory(tmp_path: Path) -> None:
    assert dropped_paths_from_paste(str(tmp_path)) == [str(tmp_path)]


def test_dropped_paths_from_paste_rejects_missing_path() -> None:
    assert dropped_paths_from_paste(FILE_DROP_MISSING_PATH) == []


def test_dropped_paths_from_paste_rejects_prose() -> None:
    assert dropped_paths_from_paste(FILE_DROP_PROSE) == []


def test_dropped_paths_from_paste_rejects_relative_path() -> None:
    assert dropped_paths_from_paste(FILE_DROP_RELATIVE_PATH) == []


def test_dropped_paths_from_paste_rejects_mixed_path_and_words(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    assert dropped_paths_from_paste(f"{path} {FILE_DROP_PROSE}") == []


def test_format_dropped_paths_wraps_absolute_paths(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    assert format_dropped_paths([str(path)]) == f'@"{path}"'


def test_format_dropped_paths_escapes_quotes_in_path(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_QUOTE_NAME)
    escaped = str(path).replace('"', '\\"')
    assert format_dropped_paths([str(path)]) == f'@"{escaped}"'


def test_format_dropped_paths_joins_multiple_tokens(tmp_path: Path) -> None:
    first = _write_file(tmp_path, FILE_DROP_SPACED_NAME)
    second = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    assert format_dropped_paths([str(first), str(second)]) == f'@"{first}" @"{second}"'


def test_rewritten_file_drop_text_wraps_typed_absolute_path(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    assert rewritten_file_drop_text(str(path)) == f'@"{path}"'
    assert rewritten_file_drop_text(f"{path} ") == f'@"{path}"'


def test_rewritten_file_drop_text_wraps_typed_path_after_prompt_text(tmp_path: Path) -> None:
    path = _write_file(tmp_path, FILE_DROP_SECOND_NAME)
    assert rewritten_file_drop_text(f"{FILE_DROP_TYPED_PREFIX}{path}") == (
        f'{FILE_DROP_TYPED_PREFIX}@"{path}"'
    )


def test_rewritten_file_drop_text_leaves_prose_unchanged() -> None:
    assert rewritten_file_drop_text(FILE_DROP_PROSE) is None
    assert rewritten_file_drop_text(FILE_DROP_RELATIVE_PATH) is None


def test_spaced_file_drop_insertion_adds_spaces_beside_existing_text() -> None:
    insertion = '@"/tmp/note.txt"'
    assert spaced_file_drop_insertion("", "", insertion) == insertion
    assert spaced_file_drop_insertion(FILE_DROP_TYPED_PREFIX, "", insertion) == insertion
    assert spaced_file_drop_insertion("see", FILE_DROP_TYPED_SUFFIX, insertion) == f" {insertion}"
    assert spaced_file_drop_insertion("see", "please", insertion) == f" {insertion} "
    assert spaced_file_drop_insertion("see ", " please", insertion) == insertion
