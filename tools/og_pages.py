#!/usr/bin/env python3
"""Images d'aperçu (1200 × 630) des pages publiques : une par candidat, par face-à-face et par sujet.

Même gabarit pour tous : nom, parti, initiales (aucune photo, aucune couleur propre à un candidat),
aucun chiffre qui varie d'une mise à jour à l'autre. Les pages utilisent l'image si elle existe,
sinon l'image générale (docs/og.png) : une page nouvelle n'est donc jamais cassée.

Lancer après python3 build.py :  python3 tools/og_pages.py   (Chrome requis, quelques minutes ;
si Pillow est installé, les images sont réduites à 64 couleurs : environ 30 Ko au lieu de 85).
Seules les images dont le contenu a changé sont refaites (empreintes dans tools/og-pages.json).
"""
import hashlib
import html
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "og"
MANIF = ROOT / "tools" / "og-pages.json"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
sys.path.insert(0, str(ROOT / "tools"))
from pages import initials  # noqa: E402

try:
    from PIL import Image
except ImportError:
    Image = None

e = html.escape
LOGO = ('<svg viewBox="0 0 24 24"><rect x="8.5" y="2" width="7" height="6.5" rx="1" fill="#fff"/><rect x="3.5" y="9" width="17" height="3.2" rx="1.2" fill="currentColor"/>'
        '<rect x="5.2" y="12.2" width="13.6" height="9" rx="2" fill="none" stroke="currentColor" stroke-width="2"/></svg>')

CSS = """
:root { --paper: #F3F5FA; --sheet: #FFFFFF; --ink: #13204A; --graphite: #475079; --yel: #D4E1FF;
  --c-eco: #E89B2C; --c-immi: #17998C; --c-eco_logie: #45A34B; --c-monde: #3A6FE0; --c-instit: #8A5CD6; --c-societe: #E4577A; }
* { box-sizing: border-box; }
html, body { margin: 0; width: 1200px; height: 630px; overflow: hidden; }
body { background: var(--paper); color: var(--ink); font-family: "Atkinson Hyperlegible Next", system-ui, sans-serif; position: relative; }
.stripe { position: absolute; inset: 0 0 auto 0; height: 16px; background: linear-gradient(90deg, #1D3C9E 0 33.4%, #fff 0 66.6%, #D3262E 0); }
.brand { position: absolute; left: 72px; top: 62px; display: inline-flex; align-items: center; gap: 14px; font-family: "Bricolage Grotesque", sans-serif; font-weight: 800; font-size: 32px; }
.brand small { font-family: "Atkinson Hyperlegible Next", sans-serif; font-weight: 700; font-size: 24px; color: var(--graphite); margin-left: 6px; }
.logo { width: 52px; height: 52px; border-radius: 50%; display: grid; place-items: center; background: radial-gradient(closest-side, #1D3C9E 0 72%, #fff 0 86%, #D3262E 0); color: #fff; box-shadow: 4px 4px 0 var(--ink); }
.logo svg { width: 27px; height: 27px; }
.main { position: absolute; left: 72px; top: 150px; bottom: 120px; display: flex; flex-direction: column; justify-content: center; }
h1 { font-family: "Bricolage Grotesque", sans-serif; font-weight: 800; line-height: .98; letter-spacing: -0.035em; margin: 0 0 22px; }
.sub { margin: 0; font-size: 30px; line-height: 1.3; color: var(--graphite); }
.sub b { color: var(--ink); }
.foot { position: absolute; left: 72px; right: 72px; bottom: 52px; display: flex; justify-content: space-between; align-items: center; font-size: 26px; font-weight: 700; }
.btn { background: var(--ink); color: #fff; border-radius: 999px; padding: 14px 30px; font-size: 26px; font-weight: 800; box-shadow: 5px 5px 0 #D3262E; }
.url { color: var(--graphite); }
.p { width: 230px; height: 230px; border-radius: 50%; border: 6px solid var(--ink); box-shadow: 10px 10px 0 var(--ink); background: var(--sheet);
  display: grid; place-items: center; font-family: "Bricolage Grotesque", sans-serif; font-weight: 800; font-size: 104px; letter-spacing: -0.03em; }
.one { position: absolute; right: 96px; top: 150px; }
.pair { position: absolute; right: 70px; top: 120px; width: 420px; height: 300px; }
.pair .p { position: absolute; width: 190px; height: 190px; font-size: 84px; }
.pair .a { left: 0; top: 0; } .pair .b { right: 0; top: 96px; }
.ou { position: absolute; z-index: 3; left: 168px; top: 92px; font-family: "Bricolage Grotesque", sans-serif; font-style: italic; font-weight: 800; font-size: 72px; color: #fff;
  -webkit-text-stroke: 4px var(--ink); paint-order: stroke fill; text-shadow: 5px 5px 0 #D3262E; transform: rotate(-8deg); }
.tag { display: inline-block; align-self: flex-start; border: 3px solid var(--ink); border-radius: 999px; padding: 4px 18px; font-weight: 800; font-size: 24px; margin-bottom: 22px;
  background: color-mix(in srgb, var(--c) 22%, #fff); box-shadow: 4px 4px 0 var(--ink); }
"""


