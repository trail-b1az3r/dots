#!/bin/sh
# Started by the Hyprland plugin (plugin:aiblock:autostart). Installs on first run, then runs the daemon.
AIBLOCK_HOME="${AIBLOCK_HOME:-$HOME/.local/share/aiblock}"
"$AIBLOCK_HOME/helper/setup.sh" || exit 1
export PYTHONPATH="$AIBLOCK_HOME/helper"
exec "$AIBLOCK_HOME/venv/bin/python" -m aiblock.daemon >>"$AIBLOCK_HOME/daemon.log" 2>&1
