from pathlib import Path

from tests.fixtures.nuitka_build import (
    BYTECODE_FAISS_SWIG,
    BYTECODE_PYMUPDF_EXTRA,
    BYTECODE_PYMUPDF_MUPDF,
    COPY_PYMUPDF_LIBS,
    DEV_GROUP_RUN,
    DIST_DIR,
    DIST_DIR_ASSIGN,
    ENTRY_POINT,
    EXCLUDE_PYTEST,
    INCLUDE_LEANN_IVF,
    INCLUDE_LEANN_IVF_METADATA,
    INCLUDE_PYPROJECT,
    INCLUDE_SRC,
    LINUX_PATCHELF_PATH_EXPORT,
    LINUX_PATCHELF_PIN,
    LINUX_POST_STRIP,
    MACOS_CODESIGN,
    MACOS_POST_STRIP,
    NO_PREFER_SOURCE_CODE,
    NOFOLLOW_ACCELERATE,
    NOFOLLOW_FUNCTORCH,
    NOFOLLOW_MLX,
    NOFOLLOW_MLX_LM,
    NOFOLLOW_SENTENCE_TRANSFORMERS,
    NOFOLLOW_TKINTER,
    NOFOLLOW_TORCH,
    NOFOLLOW_TRANSFORMERS,
    NOINCLUDE_LIBMUPDF,
    NOINCLUDE_LIBMUPDFCPP,
    NOINCLUDE_UNITTEST,
    NUITKA_BUILD_SCRIPT,
    NUITKA_EXCLUDE_NEWER_EXEMPT,
    NUITKA_MIN_VERSION,
    STANDALONE_FLAG,
    STRIP_MUPDF,
    TORCH_OVERRIDE,
    UNSTRIPPED,
    WINDOWS_REMOVE_PDB,
    WORKFLOW_CACHE_ARTIFACT,
    WORKFLOW_CACHE_LOCK_HASH,
    WORKFLOW_CACHE_PATH,
    WORKFLOW_CACHE_RUN_ID,
    WORKFLOW_CACHE_SHA,
    WORKFLOW_NO_MAIN_BRANCH,
    WORKFLOW_NUITKA_CACHE_DIR,
    WORKFLOW_RELEASE_ARTIFACT_PATTERN,
    WORKFLOW_REMOVE_SYSTEM_PATCHELF,
    WORKFLOW_TAG_ONLY,
    WORKFLOW_VERIFY_PATCHELF,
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


def test_nuitka_build_nofollows_torch_stack() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert NOFOLLOW_TORCH in script
    assert NOFOLLOW_FUNCTORCH in script
    assert NOFOLLOW_SENTENCE_TRANSFORMERS in script
    assert NOFOLLOW_TRANSFORMERS in script
    assert NOFOLLOW_ACCELERATE in script
    assert NOFOLLOW_MLX in script
    assert NOFOLLOW_MLX_LM in script


def test_nuitka_build_nofollows_unittest() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert NOINCLUDE_UNITTEST in script


def test_nuitka_build_bytecodes_heavy_wrappers() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert BYTECODE_FAISS_SWIG in script
    assert BYTECODE_PYMUPDF_MUPDF in script
    assert BYTECODE_PYMUPDF_EXTRA in script
    assert "--nofollow-import-to=faiss" not in script
    assert "--nofollow-import-to=pymupdf" not in script


def test_nuitka_build_nofollows_tkinter() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert NOFOLLOW_TKINTER in script


def test_nuitka_build_includes_leann_ivf_backend() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert INCLUDE_LEANN_IVF in script
    assert INCLUDE_LEANN_IVF_METADATA in script


def test_nuitka_build_skips_strip_for_broken_shared_libs() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert UNSTRIPPED in script


def test_nuitka_build_strips_release_binary_after_unstripped_link() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    nuitka_at = script.index(DEV_GROUP_RUN)
    assert DIST_DIR_ASSIGN in script
    assert script.index(LINUX_POST_STRIP) > nuitka_at
    assert script.index(MACOS_POST_STRIP) > nuitka_at
    assert script.index(WINDOWS_REMOVE_PDB) > nuitka_at
    assert script.index(MACOS_CODESIGN) > script.index(MACOS_POST_STRIP)
    assert f"strip --strip-unneeded {STRIP_MUPDF}" not in script
    assert f'strip "${{DIST_DIR}}/{STRIP_MUPDF}' not in script


def test_pyproject_pins_linux_patchelf_away_from_buggy_018() -> None:
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    workflow = Path(".github/workflows/build-release.yml").read_text(encoding="utf-8")
    assert LINUX_PATCHELF_PIN in pyproject
    assert LINUX_PATCHELF_PATH_EXPORT in script
    assert WORKFLOW_REMOVE_SYSTEM_PATCHELF in workflow
    assert WORKFLOW_VERIFY_PATCHELF in workflow


def test_nuitka_build_avoids_patchelf_on_pymupdf_libs() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert NOINCLUDE_LIBMUPDF in script
    assert NOINCLUDE_LIBMUPDFCPP in script
    assert COPY_PYMUPDF_LIBS in script


def test_pyproject_upgrades_nuitka_and_overrides_torch() -> None:
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")
    assert NUITKA_MIN_VERSION in pyproject
    assert TORCH_OVERRIDE in pyproject
    assert NUITKA_EXCLUDE_NEWER_EXEMPT in pyproject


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


def test_nuitka_build_prefers_extension_modules_over_source() -> None:
    script = Path(NUITKA_BUILD_SCRIPT).read_text(encoding="utf-8")
    assert NO_PREFER_SOURCE_CODE in script


def test_release_workflow_persists_nuitka_compiler_cache() -> None:
    workflow = Path(".github/workflows/build-release.yml").read_text(encoding="utf-8")
    release_block = workflow.split("release:", 1)[1]
    assert WORKFLOW_NUITKA_CACHE_DIR in workflow
    assert WORKFLOW_CACHE_PATH in workflow
    assert WORKFLOW_CACHE_ARTIFACT in workflow
    assert WORKFLOW_CACHE_SHA not in workflow
    assert WORKFLOW_CACHE_RUN_ID not in workflow
    assert WORKFLOW_CACHE_LOCK_HASH not in workflow
    assert "actions/cache" not in workflow
    assert WORKFLOW_RELEASE_ARTIFACT_PATTERN in release_block


def test_release_workflow_only_runs_on_tags() -> None:
    workflow = Path(".github/workflows/build-release.yml").read_text(encoding="utf-8")
    on_block = workflow.split("jobs:", 1)[0]
    assert WORKFLOW_TAG_ONLY in on_block
    assert WORKFLOW_NO_MAIN_BRANCH not in on_block
