#!/usr/bin/env python3
"""Publie les nouvelles entrées du fil de la campagne sur Bluesky et Mastodon.

Lancé par la tâche GitHub .github/workflows/social.yml après chaque mise à jour de data/fil.json.
Chaque entrée n'est publiée qu'une fois : les entrées déjà publiées sont notées dans data/fil-publie.json.

Neutralité : le message reprend mot pour mot l'entrée du fil (titre factuel, citation, source),
sans commentaire ni adjectif. Au plus MAX_PAR_PASSAGE entrées par passage, les plus anciennes d'abord.

Affirmation du jour : pour publier au moins une fois par jour, un message quotidien reprend une des
affirmations du questionnaire, choisie mécaniquement (rang = nombre de jours depuis une date fixe,
modulo le nombre d'affirmations : toutes passent à tour de rôle, aucune n'est choisie à la main),
avec le décompte des positions connues des candidats et le lien vers la page du sujet. Une seule
fois par jour, à partir de HEURE_QUOTIDIEN (UTC) ; la date du dernier envoi est notée dans
data/social-quotidien.json.

La semaine de la campagne : chaque dimanche soir (passage de 19 h 35 UTC), un message résume les faits du fil
des 7 derniers jours par type (programmes, propositions, candidatures, ralliements, retraits, calendrier), sans nom
de candidat, avec le lien vers le fil. Une seule fois par semaine (date notée dans data/social-quotidien.json).

Identifiants (secrets GitHub, jamais dans le dépôt) :
  BLUESKY_HANDLE, BLUESKY_APP_PASSWORD      → compte Bluesky (mot de passe d'application)
  MASTODON_INSTANCE, MASTODON_TOKEN          → ex. https://mastodon.social et un jeton « write:statuses »
Sans identifiants pour un réseau, ce réseau est ignoré.

Usage : python3 tools/social.py            # publie
        python3 tools/social.py --essai    # affiche les messages sans rien publier ni modifier
        python3 tools/social.py --essai --hebdo   # idem, en forçant le résumé de la semaine
"""
import json
import os
import pathlib
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIL = ROOT / "data" / "fil.json"
PUBLIE = ROOT / "data" / "fil-publie.json"
QUOTIDIEN = ROOT / "data" / "social-quotidien.json"
DATA = ROOT / "docs" / "data.js"
HEURE_QUOTIDIEN = 6  # UTC : le passage de 7 h 35 UTC (8 h 35 à Paris)
ORIGINE = date(2026, 12, 1)
SITE = "https://avote2027.fr/"
MAX_PAR_PASSAGE = 4
FRAICHEUR_JOURS = 3  # une entrée plus ancienne n'est pas publiée (marquée comme traitée)
TAG = "Présidentielle2027"


def cle(it: dict) -> str:
    return f'{it["date"]}|{it["titre"]}'


def ancres(fil: list) -> dict:
    """Même ancre que la page du fil : f-<date>-<rang dans la journée> (fil trié du plus récent au plus ancien)."""
    seen, out = {}, {}
    for it in sorted(fil, key=lambda x: x["date"], reverse=True):
        k = seen[it["date"]] = seen.get(it["date"], -1) + 1
        out[cle(it)] = f"f-{it['date']}-{k}"
    return out


def hote(url: str) -> str:
    m = re.match(r"https?://(?:www\.)?([^/]+)", url or "")
    return m.group(1) if m else ""


