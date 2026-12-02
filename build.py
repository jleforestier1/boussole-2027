#!/usr/bin/env python3
"""Assemble data/questions.json + research/<candidat>.json into docs/data.js.

Usage : python3 build.py
Vérifie au passage que chaque fiche candidat est complète et cohérente.
"""
import json
import pathlib
import sys
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).parent / "tools"))
import pages  # noqa: E402  (pages publiques : une par candidat, une par sujet)

ROOT = pathlib.Path(__file__).parent
QUESTIONS = ROOT / "data" / "questions.json"
RESEARCH = ROOT / "research"
JOURNAL = ROOT / "data" / "journal.json"
PHOTOS = ROOT / "data" / "photos.json"
OUT = ROOT / "docs" / "data.js"


def photo_of(cid: str, ph: dict | None, errors: list) -> dict | None:
    """Photo libre (Wikimedia Commons) avec ses crédits ; None si le candidat n'en a pas."""
    if not ph:
        return None
    if not (ROOT / "docs" / ph["fichier"]).exists():
        errors.append(f"photos.json: {cid} fichier manquant {ph['fichier']}")
        return None
    for k in ("auteur", "licence", "source"):
        if not ph.get(k):
            errors.append(f"photos.json: {cid} crédit incomplet ({k})")
    return {k: ph.get(k) for k in ("fichier", "auteur", "licence", "source", "pos", "zoom")}


def main() -> int:
    q = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    qids = [x["id"] for x in q["questions"]]
    candidats, errors = [], []
    photos = json.loads(PHOTOS.read_text(encoding="utf-8")) if PHOTOS.exists() else {}

    for path in sorted(RESEARCH.glob("*.json")):
        c = json.loads(path.read_text(encoding="utf-8"))
        if c.get("exclu"):
            print(f"  - {path.name} ignoré (exclu : {c['exclu']})")
            continue
        pos = c.get("positions", {})
        for qid in qids:
            p = pos.get(qid)
            if p is None:
                errors.append(f"{path.name}: {qid} manquant")
                continue
            v = p.get("v")
            if v is not None and v not in (-2, -1, 0, 1, 2):
                errors.append(f"{path.name}: {qid} valeur invalide {v!r}")
            if v is not None and not p.get("src"):
                errors.append(f"{path.name}: {qid} position sans source")
        connues = sum(1 for qid in qids if pos.get(qid, {}).get("v") is not None)
        candidats.append({
            "id": c["id"],
            "nom": c["nom"],
            "parti": c["parti"],
            "programme_url": c.get("programme_url"),
            "statut": c.get("statut"),
            "photo": photo_of(c["id"], photos.get(c["id"]), errors),
            "positions": {qid: pos[qid] for qid in qids if qid in pos},
        })
        print(f"  + {c['nom']:<28} {connues}/{len(qids)} positions sourcées")

    if errors:
        print("\nErreurs :", *errors, sep="\n  ")
        return 1

    pages.add_slugs(q["questions"], candidats)
    journal = json.loads(JOURNAL.read_text(encoding="utf-8")) if JOURNAL.exists() else []
    journal = sorted(journal, key=lambda j: j["date"], reverse=True)[:60]
    data = {
        "maj": date.today().isoformat(),
        "journal": journal,
        "themes": q["themes"],
        "questions": q["questions"],
        "candidats": candidats,
    }
    OUT.write_text(
        "// Fichier généré par build.py — ne pas modifier à la main.\n"
        "window.QUIZ_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    published = pages.generate(data, ROOT / "docs")
    print(f"\n{len(candidats)} candidats -> {OUT.relative_to(ROOT)} ; {len(published)} pages publiques + sitemap.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
