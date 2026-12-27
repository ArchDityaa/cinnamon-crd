#!/bin/sh
# Launcher untuk Cava visualizer di pojok kiri bawah desktop.
export DISPLAY="${DISPLAY:-:20}"
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
exec "$HOME/.local/bin/cava-visualizer" >>/tmp/cava-vis.log 2>&1
