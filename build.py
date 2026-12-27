#!/usr/bin/env python3
"""Assemble data/questions.json + research/<candidat>.json into docs/data.js.

Usage : python3 build.py
Vérifie au passage que chaque fiche candidat est complète et cohérente.
"""
import csv
import hashlib
import io
import json
import re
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
    """Photo réutilisable (Wikimedia Commons ou espace presse du candidat) avec ses crédits ; None sinon."""
    if not ph:
        return None
    if not (ROOT / "docs" / ph["fichier"]).exists():
        errors.append(f"photos.json: {cid} fichier manquant {ph['fichier']}")
        return None
    for k in ("auteur", "licence", "source"):
        if not ph.get(k):
            errors.append(f"photos.json: {cid} crédit incomplet ({k})")
    out = {k: ph.get(k) for k in ("fichier", "auteur", "licence", "source", "pos", "zoom")}
    out.update({k: ph[k] for k in ("licence_url", "modif") if ph.get(k)})
    # Vignette carrée 160 px déjà recadrée (pos et zoom appliqués), pour les petits portraits : img/s/<fichier>.
    mini = re.sub(r"^img/", "img/s/", ph["fichier"])
    if mini != ph["fichier"] and (ROOT / "docs" / mini).exists():
        out["mini"] = mini
    return out


FIL = ROOT / "data" / "fil.json"
SITE_CFG = ROOT / "data" / "site.json"
FIL_TYPES = {"candidature", "retrait", "ralliement", "programme", "proposition", "calendrier"}
FIL_BANNED = ("monvote2027", "elyseescope", "votons-2027", "candidator", "presidentielle-france", "boussole2027", "poligraph",
              "ifrap.org", "wikipedia", "wikiwand", "quivoter", "isoloir", "presi2027", "pourqui2027")


def load_fil(cids: set, themes: set, errors: list) -> list:
    """Le fil de la campagne : faits datés et sourcés (règles dans UPDATE.md)."""
    if not FIL.exists():
        return []
    fil = json.loads(FIL.read_text(encoding="utf-8"))
    for i, it in enumerate(fil):
        where = f"fil.json[{i}]"
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", it.get("date") or ""):
            errors.append(f"{where}: date invalide")
        if it.get("type") not in FIL_TYPES:
            errors.append(f"{where}: type invalide {it.get('type')!r}")
        cs = it.get("candidats")
        if not isinstance(cs, list) or any(c not in cids for c in cs):
            errors.append(f"{where}: candidat inconnu {cs!r}")
        if it.get("theme") and it["theme"] not in themes:
            errors.append(f"{where}: thème inconnu")
        if not it.get("titre") or len(it["titre"]) > 140:
            errors.append(f"{where}: titre absent ou > 140 caractères")
        if it.get("cite") and len(it["cite"]) > 300:
            errors.append(f"{where}: citation > 300 caractères")
        if it.get("type") in ("proposition", "programme") and not it.get("cite"):
            errors.append(f"{where}: citation obligatoire pour ce type")
        src = it.get("src") or ""
        if not src.startswith("https://") or any(b in src.lower() for b in FIL_BANNED):
            errors.append(f"{where}: source absente ou interdite")
    return sorted(fil, key=lambda it: it.get("date") or "", reverse=True)


def fil_anchors(fil: list) -> list:
    """Ancre de chaque entrée sur la page du fil : f-<date>-<rang dans la journée>."""
    seen, out = {}, []
    for it in fil:
        k = seen[it["date"]] = seen.get(it["date"], -1) + 1
        out.append(f"f-{it['date']}-{k}")
    return out


def fil_par_candidat(fil: list, n: int = 3) -> dict:
    """Les dernières entrées du fil pour chaque candidat (fiche candidat)."""
    out = {}
    for it, a in zip(fil, fil_anchors(fil)):
        for c in it.get("candidats", []):
            lst = out.setdefault(c, [])
            if len(lst) < n:
                lst.append({"date": it["date"], "type": it["type"], "titre": it["titre"], "a": a})
    return out


CALENDRIER = ROOT / "data" / "calendrier.json"


