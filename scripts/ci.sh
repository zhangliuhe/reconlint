#!/usr/bin/env bash
# 通用 CI 脚本：本地、Gitee Go、GitHub Actions 都可调用。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! command -v uv >/dev/null 2>&1; then
  echo "未找到 uv，请先安装：https://docs.astral.sh/uv/"
  exit 1
fi

if [ ! -d .venv ]; then
  uv venv --python 3.11
fi

uv pip install --python .venv/bin/python -e ".[dev]"

echo "==> ruff"
.venv/bin/ruff check .

echo "==> pytest"
.venv/bin/pytest

echo "==> demo"
.venv/bin/reconlint demo --out-dir "${TMPDIR:-/tmp}/reconlint-demo"

echo "CI 通过"
