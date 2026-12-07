#!/usr/bin/env python3
"""Publie les nouvelles entrées du fil de la campagne sur Bluesky et Mastodon.

Lancé par la tâche GitHub .github/workflows/social.yml après chaque mise à jour de data/fil.json.
Chaque entrée n'est publiée qu'une fois : les entrées déjà publiées sont notées dans data/fil-publie.json.

Neutralité : le message reprend mot pour mot l'entrée du fil (titre factuel, citation, source),
sans commentaire ni adjectif. Au plus MAX_PAR_PASSAGE entrées par passage, les plus anciennes d'abord.

Identifiants (secrets GitHub, jamais dans le dépôt) :
  BLUESKY_HANDLE, BLUESKY_APP_PASSWORD      → compte Bluesky (mot de passe d'application)
  MASTODON_INSTANCE, MASTODON_TOKEN          → ex. https://mastodon.social et un jeton « write:statuses »
Sans identifiants pour un réseau, ce réseau est ignoré.

Usage : python3 tools/social.py            # publie
        python3 tools/social.py --essai    # affiche les messages sans rien publier ni modifier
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
        texte = message(it, 290, None)
        b = texte.encode()
        i = b.rfind(f"#{TAG}".encode())
        facettes = [{"index": {"byteStart": i, "byteEnd": i + len(f"#{TAG}".encode())},
                     "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": TAG}]}]
        carte = {"uri": lien, "title": "Le fil de la campagne – A voté !",
                 "description": "Les faits de la présidentielle 2027, jour après jour, avec les sources."}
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
        http(self.url, {"status": message(it, 480, lien), "language": "fr", "visibility": "public"},
             {**self.auth, "Idempotency-Key": cle(it)[:60]})


def main() -> int:
    essai = "--essai" in sys.argv
    fil = json.loads(FIL.read_text(encoding="utf-8"))
    deja = set(json.loads(PUBLIE.read_text(encoding="utf-8"))) if PUBLIE.exists() else set()
    a = ancres(fil)
    limite = (date.today() - timedelta(days=FRAICHEUR_JOURS)).isoformat()
    anciens = [it for it in fil if cle(it) not in deja and it["date"] < limite]
    nouveaux = sorted([it for it in fil if cle(it) not in deja and it["date"] >= limite], key=lambda x: x["date"])[:MAX_PAR_PASSAGE]
    if not nouveaux and not anciens:
        print("Rien de nouveau à publier.")
        return 0
    if essai:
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
