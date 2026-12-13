#!/usr/bin/env bash
set -euo pipefail

JOBS="${NUITKA_JOBS:-}"
if [[ -z "${JOBS}" ]]; then
  JOBS="$(getconf _NPROCESSORS_ONLN 2>/dev/null || true)"
fi
if [[ -z "${JOBS}" ]]; then
  JOBS="$(sysctl -n hw.ncpu 2>/dev/null || true)"
fi
if [[ -z "${JOBS}" || ! "${JOBS}" =~ ^[0-9]+$ ]]; then
  JOBS=4
fi

OUTPUT_NAME="selene"
if [[ "${OS:-}" == "Windows_NT" || "${RUNNER_OS:-}" == "Windows" ]]; then
  OUTPUT_NAME="selene.exe"
fi

uv run --group dev -- nuitka \
  --standalone \
  --lto=no \
  --unstripped \
  --jobs="${JOBS}" \
  --assume-yes-for-downloads \
  src/cli/selene.py \
  --output-filename="${OUTPUT_NAME}" \
  --python-flag="no_warnings" \
  --include-package=src \
  --include-package-data=src \
  --include-package=leann_backend_ivf \
  --include-distribution-metadata=leann-backend-ivf \
  --nofollow-import-to=pytest \
  --nofollow-import-to=tkinter \
  --nofollow-import-to=torch \
  --nofollow-import-to=functorch \
  --nofollow-import-to=sentence_transformers \
  --nofollow-import-to=transformers \
  --nofollow-import-to=accelerate \
  --nofollow-import-to=mlx \
  --nofollow-import-to=mlx_lm \
  --noinclude-unittest-mode=nofollow \
  --noinclude-IPython-mode=nofollow \
  --noinclude-custom-mode=faiss.swigfaiss:bytecode \
  --noinclude-custom-mode=pymupdf.mupdf:bytecode \
  --noinclude-custom-mode=pymupdf.extra:bytecode \
  --include-data-files=pyproject.toml=pyproject.toml \
  --output-dir=dist/
