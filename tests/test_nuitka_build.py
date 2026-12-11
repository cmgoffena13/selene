from pathlib import Path

from tests.fixtures.nuitka_build import (
    DEV_GROUP_RUN,
    ENTRY_POINT,
    EXCLUDE_PYTEST,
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


def test_nuitka_build_runs_nuitka_from_the_dev_group() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert DEV_GROUP_RUN in script
