NUITKA_BUILD_SCRIPT = ".github/nuitka_build.sh"
STANDALONE_FLAG = "--standalone"
INCLUDE_SRC = "--include-package=src"
INCLUDE_PYPROJECT = "--include-data-files=pyproject.toml=pyproject.toml"
ENTRY_POINT = "src/cli/selene.py"
EXCLUDE_PYTEST = "--nofollow-import-to=pytest"
NOFOLLOW_TORCH = "--nofollow-import-to=torch"
NOFOLLOW_SENTENCE_TRANSFORMERS = "--nofollow-import-to=sentence_transformers"
NOFOLLOW_TRANSFORMERS = "--nofollow-import-to=transformers"
NOFOLLOW_ACCELERATE = "--nofollow-import-to=accelerate"
NOFOLLOW_FUNCTORCH = "--nofollow-import-to=functorch"
NOFOLLOW_MLX = "--nofollow-import-to=mlx"
NOFOLLOW_MLX_LM = "--nofollow-import-to=mlx_lm"
NOINCLUDE_UNITTEST = "--noinclude-unittest-mode=nofollow"
BYTECODE_FAISS_SWIG = "--noinclude-custom-mode=faiss.swigfaiss:bytecode"
BYTECODE_PYMUPDF_MUPDF = "--noinclude-custom-mode=pymupdf.mupdf:bytecode"
BYTECODE_PYMUPDF_EXTRA = "--noinclude-custom-mode=pymupdf.extra:bytecode"
NOFOLLOW_TKINTER = "--nofollow-import-to=tkinter"
INCLUDE_LEANN_IVF = "--include-package=leann_backend_ivf"
INCLUDE_LEANN_IVF_METADATA = "--include-distribution-metadata=leann-backend-ivf"
UNSTRIPPED = "--unstripped"
DIST_DIR_ASSIGN = 'DIST_DIR="dist/selene.dist"'
LINUX_POST_STRIP = 'strip --strip-unneeded "${DIST_DIR}/${OUTPUT_NAME}"'
MACOS_POST_STRIP = 'strip "${DIST_DIR}/${OUTPUT_NAME}"'
MACOS_CODESIGN = 'codesign -s - --force "${DIST_DIR}/${OUTPUT_NAME}"'
WINDOWS_REMOVE_PDB = 'rm -f "${DIST_DIR}"/*.pdb'
STRIP_MUPDF = "libmupdf"
LINUX_PATCHELF_PIN = 'patchelf==0.19.3.0; sys_platform == "linux"'
LINUX_PATCHELF_PATH_EXPORT = 'export PATH="${SCRIPTS_DIR}:${PATH}"'
WORKFLOW_REMOVE_SYSTEM_PATCHELF = "sudo apt-get remove -y patchelf"
WORKFLOW_VERIFY_PATCHELF = "uv run --group dev -- patchelf --version"
NOINCLUDE_LIBMUPDF = "--noinclude-dlls=libmupdf.so.*"
NOINCLUDE_LIBMUPDFCPP = "--noinclude-dlls=libmupdfcpp.so.*"
COPY_PYMUPDF_LIBS = 'cp -f "${lib}" "${DIST_DIR}/'
NO_PREFER_SOURCE_CODE = "--no-prefer-source-code"
WORKFLOW_NUITKA_CACHE_DIR = "NUITKA_CACHE_DIR"
WORKFLOW_CACHE_PATH = ".nuitka-cache"
WORKFLOW_TAG_ONLY = "tags:"
WORKFLOW_NO_MAIN_BRANCH = "branches:"
DEV_GROUP_RUN = "uv run --group dev -- nuitka"
DIST_DIR = "selene.dist"
NUITKA_MIN_VERSION = "nuitka>=4.4.3"
TORCH_OVERRIDE = "torch; sys_platform == 'never'"
NUITKA_EXCLUDE_NEWER_EXEMPT = "nuitka = false"
