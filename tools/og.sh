#!/bin/sh
# Régénère docs/og.png (aperçu des liens partagés) à partir de tools/og.html, avec Chrome sans interface.
cd "$(dirname "$0")/.." || exit 1
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1200,630 --virtual-time-budget=8000 \
  --screenshot="$PWD/docs/og.png" "file://$PWD/tools/og.html"
# Aperçu des liens de défi (docs/defi/)
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1200,630 --virtual-time-budget=8000 \
  --screenshot="$PWD/docs/og-defi.png" "file://$PWD/tools/og-defi.html"
# Aperçu des liens de défi de groupe (docs/groupe/)
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1200,630 --virtual-time-budget=8000 \
  --screenshot="$PWD/docs/og-groupe.png" "file://$PWD/tools/og-groupe.html"
# Aperçu des liens de duel (docs/duel/)
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1200,630 --virtual-time-budget=8000 \
  --screenshot="$PWD/docs/og-duel.png" "file://$PWD/tools/og-duel.html"
# Icônes d'application (manifest, écran d'accueil)
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=512,512 --screenshot="$PWD/docs/icon-512.png" "file://$PWD/tools/icon.html"
sips -Z 192 docs/icon-512.png --out docs/icon-192.png >/dev/null
sips -Z 180 docs/icon-512.png --out docs/icon-180.png >/dev/null
# Aperçus propres à chaque page publique (candidats, face-à-face, sujets) : docs/og/
python3 tools/og_pages.py
