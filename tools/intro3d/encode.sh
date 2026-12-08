#!/bin/sh
# Assemble les images de carte.py en vidéos transparentes pour l'écran d'accueil :
#   docs/intro.webm (VP9 + alpha), docs/intro.mp4 (HEVC + alpha, Safari), docs/intro.png (dernière image)
set -e
SRC="${1:?dossier des images f_0001.png…}"
cd "$(dirname "$0")/../.."
ffmpeg -loglevel error -y -framerate 30 -i "$SRC/f_%04d.png" -vf "scale=640:-2:flags=lanczos" \
  -c:v libvpx-vp9 -pix_fmt yuva420p -b:v 0 -crf 34 -row-mt 1 -an docs/intro.webm
ffmpeg -loglevel error -y -framerate 30 -i "$SRC/f_%04d.png" -vf "scale=640:-2:flags=lanczos" \
  -c:v hevc_videotoolbox -alpha_quality 0.8 -q:v 55 -tag:v hvc1 -allow_sw 1 -an -movflags +faststart docs/intro.mp4
LAST=$(ls "$SRC"/f_*.png | tail -1)
ffmpeg -loglevel error -y -i "$LAST" -vf "scale=640:-2:flags=lanczos" docs/intro.png
ls -la docs/intro.webm docs/intro.mp4 docs/intro.png
