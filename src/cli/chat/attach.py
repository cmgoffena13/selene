from pathlib import Path
from urllib.parse import unquote, urlparse

MAX_PROMPT_AS_PATH_CHARS = 4096


def extract_file_path(raw: str) -> Path | None:
    text = raw.strip().strip("'\"")
    path: Path | None = None
    if text and len(text) <= MAX_PROMPT_AS_PATH_CHARS:
        if text.startswith("file://"):
            text = unquote(urlparse(text).path)
        candidate = Path(text).expanduser()
        try:
            if candidate.is_file():
                path = candidate.resolve()
        except OSError:
            path = None
    return path


def append_file_to_prompt(prompt: str, file_path: Path, content: str) -> str:
    block = f"<file name={file_path.name}><content>{content}</content></file>"
    return f"{prompt}\n\n{block}"
