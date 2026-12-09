#!/usr/bin/env python3
"""Vignettes des portraits : docs/img/s/<fichier>, carré de 160 px, cadrage déjà appliqué.

Reproduit exactement l'affichage de l'application (object-fit: cover, object-position = « pos »,
puis zoom autour du même point), pour que la vignette et le grand portrait montrent le même visage.
Utilisées pour les portraits jusqu'à 76 px (listes, classement, pages publiques) : environ 10 Ko au lieu de 35.
À relancer après l'ajout ou le recadrage d'une photo dans data/photos.json, puis python3 build.py.
Nécessite macOS (outil sips). Sans vignette, le site affiche simplement la photo complète.
"""
import json
import os
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SIDE = 160


def size(path: str) -> tuple[int, int]:
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"pixelWidth: (\d+)", out).group(1)), int(re.search(r"pixelHeight: (\d+)", out).group(1))


def main() -> None:
    photos = json.loads((ROOT / "data" / "photos.json").read_text(encoding="utf-8"))
    (ROOT / "docs" / "img" / "s").mkdir(parents=True, exist_ok=True)
    for cid, ph in photos.items():
        src = str(ROOT / "docs" / ph["fichier"])
        w, h = size(src)
        m = re.fullmatch(r"([\d.]+)% ([\d.]+)%", ph.get("pos") or "")
        px, py = (float(m.group(1)) / 100, float(m.group(2)) / 100) if m else (0.5, 0.28)
        z = min(3, max(1, float(ph.get("zoom") or 1)))
        # Boîte carrée de côté 1 : l'image couvre la boîte (échelle s), décalée selon pos, puis agrandie de z autour de pos.
        s = 1 / min(w, h)
        ox, oy = (1 - w * s) * px, (1 - h * s) * py
        side = min(w, h) / z
        x0 = min(w - side, max(0, ((px - px / z) - ox) / s))
        y0 = min(h - side, max(0, ((py - py / z) - oy) / s))
        tmp = tempfile.mktemp(suffix=".jpg")
        dst = str(ROOT / "docs" / re.sub(r"^img/", "img/s/", ph["fichier"]))
        subprocess.run(["sips", "--cropToHeightWidth", str(round(side)), str(round(side)),
                        "--cropOffset", str(round(y0)), str(round(x0)), src, "--out", tmp], capture_output=True, check=True)
        subprocess.run(["sips", "-z", str(SIDE), str(SIDE), "-s", "formatOptions", "78", tmp, "--out", dst], capture_output=True, check=True)
        os.remove(tmp)
        print(f"{cid}: {dst}")


if __name__ == "__main__":
    main()