def load_calendrier(errors: list) -> dict:
    """Grandes étapes officielles du scrutin (data/calendrier.json), vérifiées et triées par date."""
    if not CALENDRIER.exists():
        return {}
    cal = json.loads(CALENDRIER.read_text(encoding="utf-8"))
    etapes = []
    for i, x in enumerate(cal.get("etapes", [])):
        ok = (re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.get("date") or "") and x.get("titre") and x.get("id")
              and re.fullmatch(r"https://[^\s\"'<>]+", x.get("src") or "") and x.get("statut", "") in ("", "limite", "prevu"))
        for k in ("action", "action2"):
            if x.get(k) and not (x[k].get("texte") and re.fullmatch(r"https://[^\s\"'<>]+", x[k].get("url") or "")):
                ok = False
        if not ok:
            errors.append(f"calendrier.json: étape {i} incomplète ou invalide")
            continue
        etapes.append({k: x[k] for k in ("id", "date", "heure", "statut", "titre", "detail", "src", "action", "action2") if x.get(k)})
    tours = [t for t in cal.get("tours", []) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t)]
    out = {"tours": tours, "etapes": sorted(etapes, key=lambda x: x["date"])}
    al = cal.get("alerte")
    if al:  # dates officielles encore susceptibles de changer : texte court, factuel, sourcé
        if al.get("texte") and al.get("court") and re.fullmatch(r"https://[^\s\"'<>]+", al.get("src") or ""):
            out["alerte"] = {k: al[k] for k in ("texte", "court", "src")}
        else:
            errors.append("calendrier.json: alerte incomplète (texte, court et src https requis)")
    return out


def site_cfg() -> dict:
    return json.loads(SITE_CFG.read_text(encoding="utf-8")) if SITE_CFG.exists() else {}


def contact_presse() -> str:
    """Adresse de contact presse (data/site.json), vide si aucune."""
    c = site_cfg().get("contact_email") or ""
    return c if re.fullmatch(r"[^@\s<>\"']+@[^@\s<>\"']+\.[a-z]{2,}", c) else ""


def reseaux() -> dict:
    """Comptes où le fil est publié (data/site.json). Vide : rien d'affiché."""
    cfg, out = site_cfg(), {}
    for nom, k in (("Bluesky", "bluesky_url"), ("Mastodon", "mastodon_url")):
        u = cfg.get(k) or ""
        if re.fullmatch(r"https://[^\s\"'<>]+", u):
            out[nom] = u
    return out


def audience() -> str:
    """Code GoatCounter (data/site.json) pour la mesure d'audience anonyme. Vide : rien n'est compté."""
    c = site_cfg().get("goatcounter") or ""
    return c if re.fullmatch(r"[a-z0-9-]{2,40}", c) else ""


def second_tour(candidats: list, errors: list) -> dict | None:
    """Mode second tour (data/site.json « second_tour ») : les deux finalistes officiels et la source des résultats.
    Vide tant que le premier tour n'a pas eu lieu. Les identifiants doivent être ceux de deux candidats en lice."""
    t = site_cfg().get("second_tour") or {}
    f = [x for x in (t.get("finalistes") or []) if x]
    if not f:
        return None
    ids = {c["id"] for c in candidats}
    src = t.get("src") or ""
    if len(f) != 2 or len(set(f)) != 2 or any(x not in ids for x in f):
        errors.append(f"site.json : second_tour.finalistes doit contenir deux identifiants de candidats en lice ({f})")
        return None
    if not re.fullmatch(r"https://[^\s\"'<>]+", src):
        errors.append("site.json : second_tour.src (source officielle des résultats du premier tour) manquante")
        return None
    return {"f": f, "src": src}


def don_url() -> str:
    """Lien de dons (data/site.json). Vide tant que les dons ne sont pas ouverts."""
    u = site_cfg().get("don_url") or ""
    return u if re.fullmatch(r"https://[^\s\"'<>]+", u) else ""


CSV_OUT = ROOT / "docs" / "donnees" / "positions.csv"
POSITION_LABELS = {2: "Tout à fait d'accord", 1: "Plutôt d'accord", 0: "Neutre",
                   -1: "Plutôt pas d'accord", -2: "Pas du tout d'accord"}


