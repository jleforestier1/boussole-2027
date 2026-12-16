"""Signale aux moteurs de recherche les pages nouvelles ou modifiées, par le protocole IndexNow
(Bing, et par lui DuckDuckGo, Qwant, Ecosia ; Yandex, Seznam, Naver). Aucun compte n'est nécessaire :
la clé publique est le fichier docs/<clé>.txt, servi à la racine du site.

  python3 tools/indexnow.py --all              toutes les adresses du plan du site
  python3 tools/indexnow.py --since <commit>   les pages de docs/ modifiées depuis ce commit
  python3 tools/indexnow.py <url> [...]        des adresses précises
Ajouter --dry pour afficher la liste sans l'envoyer."""
import json, pathlib, re, subprocess, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = "https://avote2027.fr"


def key() -> str:
    for f in DOCS.glob("*.txt"):
        if re.fullmatch(r"[0-9a-f]{32}", f.stem) and f.read_text().strip() == f.stem:
            return f.stem
    sys.exit("Clé IndexNow introuvable (docs/<clé>.txt).")


def from_sitemap() -> list[str]:
    return re.findall(r"<loc>([^<]+)</loc>", (DOCS / "sitemap.xml").read_text(encoding="utf-8"))


def from_git(since: str) -> list[str]:
    known = set(from_sitemap())
    out = subprocess.run(["git", "diff", "--name-only", since, "HEAD", "--", "docs"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.split()
    urls = []
    for f in out:
        rel = f[len("docs/"):]
        if rel in ("data.js", "index.html"):           # l'application : la page d'accueil change
            urls.append(f"{SITE}/")
        elif rel.endswith(".html"):
            u = f"{SITE}/{rel[:-len('index.html')] if rel.endswith('index.html') else rel}"
            if u in known:                                # seulement les pages publiques du plan du site
                urls.append(u)
    return sorted(set(urls))


def main(argv: list[str]) -> None:
    dry = "--dry" in argv
    argv = [a for a in argv if a != "--dry"]
    if argv[:1] == ["--all"]:
        urls = from_sitemap()
    elif argv[:1] == ["--since"] and len(argv) == 2:
        urls = from_git(argv[1])
    else:
        urls = [u for u in argv if u.startswith(SITE + "/")]
    if not urls:
        print("Aucune page à signaler.")
        return
    k = key()
    body = {"host": "avote2027.fr", "key": k, "keyLocation": f"{SITE}/{k}.txt", "urlList": urls[:10000]}
    print(f"{len(urls)} adresse(s) :", *urls[:10], "…" if len(urls) > 10 else "", sep="\n  ")
    if dry:
        return
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("IndexNow :", r.status)
    except urllib.error.HTTPError as e:
        print("IndexNow :", e.code, e.read()[:300].decode("utf-8", "replace"))
        sys.exit(1 if e.code not in (202, 429) else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
