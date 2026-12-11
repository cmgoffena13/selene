from pathlib import Path

from tests.fixtures.nuitka_build import (
    DEV_GROUP_RUN,
    DIST_DIR,
    ENTRY_POINT,
    EXCLUDE_PYTEST,
    INCLUDE_PYPROJECT,
    INCLUDE_SRC,
    NUITKA_BUILD_SCRIPT,
    STANDALONE_FLAG,
)


def test_nuitka_build_uses_standalone() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert STANDALONE_FLAG in script
    assert "--onefile" not in script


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


def test_release_workflow_zips_standalone_dist() -> None:
    workflow = Path(".github/workflows/build-release.yml").read_text(encoding="utf-8")
    assert f"dist/{DIST_DIR}/selene" in workflow
    assert f"dist/{DIST_DIR}/*" in workflow
    assert "zip -r ../" in workflow
    assert "cd dist && zip -r" not in workflow
    assert "dist/selene.exe" not in workflow
