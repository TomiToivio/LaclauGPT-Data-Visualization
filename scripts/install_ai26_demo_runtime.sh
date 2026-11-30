#!/usr/bin/env bash
# Install only the pinned public runtime, not editable/open-range dependencies.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
python3.12 -c 'import platform,sys; assert sys.platform == "linux" and platform.machine() == "x86_64"'
sha256sum --check deploy/ai26-demo-pyproject.sha256
test -s deploy/ai26-demo-linux-py312.lock
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r deploy/ai26-demo-linux-py312.lock
.venv/bin/python -m pip check
PYTHONPATH=src .venv/bin/python -c 'import laclaugpt_visualization.ai26_dashboard'
