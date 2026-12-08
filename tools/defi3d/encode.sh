#!/bin/sh
# Assemble les images PNG transparentes rendues par defi.py en vidéos légères, toutes deux avec transparence :
#   docs/defi-anim.webm  (VP9 + alpha : Chrome, Firefox, Edge)
#   docs/defi-anim.mp4   (HEVC + alpha : Safari, iPhone)
#   docs/defi-anim.png   (dernière image : mouvement réduit, et image d'attente)
# Usage : sh tools/urne3d/encode.sh DOSSIER_DES_IMAGES
set -e
SRC="${1:?dossier des images f_0001.png…}"
cd "$(dirname "$0")/../.."
ffmpeg -loglevel error -y -framerate 30 -i "$SRC/f_%04d.png" -vf "scale=480:-2:flags=lanczos" \
  -c:v libvpx-vp9 -pix_fmt yuva420p -b:v 0 -crf 34 -row-mt 1 -an docs/defi-anim.webm
ffmpeg -loglevel error -y -framerate 30 -i "$SRC/f_%04d.png" -vf "scale=480:-2:flags=lanczos" \
  -c:v hevc_videotoolbox -alpha_quality 0.8 -q:v 55 -tag:v hvc1 -allow_sw 1 -an -movflags +faststart docs/defi-anim.mp4
LAST=$(ls "$SRC"/f_*.png | tail -1)
ffmpeg -loglevel error -y -i "$LAST" -vf "scale=480:-2:flags=lanczos" docs/defi-anim.png
ls -la docs/defi-anim.webm docs/defi-anim.mp4 docs/defi-anim.png