def doc(inner: str, fonts: str) -> str:
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><link rel="stylesheet" href="{fonts}"><style>{CSS}</style></head><body>'
            f'<div class="stripe"></div><div class="brand"><span class="logo">{LOGO}</span>A voté !<small>Présidentielle 2027</small></div>'
            f'{inner}<div class="foot"><span class="url">avote2027.fr</span><span class="btn">Faire le test (5 min)</span></div></body></html>')


def fit(text: str, width: int, big: int, small: int, lines: int = 3) -> int:
    """Taille de police : la plus grande qui tient (estimation de largeur de caractère, Bricolage gras ≈ 0,52 em)."""
    for size in range(big, small - 1, -2):
        per_line = max(1, int(width / (size * 0.52)))
        n, cur = 1, 0
        for w in text.split():
            add = len(w) + (1 if cur else 0)
            if cur + add > per_line:
                n, cur = n + 1, len(w)
            else:
                cur += add
        if n <= lines:
            return size
    return small


def items(d: dict):
    themes = {t["id"]: t for t in d["themes"]}
    cands = {c["slug"]: c for c in d["candidats"]}
    for c in d["candidats"]:
        size = fit(c["nom"], 660, 104, 64, 2)
        inner = (f'<div class="main" style="right:440px"><h1 style="font-size:{size}px">{e(c["nom"])}</h1>'
                 f'<p class="sub"><b>{e(c["parti"])}</b></p><p class="sub" style="margin-top:18px">Ses positions sur la présidentielle 2027, sujet par sujet, avec les sources.</p></div>'
                 f'<div class="one"><div class="p">{e(initials(c["nom"]))}</div></div>')
        yield f"candidats/{c['slug']}", inner
    for f in sorted((DOCS / "face-a-face").glob("*-ou-*.html")):
        s = f.stem
        pair = next(((a, b) for a in cands for b in cands if s == f"{a}-ou-{b}"), None)
        if not pair:
            continue
        a, b = cands[pair[0]], cands[pair[1]]
        title = f"{a['nom']} ou {b['nom']} ?"
        size = fit(title, 640, 84, 52, 3)
        inner = (f'<div class="main" style="right:500px"><h1 style="font-size:{size}px">{e(a["nom"])} ou {e(b["nom"])}&nbsp;?</h1>'
                 f'<p class="sub">Leurs positions comparées, <b>sujet par sujet</b>, avec les sources.</p></div>'
                 f'<div class="pair"><div class="p a">{e(initials(a["nom"]))}</div><span class="ou">ou</span><div class="p b">{e(initials(b["nom"]))}</div></div>')
        yield f"face-a-face/{s}", inner
    for q in d["questions"]:
        t = themes[q["theme"]]
        size = fit(q["texte"], 1040, 70, 44, 3)
        inner = (f'<div class="main" style="right:72px;top:140px"><span class="tag" style="--c:var(--c-{e(t["id"])})">{e(t["nom"])}</span>'
                 f'<h1 style="font-size:{size}px">{e(q["texte"])}</h1>'
                 f'<p class="sub">Qui est pour, qui est contre ? <b>La position de chaque candidat</b>, avec sa source.</p></div>')
        yield f"sujets/{q['slug']}", inner


def main() -> int:
    s = (DOCS / "data.js").read_text(encoding="utf-8")
    d = json.loads(s[s.index("{"):s.rindex("}") + 1])
    manif = json.loads(MANIF.read_text()) if MANIF.exists() else {}
    fonts = (DOCS / "fonts" / "fonts.css").as_uri()
    done = skipped = 0
    keep = {}
    with tempfile.TemporaryDirectory() as tmp:
        for key, inner in items(d):
            page = doc(inner, fonts)
            h = hashlib.sha256((CSS + page.replace(fonts, "")).encode()).hexdigest()[:16]
            out = OUT / f"{key}.png"
            keep[key] = h
            if manif.get(key) == h and out.exists():
                skipped += 1
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            src, png = pathlib.Path(tmp) / "p.html", pathlib.Path(tmp) / "p.png"
            src.write_text(page, encoding="utf-8")
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                            "--window-size=1200,630", "--virtual-time-budget=4000", f"--screenshot={png}", src.as_uri()],
                           check=True, capture_output=True)
            if Image:
                Image.open(png).convert("RGB").quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out, optimize=True)
            else:
                shutil.copyfile(png, out)
            done += 1
            print(f"{key}.png", flush=True)
    # Images de pages disparues (candidat retiré, sujet supprimé) : supprimées.
    for old in set(manif) - set(keep):
        (OUT / f"{old}.png").unlink(missing_ok=True)
    MANIF.write_text(json.dumps(keep, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{done} image(s) faite(s), {skipped} inchangée(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