def couper(t: str, n: int) -> str:
    if len(t) <= n:
        return t
    return t[: n - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def message(it: dict, limite: int, lien: str | None) -> str:
    """Titre, citation (raccourcie si besoin), source, lien éventuel, mot-dièse."""
    fin = f"\nSource : {hote(it['src'])}" + (f"\n{lien}" if lien else "") + f"\n#{TAG}"
    tete = it["titre"]
    place = limite - len(tete) - len(fin) - 4
    cite = f"\n« {couper(it['cite'], place - 4)} »" if it.get("cite") and place > 40 else ""
    return tete + cite + fin


def quotidien(jour: date) -> dict | None:
    """L'affirmation du jour et ses deux messages (Bluesky sans lien, la carte le porte ; Mastodon avec lien)."""
    if not DATA.exists():
        return None
    t = DATA.read_text(encoding="utf-8")
    d = json.loads(t[t.index("{"): t.rindex("}") + 1])
    qs, cands = d["questions"], d["candidats"]
    if not qs or not cands:
        return None
    q = qs[(jour - ORIGINE).days % len(qs)]
    vs = [c["positions"].get(q["id"], {}).get("v") for c in cands]
    pour, contre, nuance = sum(v in (1, 2) for v in vs), sum(v in (-1, -2) for v in vs), sum(v == 0 for v in vs)
    connus = pour + contre + nuance
    parts = [f"{pour} d'accord", f"{contre} pas d'accord"] + ([f"{nuance} nuancé{'s' if nuance > 1 else ''}"] if nuance else [])
    compte = (f"{connus} des {len(cands)} candidats suivis ont une position sourcée : " + ", ".join(parts[:-1]) + " et " + parts[-1] + "."
              if connus else f"Aucune position sourcée pour l'instant parmi les {len(cands)} candidats suivis.")
    j1 = date.fromisoformat(d["calendrier"]["tours"][0]) if d.get("calendrier", {}).get("tours") else None
    avant = (j1 - jour).days if j1 else -1
    tete = f"J-{avant} avant le premier tour. " if avant > 0 else ""
    lien = f"{SITE}sujets/{q['slug']}.html"
    corps = f"{tete}L'affirmation du jour :\n« {q['texte']} »\n\n{compte}\nEt vous ?"
    # Bluesky (300 caractères) : on retire d'abord « Et vous ? », puis le compte à rebours, jamais le décompte des positions.
    fin = f"\n#{TAG}"
    for v in (corps, f"{tete}L'affirmation du jour :\n« {q['texte']} »\n\n{compte}", f"« {q['texte']} »\n\n{compte}"):
        if len(v + fin) <= 300:
            break
    return {"cle": f"quotidien|{jour.isoformat()}", "lien": lien, "titre": q["texte"],
            "desc": "Qui est pour, qui est contre : les positions sourcées des candidats. Et comparez-vous à eux.",
            "bsky": couper(v, 300 - len(fin)) + fin,
            "masto": f"{corps}\n{lien}\n#{TAG}"}


TYPES_HEBDO = [("programme", "programme publié", "programmes publiés"), ("proposition", "proposition", "propositions"),
               ("candidature", "candidature", "candidatures"), ("ralliement", "ralliement", "ralliements"),
               ("retrait", "retrait", "retraits"), ("calendrier", "date officielle", "dates officielles")]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def hebdo(jour: date, fil: list) -> dict | None:
    """Résumé des 7 derniers jours du fil (jour inclus) : décompte par type, sans nom de candidat."""
    debut = jour - timedelta(days=6)
    sem = [it for it in fil if debut.isoformat() <= it["date"] <= jour.isoformat()]
    if not sem:
        return None
    n = {t: sum(1 for it in sem if it["type"] == t) for t, _, _ in TYPES_HEBDO}
    parts = [f"{n[t]} {un if n[t] == 1 else plusieurs}" for t, un, plusieurs in TYPES_HEBDO if n[t]]
    detail = ", ".join(parts[:-1]) + (" et " if len(parts) > 1 else "") + parts[-1]
    qui = len({c for it in sem for c in it.get("candidats", [])})
    per = f"du {debut.day}{' ' + MOIS[debut.month - 1] if debut.month != jour.month else ''} au {jour.day} {MOIS[jour.month - 1]}"
    corps = (f"La semaine de la campagne, {per} : {len(sem)} fait{'s' if len(sem) > 1 else ''} au fil"
             + (f", {qui} candidat{'s' if qui > 1 else ''} concerné{'s' if qui > 1 else ''}" if qui else "") + f".\n{detail[0].upper() + detail[1:]}.\n"
             "Les mots des candidats et les sources, sans sondages ni commentaires.")
    lien = f"{SITE}fil/"
    fin = f"\n#{TAG}"
    return {"cle": f"hebdo|{jour.isoformat()}", "lien": lien, "titre": "La semaine de la campagne – A voté !",
            "desc": "Tous les faits de la présidentielle 2027, jour après jour, avec les sources.",
            "bsky": couper(corps, 300 - len(fin)) + fin, "masto": f"{corps}\n{lien}{fin}"}


def http(url: str, data: dict | bytes | None = None, headers: dict | None = None, ctype: str = "application/json") -> dict:
    body = data if isinstance(data, (bytes, type(None))) else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": ctype, "User-Agent": "avote2027-fil", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


# ---------- Bluesky ----------
class Bluesky:
    API = "https://bsky.social/xrpc/"

    def __init__(self, handle: str, mdp: str):
        s = http(self.API + "com.atproto.server.createSession", {"identifier": handle, "password": mdp})
        self.did, self.auth = s["did"], {"Authorization": f"Bearer {s['accessJwt']}"}
        self.vignette = None
        img = ROOT / "docs" / "og.png"
        if img.exists():
            self.vignette = http(self.API + "com.atproto.repo.uploadBlob", img.read_bytes(), self.auth, "image/png").get("blob")

    def publier(self, it: dict, lien: str) -> None:
        self.poster(message(it, 290, None), lien, "Le fil de la campagne – A voté !",
                    "Les faits de la présidentielle 2027, jour après jour, avec les sources.")

    def poster(self, texte: str, lien: str, titre: str, desc: str) -> None:
        b = texte.encode()
        i = b.rfind(f"#{TAG}".encode())
        facettes = [{"index": {"byteStart": i, "byteEnd": i + len(f"#{TAG}".encode())},
                     "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": TAG}]}]
        carte = {"uri": lien, "title": titre, "description": desc}
        if self.vignette:
            carte["thumb"] = self.vignette
        http(self.API + "com.atproto.repo.createRecord", {"repo": self.did, "collection": "app.bsky.feed.post", "record": {
            "$type": "app.bsky.feed.post", "text": texte, "langs": ["fr"], "facets": facettes,
            "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "embed": {"$type": "app.bsky.embed.external", "external": carte}}}, self.auth)


# ---------- Mastodon ----------
class Mastodon:
    def __init__(self, instance: str, jeton: str):
        self.url = instance.rstrip("/") + "/api/v1/statuses"
        self.auth = {"Authorization": f"Bearer {jeton}"}

    def publier(self, it: dict, lien: str) -> None:
        self.poster(message(it, 480, lien), cle(it))

    def poster(self, texte: str, cle_: str) -> None:
        http(self.url, {"status": texte, "language": "fr", "visibility": "public"},
             {**self.auth, "Idempotency-Key": cle_[:60]})


def main() -> int:
    essai = "--essai" in sys.argv
    fil = json.loads(FIL.read_text(encoding="utf-8"))
    deja = set(json.loads(PUBLIE.read_text(encoding="utf-8"))) if PUBLIE.exists() else set()
    a = ancres(fil)
    limite = (date.today() - timedelta(days=FRAICHEUR_JOURS)).isoformat()
    anciens = [it for it in fil if cle(it) not in deja and it["date"] < limite]
    nouveaux = sorted([it for it in fil if cle(it) not in deja and it["date"] >= limite], key=lambda x: x["date"])[:MAX_PAR_PASSAGE]
    now = datetime.now(timezone.utc)
    etat = json.loads(QUOTIDIEN.read_text(encoding="utf-8")) if QUOTIDIEN.exists() else {}
    jour = now.date()
    q = quotidien(jour) if (etat.get("dernier") != jour.isoformat() and now.hour >= HEURE_QUOTIDIEN) or essai else None
    h = hebdo(jour, fil) if (jour.weekday() == 6 and now.hour >= 17 and etat.get("hebdo") != jour.isoformat()) or "--hebdo" in sys.argv else None
    if not nouveaux and not anciens and not q and not h:
        print("Rien de nouveau à publier.")
        return 0
    if essai:
        if h:
            print("— La semaine de la campagne, Bluesky —\n" + h["bsky"] + f"\n[carte : {h['lien']}]  ({len(h['bsky'])} car.)\n— Mastodon —\n" + h["masto"] + "\n")
        if q:
            print("— Affirmation du jour, Bluesky —\n" + q["bsky"] + f"\n[carte : {q['lien']}]  ({len(q['bsky'])} car.)\n— Mastodon —\n" + q["masto"] + "\n")
        for it in nouveaux:
            lien = f"{SITE}fil/#{a[cle(it)]}"
            print("— Bluesky —\n" + message(it, 290, None) + f"\n[carte : {lien}]\n— Mastodon —\n" + message(it, 480, lien) + "\n")
        return 0
    reseaux = []
    if os.environ.get("BLUESKY_HANDLE") and os.environ.get("BLUESKY_APP_PASSWORD"):
        reseaux.append(("Bluesky", Bluesky(os.environ["BLUESKY_HANDLE"], os.environ["BLUESKY_APP_PASSWORD"])))
    if os.environ.get("MASTODON_INSTANCE") and os.environ.get("MASTODON_TOKEN"):
        reseaux.append(("Mastodon", Mastodon(os.environ["MASTODON_INSTANCE"], os.environ["MASTODON_TOKEN"])))
    if not reseaux:
        print("Aucun identifiant de réseau social configuré : rien n'est publié.")
        return 0
    deja.update(cle(it) for it in anciens)
    for it in nouveaux:
        lien = f"{SITE}fil/#{a[cle(it)]}"
        for nom, r in reseaux:
            try:
                r.publier(it, lien)
                print(f"{nom} : publié « {it['titre']} »")
            except Exception as e:  # noqa: BLE001
                print(f"{nom} : échec pour « {it['titre']} » ({e})")
        deja.add(cle(it))
    PUBLIE.write_text(json.dumps(sorted(deja), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if q:
        ok = False
        for nom, r in reseaux:
            try:
                r.poster(q["bsky"], q["lien"], q["titre"], q["desc"]) if nom == "Bluesky" else r.poster(q["masto"], q["cle"])
                print(f"{nom} : affirmation du jour publiée « {q['titre']} »")
                ok = True
            except Exception as e:  # noqa: BLE001
                print(f"{nom} : échec de l'affirmation du jour ({e})")
        if ok:
            etat["dernier"] = jour.isoformat()
            QUOTIDIEN.write_text(json.dumps(etat, ensure_ascii=False) + "\n", encoding="utf-8")
    if h:
        ok = False
        for nom, r in reseaux:
            try:
                r.poster(h["bsky"], h["lien"], h["titre"], h["desc"]) if nom == "Bluesky" else r.poster(h["masto"], h["cle"])
                print(f"{nom} : semaine de la campagne publiée")
                ok = True
            except Exception as e:  # noqa: BLE001
                print(f"{nom} : échec de la semaine de la campagne ({e})")
        if ok:
            etat["hebdo"] = jour.isoformat()
            QUOTIDIEN.write_text(json.dumps(etat, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
