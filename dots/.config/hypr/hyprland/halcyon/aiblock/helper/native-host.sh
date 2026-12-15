#!/bin/sh
# Launched by Firefox (native messaging). stdout is the protocol channel: keep it clean.
AIBLOCK_HOME="${AIBLOCK_HOME:-$HOME/.local/share/aiblock}"
"$AIBLOCK_HOME/helper/setup.sh" >/dev/null 2>&1 </dev/null || exit 1
export PYTHONPATH="$AIBLOCK_HOME/helper"
exec "$AIBLOCK_HOME/venv/bin/python" -m aiblock.native_host
