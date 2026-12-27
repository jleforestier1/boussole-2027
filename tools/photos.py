#!/usr/bin/env python3
"""Photos des candidats : image principale de leur article Wikipédia (fr), sous licence libre.

Règle unique, la même pour tous : on prend la photo choisie par Wikipédia pour l'article
du candidat (hébergée sur Wikimedia Commons), seulement si sa licence est libre
(Wikimedia Commons n'accepte que des fichiers libres). À défaut, premier portrait de l'espace presse du candidat
si sa réutilisation est explicitement autorisée (ajout à la main, voir UPDATE.md). Sinon : ses initiales.

Usage :
  python3 tools/photos.py --check                    # affiche, pour chaque candidat, l'article trouvé
  python3 tools/photos.py <id> ["Titre Wikipédia"]   # télécharge la photo d'un candidat
  python3 tools/photos.py --all                      # tous les candidats sans photo

Le cadrage (pos, zoom) est réglé ensuite à la main dans data/photos.json après avoir
regardé l'image : pos = point à centrer (ex. "50% 25%"), zoom = agrandissement (1 à 2).
Bibliothèque standard uniquement (aucune dépendance).
"""
import html
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESEARCH = ROOT / "research"
PHOTOS = ROOT / "data" / "photos.json"
IMG = ROOT / "docs" / "img"
UA = "AVote2027/1.0 (outil civique open source; static site build)"


def get(url: str, params: dict | None = None) -> bytes:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if attempt == 3 or e.code not in (429, 503):
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * (attempt + 1))
        except Exception:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


def api(base: str, **params) -> dict:
    params.update(format="json", formatversion=2)
    return json.loads(get(base, params))


def strip(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def articles(titles: list[str]) -> dict:
    """Titre demandé -> page Wikipédia (ou None), par lots de 20 pour ménager l'API."""
    out = {}
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        d = api("https://fr.wikipedia.org/w/api.php", action="query", titles="|".join(chunk), redirects=1,
                prop="pageimages|description|extracts", piprop="name", exintro=1, explaintext=1,
                exsentences=1, exlimit=20)
        q = d.get("query", {})
        alias = {}
        for kind in ("normalized", "redirects"):
            for x in q.get(kind, []):
                alias[x["from"]] = x["to"]
        pages = {p["title"]: p for p in q.get("pages", []) if not p.get("missing")}
        for t in chunk:
            name = t
            while name in alias:
                name = alias[name]
            out[t] = pages.get(name)
        time.sleep(1)
    return out


def article(title: str) -> dict | None:
    return articles([title])[title]


def commons(filename: str) -> dict:
    d = api("https://commons.wikimedia.org/w/api.php", action="query", titles="File:" + filename,
            prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=420)
    info = d["query"]["pages"][0]["imageinfo"][0]
    meta = info.get("extmetadata", {})
    return {
        "thumb": info["thumburl"],
        "page": info["descriptionurl"],
        "auteur": strip(meta.get("Artist", {}).get("value", "")) or "Auteur inconnu",
        "licence": strip(meta.get("LicenseShortName", {}).get("value", "")),
    }


def candidates() -> dict:
    out = {}
    for p in sorted(RESEARCH.glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        if not c.get("exclu"):
            out[c["id"]] = c
    return out


def load() -> dict:
    return json.loads(PHOTOS.read_text(encoding="utf-8")) if PHOTOS.exists() else {}


def save(photos: dict) -> None:
    PHOTOS.write_text(json.dumps(dict(sorted(photos.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def fetch(cid: str, title: str) -> str:
    page = article(title)
    if not page:
        return f"{cid}: pas d'article « {title} »"
    if not page.get("pageimage"):
        return f"{cid}: article « {page['title']} » sans image"
    meta = commons(page["pageimage"])
    # Wikimedia Commons n'accepte que des fichiers libres : tout fichier qui s'y trouve est réutilisable
    # en citant l'auteur et la licence (enregistrés ci-dessous et affichés sur le site).
    IMG.mkdir(parents=True, exist_ok=True)
    (IMG / f"{cid}.jpg").write_bytes(get(meta["thumb"]))
    photos = load()
    old = photos.get(cid, {})
    photos[cid] = {
        "fichier": f"img/{cid}.jpg",
        "auteur": meta["auteur"][:120],
        "licence": meta["licence"],
        "source": meta["page"],
        "article": "https://fr.wikipedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
        "pos": old.get("pos", "50% 28%"),
        "zoom": old.get("zoom", 1),
    }
    save(photos)
    return f"{cid}: OK ({meta['licence']}, {meta['auteur'][:40]}) — vérifier le cadrage"


def main(argv: list[str]) -> int:
    cands = candidates()
    if argv and argv[0] == "--check":
        found = articles([c["nom"] for c in cands.values()])
        for cid, c in cands.items():
            p = found[c["nom"]]
            if not p:
                print(f"{cid:14} — aucun article")
            else:
                print(f"{cid:14} {p['title']!r:34} img={'oui' if p.get('pageimage') else 'non':3} {p.get('description', '')!r} | {p.get('extract', '')[:110]!r}")
        return 0
    if argv and argv[0] == "--all":
        have = load()
        for cid, c in cands.items():
            if cid not in have:
                print(fetch(cid, c["nom"]))
                time.sleep(2)
        return 0
    if argv:
        cid = argv[0]
        if cid not in cands:
            print(f"Candidat inconnu : {cid}")
            return 1
        print(fetch(cid, argv[1] if len(argv) > 1 else cands[cid]["nom"]))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
