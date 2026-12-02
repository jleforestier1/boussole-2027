#!/bin/sh
# Régénère docs/og.png (aperçu des liens partagés) à partir de tools/og.html, avec Chrome sans interface.
cd "$(dirname "$0")/.." || exit 1
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1200,630 --virtual-time-budget=8000 \
  --screenshot="$PWD/docs/og.png" "file://$PWD/tools/og.html"
