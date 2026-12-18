#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo 'Requires native Apple Silicon macOS.'; exit 1; }
mkdir -p .runtime
export UV_INSTALL_DIR="$PWD/.runtime/bin"
export UV_PYTHON_INSTALL_DIR="$PWD/.runtime/python"
export UV_CACHE_DIR="$PWD/.runtime/cache"
export PATH="$UV_INSTALL_DIR:$PATH"
if [[ ! -x "$UV_INSTALL_DIR/uv" ]]; then
  curl -LsSf https://astral.sh/uv/install.sh -o .runtime/install-uv.sh
  UV_NO_MODIFY_PATH=1 sh .runtime/install-uv.sh
fi
uv python install 3.12
uv venv --python 3.12 --allow-existing .venv
.venv/bin/python install.py
uv pip sync --python .venv/bin/python requirements.lock
.venv/bin/python .runtime/MOSS-Image/comfyui/install.py --comfy-root .runtime/ComfyUI
printf '\nReady. Double-click Start.command or run bash Start.command\n'
