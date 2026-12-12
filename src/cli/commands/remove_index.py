from src.core.indexes.registry import remove_index as unregister_index


def remove_index(name: str) -> None:
    try:
        entry = unregister_index(name)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print(f"Removed '{entry.name}'")
