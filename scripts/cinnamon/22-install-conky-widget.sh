#!/usr/bin/env bash
# Extracted 1:1 from .github/workflows/cinnamon.yml -- step: Install Conky Desktop Widget
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"

C_CYAN='\033[1;36m'; C_GREEN='\033[1;32m'; C_YELLOW='\033[1;33m'; C_RED='\033[1;31m'; C_NC='\033[0m'

echo ""
echo "------------------------------------------------------------"
echo -e "${C_CYAN}[STEP 22/23] INSTALL CONKY DESKTOP WIDGET${C_NC}"
echo "------------------------------------------------------------"

RUSER="runner"
RHOME="/home/${RUSER}"

echo -e "${C_YELLOW}[INFO] Memeriksa binary Conky...${C_NC}"
if ! command -v conky >/dev/null 2>&1; then
  echo -e "${C_RED}[FAIL] conky tidak ditemukan (conky-all belum terpasang?).${C_NC}"
  exit 1
fi

echo -e "${C_YELLOW}[INFO] Memasang konfigurasi Conky (kartu Catppuccin Macchiato, kanan atas)...${C_NC}"
sudo -u "$RUSER" mkdir -p "$RHOME/.config/conky" "$RHOME/.config/autostart"
sudo install -D -m 0644 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/assets/cinnamon/conky/conky.conf" \
  "$RHOME/.config/conky/conky.conf"
sudo install -D -m 0644 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/assets/cinnamon/conky/draw_bg.lua" \
  "$RHOME/.config/conky/draw_bg.lua"
sudo install -D -m 0644 -o "$RUSER" -g "$RUSER" \
  "$REPO_ROOT/assets/cinnamon/autostart/conky.desktop" \
  "$RHOME/.config/autostart/conky.desktop"

# conky.conf memuat latar rounded lewat path absolut; pastikan sesuai home runner.
if ! grep -q "lua_load = '${RHOME}/.config/conky/draw_bg.lua'" "$RHOME/.config/conky/conky.conf"; then
  echo -e "${C_RED}[FAIL] lua_load di conky.conf tidak menunjuk ke ${RHOME}/.config/conky/draw_bg.lua.${C_NC}"
  exit 1
fi

echo "------------------------------------------------------------"
ls -l "$RHOME/.config/conky/conky.conf" "$RHOME/.config/conky/draw_bg.lua" \
  "$RHOME/.config/autostart/conky.desktop" || true
echo "--- conky version ---"
conky -v 2>/dev/null | head -n 1 || true
echo "------------------------------------------------------------"

echo -e "${C_GREEN}[OK] Widget Conky terpasang; autostart berjalan saat sesi Cinnamon dimulai.${C_NC}"
