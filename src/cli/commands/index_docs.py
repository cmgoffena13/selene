from src.core.indexes.builder import build_index


def index_docs(directory: str) -> None:
    try:
        entry = build_index(directory)
    except (ValueError, NotADirectoryError) as exc:
        raise SystemExit(str(exc)) from exc
    print(f"Indexed '{entry.name}' at {entry.path}")
