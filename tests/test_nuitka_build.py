from pathlib import Path

from tests.fixtures.nuitka_build import (
    DISABLE_TK_PLUGIN,
    ENTRY_POINT,
    EXCLUDE_PYTEST,
    EXCLUDE_TKINTER,
    EXCLUDE_TKINTER_INTERNAL,
    INCLUDE_PYPROJECT,
    INCLUDE_SRC,
    NUITKA_BUILD_SCRIPT,
    ONEFILE_FLAG,
)


def test_nuitka_build_uses_onefile() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert ONEFILE_FLAG in script


def test_nuitka_build_includes_src_and_pyproject() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert INCLUDE_SRC in script
    assert INCLUDE_PYPROJECT in script
    assert ENTRY_POINT in script


def test_nuitka_build_excludes_pytest() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert EXCLUDE_PYTEST in script


def test_nuitka_build_omits_tkinter_nofollow() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert EXCLUDE_TKINTER not in script
    assert EXCLUDE_TKINTER_INTERNAL not in script
    assert DISABLE_TK_PLUGIN not in script
