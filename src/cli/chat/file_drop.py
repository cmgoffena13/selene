import shlex
from pathlib import Path
from urllib.parse import unquote, urlparse


def _decode_token(token: str) -> str:
    decoded = token
    parsed = urlparse(token)
    if parsed.scheme == "file" and parsed.netloc in {"", "localhost"}:
        decoded = unquote(parsed.path)
    return decoded


def _existing_absolute_path(token: str) -> str | None:
    path = Path(_decode_token(token))
    return str(path) if path.is_absolute() and path.exists() else None


def dropped_paths_from_paste(text: str) -> list[str]:
    paths: list[str] = []
    try:
        tokens = shlex.split(text, comments=False)
    except ValueError:
        tokens = []
    accepted = bool(tokens)
    for token in tokens:
        path = _existing_absolute_path(token)
        if path is None:
            accepted = False
            break
        paths.append(path)
    return paths if accepted else []


def format_dropped_paths(paths: list[str]) -> str:
    return " ".join(f'@"{path.replace(chr(34), chr(92) + chr(34))}"' for path in paths)


def spaced_file_drop_insertion(before: str, after: str, insertion: str) -> str:
    prefix = " " if before and not before[-1].isspace() else ""
    suffix = " " if after and not after[0].isspace() else ""
    return f"{prefix}{insertion}{suffix}"


def rewritten_file_drop_text(text: str) -> str | None:
    rewritten: str | None = None
    starts = [0, *[index + 1 for index, char in enumerate(text) if char.isspace()]]
    for start in starts:
        paths = dropped_paths_from_paste(text[start:])
        if paths:
            rewritten = text[:start] + format_dropped_paths(paths)
            break
    return rewritten
