#!/bin/sh
# One-time bootstrap: venv + NudeNet + PyTorch + the AI-image model. Safe to run repeatedly.
set -eu
AIBLOCK_HOME="${AIBLOCK_HOME:-$HOME/.local/share/aiblock}"
VENV="$AIBLOCK_HOME/venv"
LOG="$AIBLOCK_HOME/setup.log"
MODEL="${AIBLOCK_AI_MODEL:-Ateeqq/ai-vs-human-image-detector}"
# CPU wheels by default (~200 MB instead of several GB). For the GPU path set e.g.
# AIBLOCK_TORCH_INDEX=https://download.pytorch.org/whl/cu126 before first run.
TORCH_INDEX="${AIBLOCK_TORCH_INDEX:-https://download.pytorch.org/whl/cpu}"
PY="${AIBLOCK_PYTHON:-python3}"

mkdir -p "$AIBLOCK_HOME"
exec 9>"$AIBLOCK_HOME/setup.lock"
flock 9   # the daemon and the Firefox host may both try at once
[ -f "$VENV/.aiblock-ok" ] && exit 0

note() { command -v notify-send >/dev/null 2>&1 && notify-send -a aiblock "aiblock" "$1" || true; echo "$1" >>"$LOG"; }
note "First run: installing NudeNet, PyTorch and the AI-image model (a few minutes)…"
{
  "$PY" -m venv "$VENV"
  "$VENV/bin/pip" install -U pip
  "$VENV/bin/pip" install torch --index-url "$TORCH_INDEX"
  "$VENV/bin/pip" install -r "$AIBLOCK_HOME/helper/requirements.txt"
  PYTHONPATH="$AIBLOCK_HOME/helper" "$VENV/bin/python" -m aiblock.prefetch "$MODEL"
} >>"$LOG" 2>&1 || { note "Setup failed, see $LOG"; exit 1; }
touch "$VENV/.aiblock-ok"
note "aiblock is ready."
