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
  --jobs="${JOBS}" \
  --assume-yes-for-downloads \
  src/cli/selene.py \
  --output-filename="${OUTPUT_NAME}" \
  --python-flag="no_warnings" \
  --include-package=src \
  --include-package-data=src \
  --nofollow-import-to=pytest \
  --noinclude-unittest-mode=warning \
  --noinclude-IPython-mode=nofollow \
  --include-data-files=pyproject.toml=pyproject.toml \
  --output-dir=dist/