def export_csv(q: dict, candidats: list) -> int:
    """Données ouvertes : une ligne par position sourcée (candidat × affirmation), sans date de génération,
    pour que le fichier ne change que lorsque les données changent."""
    themes = {t["id"]: t["nom"] for t in q["themes"]}
    cols = ["candidat_id", "candidat", "parti", "affirmation_id", "theme", "affirmation", "position_code",
            "position", "resume", "citation", "source_url", "date_source"]
    rows = []
    for c in sorted(candidats, key=lambda c: pages.last_name_key(c["nom"])):
        for x in q["questions"]:
            p = c["positions"].get(x["id"]) or {}
            if p.get("v") is None or not p.get("src"):
                continue
            rows.append([c["id"], c["nom"], c["parti"], x["id"], themes[x["theme"]], x["texte"], p["v"],
                         POSITION_LABELS[p["v"]], p.get("note", ""), p.get("cite", ""), p["src"], p.get("date", "")])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    w.writerows(rows)
    CSV_OUT.parent.mkdir(exist_ok=True)
    CSV_OUT.write_text(buf.getvalue(), encoding="utf-8")
    return len(rows)


def main() -> int:
    q = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    qids = [x["id"] for x in q["questions"]]
    candidats, errors, retraits = [], [], []
    photos = json.loads(PHOTOS.read_text(encoding="utf-8")) if PHOTOS.exists() else {}

    for path in sorted(RESEARCH.glob("*.json")):
        c = json.loads(path.read_text(encoding="utf-8"))
        if c.get("exclu"):
            print(f"  - {path.name} ignoré (exclu : {c['exclu']})")
            src = c.get("exclu_src")
            retraits.append({"id": c["id"], "nom": c["nom"], "parti": c["parti"], "exclu": c["exclu"],
                             "src": src if isinstance(src, str) and src.startswith("https://") else None})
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
            if p.get("cite") and len(p["cite"]) > 400:
                errors.append(f"{path.name}: {qid} citation trop longue (400 caractères maximum)")
            if p.get("cite") and v is None:
                errors.append(f"{path.name}: {qid} citation sans position")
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
    fil = load_fil({c["id"] for c in candidats} | {r["id"] for r in retraits}, {t["id"] for t in q["themes"]}, errors)
    t2 = second_tour(candidats, errors)
    if errors:
        print("\nErreurs :", *errors, sep="\n  ")
        return 1
    journal = json.loads(JOURNAL.read_text(encoding="utf-8")) if JOURNAL.exists() else []
    # Journal chaîné : chaque entrée porte l'empreinte SHA-256 de la précédente et de son propre texte.
    # Le navigateur recalcule la chaîne (page Méthode) ; l'historique public du dépôt Git en garde toutes les versions.
    chrono = list(reversed(journal))  # le fichier est du plus récent au plus ancien
    chrono.sort(key=lambda j: j["date"])  # tri stable : l'ordre d'écriture est conservé pour une même date
    h = hashlib.sha256("A voté ! journal".encode()).hexdigest()
    for j in chrono:
        h = hashlib.sha256(f"{h}|{j['date']}|{j['texte']}".encode()).hexdigest()
        j["h"] = h
    journal = list(reversed(chrono))
    empreinte = hashlib.sha256(json.dumps([[c["id"], c["positions"]] for c in sorted(candidats, key=lambda c: c["id"])],
                                          ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    data = {
        "maj": date.today().isoformat(),
        "journal": journal,
        "empreinte": empreinte,
        "themes": q["themes"],
        "questions": q["questions"],
        "candidats": candidats,
        "fil": fil[:8],
        "filc": fil_par_candidat(fil),
        "retraits": retraits,
        "don": don_url(),
        "don_plateforme": str(site_cfg().get("don_plateforme") or "")[:40],
        "reseaux": reseaux(),
        "audience": audience(),
        "contact": contact_presse(),
        "calendrier": load_calendrier(errors),
        "second_tour": t2,
    }
    OUT.write_text(
        "// Fichier généré par build.py — ne pas modifier à la main.\n"
        "window.QUIZ_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    published = pages.generate(data, ROOT / "docs", fil)
    n_csv = export_csv(q, candidats)
    print(f"\n{len(candidats)} candidats -> {OUT.relative_to(ROOT)} ; {len(published)} pages publiques + sitemap.xml"
          f" ; {n_csv} positions -> {CSV_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
