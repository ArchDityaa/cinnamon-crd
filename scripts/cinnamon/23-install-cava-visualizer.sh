#!/usr/bin/env bash
# Extracted 1:1 from .github/workflows/cinnamon.yml -- step: Install Cava Desktop Visualizer
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"

C_CYAN='\033[1;36m'; C_GREEN='\033[1;32m'; C_YELLOW='\033[1;33m'; C_RED='\033[1;31m'; C_NC='\033[0m'

echo ""
echo "------------------------------------------------------------"
echo -e "${C_CYAN}[STEP 23/23] INSTALL CAVA DESKTOP VISUALIZER${C_NC}"
echo "------------------------------------------------------------"

RUSER="runner"
RHOME="/home/${RUSER}"

echo -e "${C_YELLOW}[INFO] Memeriksa cava + modul Python visualizer (numpy, PyGObject/Gtk3, cairo)...${C_NC}"
if ! command -v cava >/dev/null 2>&1; then
  echo -e "${C_RED}[FAIL] cava tidak ditemukan (paket cava belum terpasang?).${C_NC}"
  exit 1
fi
if ! sudo -u "$RUSER" python3 -c '
import numpy, cairo, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, Pango, PangoCairo  # noqa: F401
' >/dev/null 2>&1; then
  echo -e "${C_RED}[FAIL] Modul Python visualizer tidak lengkap (python3-numpy, python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, gir1.2-pango-1.0).${C_NC}"
  exit 1
fi

echo -e "${C_YELLOW}[INFO] Memasang konfigurasi cava + visualizer GTK/Cairo (kartu kiri bawah)...${C_NC}"
sudo -u "$RUSER" mkdir -p "$RHOME/.config/cava" "$RHOME/.local/bin" "$RHOME/.config/autostart"
sudo install -D -m 0644 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/assets/cinnamon/cava/config" \
  "$RHOME/.config/cava/config"
sudo install -D -m 0755 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/scripts/cinnamon/cava-visualizer.py" \
  "$RHOME/.local/bin/cava-visualizer"
sudo install -D -m 0755 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/scripts/cinnamon/cava-visualizer-start.sh" \
  "$RHOME/.local/bin/cava-visualizer-start"
sudo install -D -m 0644 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/assets/cinnamon/autostart/cava-visualizer.desktop" \
  "$RHOME/.config/autostart/cava-visualizer.desktop"

echo "------------------------------------------------------------"
ls -l "$RHOME/.config/cava/config" "$RHOME/.local/bin/cava-visualizer" \
  "$RHOME/.local/bin/cava-visualizer-start" \
  "$RHOME/.config/autostart/cava-visualizer.desktop" || true
echo "--- cava package ---"
dpkg-query -W -f='${Package} ${Version}\n' cava || true
echo "------------------------------------------------------------"

echo -e "${C_GREEN}[OK] Visualizer Cava terpasang; autostart berjalan saat sesi Cinnamon dimulai.${C_NC}"
