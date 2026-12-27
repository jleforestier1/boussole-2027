"""Pages publiques statiques (une par candidat, une par sujet) + sitemap, générées par build.py.

Elles reprennent exactement les données du questionnaire (positions, notes, sources), lisibles sans
JavaScript : moteurs de recherche, aperçus de liens sur les réseaux, lecteurs pressés.
Neutralité : ordre alphabétique du nom de famille partout, mêmes rubriques pour tous les candidats,
couleurs réservées aux thèmes, photos en noir et blanc.
"""
import hashlib
import html
import json
import re
import shutil
import unicodedata
from urllib.parse import quote, urljoin
from datetime import date

# Version de la feuille de style (empreinte du fichier) : un changement de style est vu tout de suite, malgré les caches.
OG_DIR = __import__("pathlib").Path(__file__).resolve().parent.parent / "docs" / "og"
CSS_V = hashlib.sha256((__import__("pathlib").Path(__file__).resolve().parent.parent / "docs" / "pages.css").read_bytes()).hexdigest()[:10]

SITE = "https://avote2027.fr/"
LABEL = {2: "Tout à fait d'accord", 1: "Plutôt d'accord", 0: "Position nuancée", -1: "Plutôt pas d'accord", -2: "Pas du tout d'accord"}
ORDER = [2, 1, 0, -1, -2]
STOP = {"le", "la", "les", "l", "de", "du", "des", "d", "a", "au", "aux", "en", "et", "ou", "un", "une", "devrait", "devraient",
        "etre", "il", "faut", "sur", "pour", "par", "qui", "que", "son", "sa", "ses", "y", "dans", "ne", "pas"}
FONTS = '<link rel="stylesheet" href="../fonts/fonts.css">'
LOGO = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8.5" y="2" width="7" height="6.5" rx="1" fill="currentColor"/><rect x="3.5" y="9" width="17" height="3.2" rx="1.2" fill="currentColor"/><rect x="5.2" y="12.2" width="13.6" height="9" rx="2" fill="none" stroke="currentColor" stroke-width="2"/></svg>'
ICON = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='16' fill='%23D3262E'/%3E%3Ccircle cx='16' cy='16' r='13.2' fill='%23fff'/%3E%3Ccircle cx='16' cy='16' r='10.6' fill='%231D3C9E'/%3E%3Crect x='13.3' y='8.6' width='5.4' height='5' rx='.8' fill='%23fff'/%3E%3Crect x='9.4' y='14.2' width='13.2' height='2.6' rx='1' fill='%23fff'/%3E%3Crect x='10.8' y='16.8' width='10.4' height='6.4' rx='1.6' fill='none' stroke='%23fff' stroke-width='1.8'/%3E%3C/svg%3E"

e = lambda s: html.escape(str(s or ""), quote=True)


def ascii_words(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).split()


def slug_name(nom: str) -> str:
    return "-".join(ascii_words(nom))


def slug_text(texte: str, maxw: int = 8) -> str:
    return "-".join([w for w in ascii_words(texte) if w not in STOP][:maxw])


def last_name_key(nom: str) -> str:
    rest = nom.split(" ", 1)[1] if " " in nom else nom
    rest = re.sub(r"^(de|du|d')\s*", "", rest)
    return " ".join(ascii_words(rest))


def short(s: str, n: int = 72) -> str:
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0].rstrip(" ,;:")
    return cut + "…"


def initials(nom: str) -> str:
    words = [w for w in re.split(r"[\s-]+", re.sub(r"^(de|du|le|la)\s+", "", nom, flags=re.I)) if w[:1].isupper()]
    return "".join(w[0] for w in words)[:2] or nom[:1]


def avatar(c: dict, prefix: str, cls: str = "") -> str:
    ph = c.get("photo")
    if not ph:
        return f'<span class="av {cls}" aria-hidden="true">{e(initials(c["nom"]))}</span>'
    pos = ph.get("pos") if re.fullmatch(r"[\d.]+% [\d.]+%", ph.get("pos") or "") else "50% 28%"
    z = min(3, max(1, float(ph.get("zoom") or 1)))
    if ph.get("mini") and "xl" not in cls.split():
        return f'<span class="av {cls}" aria-hidden="true"><img src="{prefix}{e(ph["mini"])}" alt="" loading="lazy"></span>'
    return (f'<span class="av {cls}" aria-hidden="true"><img src="{prefix}{e(ph["fichier"])}" alt="" loading="lazy" '
            f'style="object-position:{pos};transform-origin:{pos};transform:scale({z:g})"></span>')


def photo_credit(ph: dict) -> str:
    """Auteur, licence et page d'origine (Wikimedia Commons ou espace presse du candidat)."""
    lk = lambda u, t: f'<a href="{e(u)}" rel="noopener nofollow" target="_blank">{e(t)}</a>'
    lic = lk(ph["licence_url"], ph["licence"]) if ph.get("licence_url") else e(ph["licence"])
    lieu = "Wikimedia Commons" if ph["source"].startswith("https://commons.wikimedia.org/") else "espace presse du candidat"
    return f'{e(ph["auteur"])}, {lic}, {lk(ph["source"], lieu)}' + (f' ({e(ph["modif"])})' if ph.get("modif") else "")


DON = ""  # lien de dons, fixé par generate() depuis data/site.json
RESEAUX: dict = {}  # comptes où le fil est publié
CONTACT = ""  # adresse de contact (data/site.json), pour signaler une erreur sans compte
AUD = ""  # code GoatCounter (mesure d'audience anonyme), vide : rien


def compteur() -> str:
    """Mesure d'audience anonyme (GoatCounter, sans cookie) : chemin, titre, provenance, taille d'écran. Rien si aucun code."""
    if not re.fullmatch(r"[a-z0-9-]{2,40}", AUD):
        return ""
    js = 'function(p,t){try{var a=__AUD__;if(!a||navigator.doNotTrack==="1"||/^(localhost|127\\.|\\[::1\\])/.test(location.hostname))return;var q=new URLSearchParams({p:p,t:t||document.title,s:screen.width+","+screen.height+","+(window.devicePixelRatio||1),rnd:Math.random().toString(36).slice(2)});var r=document.referrer;if(r&&r.indexOf(location.origin)!==0)q.set("r",r.split("#")[0]);new Image().src="https://"+a+".goatcounter.com/count?"+q}catch(e){}}'.replace("__AUD__", json.dumps(AUD))
    return f"<script>({js})(location.pathname);</script>\n"


def page(*, title: str, desc: str, path: str, prefix: str, body: str, crumbs: list[tuple[str, str | None]]) -> str:
    url = SITE + path
    # Image d'aperçu propre à la page si tools/og_pages.py l'a produite, sinon l'image générale.
    og = "og/" + re.sub(r"\.html$", ".png", path)
    og = og if path.endswith(".html") and (OG_DIR.parent / og).is_file() else "og.png"
    ld = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": t, "item": urljoin(url, h) if h else url} for i, (t, h) in enumerate(crumbs)]},
        ensure_ascii=False).replace("</", "<\\/")
    nav = " <span aria-hidden=\"true\">›</span> ".join(f'<a href="{e(h)}">{e(t)}</a>' if h else f'<span>{e(t)}</span>' for t, h in crumbs)
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="article">
<meta property="og:locale" content="fr_FR">
<meta property="og:site_name" content="A voté !">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{SITE}{og}">
<meta property="og:image:alt" content="{e(title)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE}{og}">
<script>try{{var t=localStorage.getItem("avote-theme");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}}catch(e){{}}</script>
<link rel="icon" href="{ICON}">
{FONTS}
<link rel="stylesheet" href="{prefix}pages.css?v={CSS_V}">
<script type="application/ld+json">{ld}</script>
<script>if("serviceWorker" in navigator)addEventListener("load",function(){{navigator.serviceWorker.register("{prefix}sw.js").catch(function(){{}})}});</script>
{compteur()}</head>
<body>
<div class="wrap">
<div class="topbar"><header class="top"><a class="brand" href="{prefix}" aria-label="A voté ! Accueil"><span class="logo">{LOGO}</span><span class="btxt" aria-hidden="true"><span>A voté !</span><span class="bsub">Présidentielle 2027</span></span></a><a class="btn sm" href="{prefix}">Faire le test</a></header></div>
<nav class="crumbs" aria-label="Fil d'Ariane">{nav}</nav>
<main>
{body}
</main>
<footer>
<p>« A voté ! » est un outil indépendant et gratuit, sans affiliation politique. Chaque position est établie d'après une source publique (programme, déclaration, vote) ; sans source, elle est indiquée comme inconnue. <a href="{prefix}#v=methode">Méthode</a>.</p>
<p class="flinks"><a href="{prefix}#v=mentions">Mentions légales</a><a href="{prefix}#v=confidentialite">Confidentialité</a>{f'<a href="mailto:{e(CONTACT)}?subject=' + quote("Erreur à signaler") + '">Signaler une erreur</a>' if CONTACT else '<a href="https://github.com/jleforestier1/boussole-2027/issues/new" rel="noopener" target="_blank">Signaler une erreur</a>'}<a href="{prefix}calendrier/">Calendrier</a><a href="{prefix}enseignants/">Enseignants</a><a href="{prefix}presse/">Presse</a>{f'<a href="{prefix}equipes/">Équipes de campagne</a>' if CONTACT else ""}{f'<a href="{e(DON)}" rel="noopener" target="_blank">Soutenir</a>' if DON else ""}{"".join(f'<a href="{e(u)}" rel="me noopener" target="_blank">{e(n)}</a>' for n, u in RESEAUX.items())}</p>
</footer>
</div>
</body>
</html>
"""


def cta(prefix: str, text: str, deep: str = "") -> str:
    return (f'<aside class="cta"><div><b>Et vous, qu\'en pensez-vous ?</b><span>{text}</span></div>'
            f'<div class="ctab"><a class="btn" href="{prefix}">Faire le test (5 min)</a>'
            + (f'<a class="btn-ghost" href="{e(prefix + deep)}">Version interactive</a>' if deep else "") + '</div></aside>')


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
FIL_LABEL = {"candidature": "Candidature", "retrait": "Retrait", "ralliement": "Ralliement", "programme": "Programme",
             "proposition": "Proposition", "calendrier": "Calendrier"}


def date_fr(iso: str, jour: bool = True) -> str:
    d = date.fromisoformat(iso)
    return (f"{JOURS[d.weekday()]} " if jour else "") + f"{d.day}{'er' if d.day == 1 else ''} {MOIS[d.month - 1]} {d.year}"


def host(url: str) -> str:
    m = re.match(r"https?://(?:www\.)?([^/]+)", url or "")
    return m.group(1) if m else ""


def cand_fil(items: list) -> str:
    """Dernières entrées du fil de la campagne pour un candidat."""
    if not items:
        return ""
    lis = "".join(f'<li><a href="../fil/#{e(it["a"])}"><span class="ft">{FIL_LABEL[it["type"]]}</span> '
                  f'<span class="fd">{e(date_fr(it["date"], jour=False))}</span> <b>{e(it["titre"])}</b></a></li>' for it in items)
    return f'<section class="cfil"><h2>Dans le fil de la campagne</h2><ul>{lis}</ul><p><a href="../fil/">Tout le fil</a></p></section>'


def face_a_face(cands: list, qs: list, docs, known) -> tuple[list[str], dict]:
    """Pages « X ou Y : leurs positions comparées » pour chaque paire de candidats dont au moins la moitié
    des positions sont connues (règle mécanique, la même pour tous). Renvoie les chemins et, par candidat, ses pages."""
    shutil.rmtree(docs / "face-a-face", ignore_errors=True)
    (docs / "face-a-face").mkdir(parents=True)
    elig = [c for c in cands if sum(known(c, q["id"]) for q in qs) * 2 >= len(qs)]
    paths, par_cand, rows_idx, csv_rows = [], {}, [], []
    lab = lambda c, q: LABEL[c["positions"][q["id"]]["v"]]

    def src(c, q):
        u = c["positions"][q["id"]].get("src")
        return f' <a href="{e(u)}" rel="noopener nofollow" target="_blank">source</a>' if u and re.match(r"^https?://", u) else ""

    for i, a in enumerate(elig):
        for b in elig[i + 1:]:
            both = [q for q in qs if known(a, q["id"]) and known(b, q["id"])]
            if len(both) < 8:
                continue
            d = lambda q: abs(a["positions"][q["id"]]["v"] - b["positions"][q["id"]]["v"])
            acc = round(100 * sum(1 - d(q) / 4 for q in both) / len(both))
            same, opp = sum(d(q) == 0 for q in both), sum(d(q) >= 3 for q in both)
            slug = f"{a['slug']}-ou-{b['slug']}"
            path = f"face-a-face/{slug}.html"

            def li(q):
                return (f'<li><p class="st"><a href="../sujets/{q["slug"]}.html">{e(q["texte"])}</a></p>'
                        f'<p class="pv"><b>{e(a["nom"])}</b> : {e(lab(a, q))}.{src(a, q)}<br><b>{e(b["nom"])}</b> : {e(lab(b, q))}.{src(b, q)}</p></li>')
            far = sorted([q for q in both if d(q) >= 2], key=lambda q: -d(q))
            near = [q for q in both if d(q) <= 1]
            seul = [q for q in qs if known(a, q["id"]) != known(b, q["id"])]
            body = f"""<div class="fafh">{avatar(a, "../", "lg")}<span class="fafvs">ou</span>{avatar(b, "../", "lg")}</div>
<h1>{e(a["nom"])} ou {e(b["nom"])} : leurs positions comparées</h1>
<p class="lead">Sur les {len(both)} affirmations où leurs deux positions sont connues, {e(a["nom"])} ({e(a["parti"])}) et {e(b["nom"])} ({e(b["parti"])}) sont d'accord à <b>{acc} %</b> : même position sur {same}, positions opposées sur {opp}. L'accord est calculé comme pour vous : 100 % pour des positions identiques, 25 points de moins par cran d'écart.</p>
{cta("../", f"Répondez aux mêmes affirmations : êtes-vous plus proche de {e(a['nom'])} ou de {e(b['nom'])} ?", f"#c={a['id']}")}
<section class="theme"><h2>Là où ils s'opposent ({len(far)})</h2>{f'<ul class="plist">{"".join(li(q) for q in far)}</ul>' if far else '<p class="empty">Aucune affirmation avec plus d’un cran d’écart.</p>'}</section>
<section class="theme"><h2>Là où ils sont proches ({len(near)})</h2>{f'<ul class="plist">{"".join(li(q) for q in near)}</ul>' if near else '<p class="empty">Aucune.</p>'}</section>
{f'<details class="unknown"><summary>{len(seul)} affirmation{"s" if len(seul) > 1 else ""} où la position d’un seul des deux est connue</summary><ul>' + "".join(f'<li><a href="../sujets/{q["slug"]}.html">{e(q["texte"])}</a></li>' for q in seul) + '</ul></details>' if seul else ""}
<p><a href="../candidats/{a["slug"]}.html">Toutes les positions de {e(a["nom"])}</a> · <a href="../candidats/{b["slug"]}.html">Toutes les positions de {e(b["nom"])}</a> · <a href="./">Tous les face-à-face</a></p>"""
            (docs / path).write_text(page(title=f"{a['nom']} ou {b['nom']} : leurs positions comparées (présidentielle 2027)", path=path, prefix="../",
                desc=f"{a['nom']} et {b['nom']} sont d'accord à {acc} % sur {len(both)} sujets de la présidentielle 2027. Là où ils s'opposent, là où ils sont proches, avec les sources.",
                body=body, crumbs=[("A voté !", "../"), ("Face-à-face", "./"), (f"{a['nom']} ou {b['nom']}", None)]), encoding="utf-8")
            paths.append(path)
            for x, y in ((a, b), (b, a)):
                par_cand.setdefault(x["id"], []).append((y, slug))
            rows_idx.append((a, b, slug, acc))
            csv_rows.append([a["id"], a["nom"], b["id"], b["nom"], len(both), acc, same, opp, f"https://avote2027.fr/{path}"])
    secs = "".join(
        f'<section class="theme"><h2>{e(c["nom"])}</h2><ul class="links">' + "".join(f'<li><a href="{s_}.html">{e(c["nom"])} ou {e(o["nom"])}</a></li>' for o, s_ in par_cand.get(c["id"], [])) + "</ul></section>"
        for c in elig if par_cand.get(c["id"]))
    body = f"""<h1>Face-à-face : les candidats à la présidentielle 2027 comparés deux à deux</h1>
<p class="lead">Pour chaque paire de candidats dont au moins la moitié des positions sont connues, les sujets où ils s'opposent et ceux où ils se rejoignent, avec les sources. Cette règle est la même pour tous ; la liste s'allonge à mesure que les positions sont complétées.</p>
<p>Les taux d'accord de toutes ces paires sont téléchargeables en données ouvertes : <a href="../donnees/accords-entre-candidats.csv" download>fichier CSV</a>. Voir aussi les <a href="../accords/">accords inattendus</a> : des candidats que presque tout oppose, mais d'accord sur un point précis.</p>
{cta("../", "Et vous, de quels candidats êtes-vous le plus proche ?")}
{secs}"""
    (docs / "face-a-face/index.html").write_text(page(title="Face-à-face des candidats à la présidentielle 2027", path="face-a-face/", prefix="../",
        desc="Les candidats à la présidentielle 2027 comparés deux à deux : leurs points d'accord et de désaccord, sources à l'appui.",
        body=body, crumbs=[("A voté !", "../"), ("Face-à-face", None)]), encoding="utf-8")
    # Données ouvertes : taux d'accord entre chaque paire de candidats comparés (mêmes paires que les pages face-à-face).
    import csv as _csv, io as _io
    buf = _io.StringIO(); w = _csv.writer(buf, lineterminator="\n")
    w.writerow(["candidat_a_id", "candidat_a", "candidat_b_id", "candidat_b", "affirmations_communes", "taux_accord",
                "positions_identiques", "positions_opposees", "page_face_a_face"])
    w.writerows(csv_rows)
    (docs / "donnees").mkdir(exist_ok=True)
    (docs / "donnees/accords-entre-candidats.csv").write_text(buf.getvalue(), encoding="utf-8")
    return paths + ["face-a-face/"], par_cand



def accords_page(cands: list, qs: list, themes: dict, docs, known) -> list[str]:
    """Page « Accords inattendus » : même calcul mécanique que l'application (docs/index.html, accords()).
    Paires ayant au moins 12 positions connues en commun et un accord moyen inférieur à 50 %, qui ont exactement
    la même position (hors « nuancé ») sur une affirmation. Tri par accord croissant puis par nom ; chaque candidat
    et chaque affirmation au plus deux fois ; 12 paires au plus. Affirmation retenue : deux citations disponibles,
    puis la plus tranchée, puis la plus rare."""
    ACC_MIN, ACC_MAX, ACC_N, ACC_REP = 12, 0.5, 12, 2

    def v(c, q):
        return c["positions"][q["id"]]["v"]

    pairs = []
    for i, a in enumerate(cands):
        for b in cands[i + 1:]:
            com = [q for q in qs if known(a, q["id"]) and known(b, q["id"])]
            if len(com) < ACC_MIN:
                continue
            ag = sum(1 - abs(v(a, q) - v(b, q)) / 4 for q in com) / len(com)
            if ag >= ACC_MAX:
                continue
            same = [q for q in com if v(a, q) == v(b, q) and v(a, q) != 0]
            if same:
                pairs.append((ag, a, b, len(com), same))
    pairs.sort(key=lambda t: (t[0], last_name_key(t[1]["nom"]), last_name_key(t[2]["nom"])))
    qidx = {q["id"]: k for k, q in enumerate(qs)}

    def n_same(q, val):
        return sum(1 for c in cands if known(c, q["id"]) and v(c, q) == val)

    used, qused, out = {}, {}, []
    for ag, a, b, n, same in pairs:
        if used.get(a["id"], 0) >= ACC_REP or used.get(b["id"], 0) >= ACC_REP:
            continue
        opts = [q for q in same if qused.get(q["id"], 0) < ACC_REP]
        if not opts:
            continue

        def rank(q, a=a, b=b):
            both = a["positions"][q["id"]].get("cite") and b["positions"][q["id"]].get("cite")
            return (0 if both else 1, -abs(v(a, q)), n_same(q, v(a, q)), qidx[q["id"]])

        q = sorted(opts, key=rank)[0]
        out.append((ag, a, b, n, q))
        used[a["id"]] = used.get(a["id"], 0) + 1
        used[b["id"]] = used.get(b["id"], 0) + 1
        qused[q["id"]] = qused.get(q["id"], 0) + 1
        if len(out) >= ACC_N:
            break

    def col(c, q):
        p = c["positions"][q["id"]]
        src = p.get("src") if re.match(r"^https?://", p.get("src") or "") else None
        text = f'<q class="cite">{e(p["cite"])}</q>' if p.get("cite") else f'<p>{e(p.get("note", ""))}</p>'
        meta = (f'<a href="{e(src)}" rel="noopener nofollow" target="_blank">Source</a>' if src else "") + (f' ({e(p["date"])})' if p.get("date") else "")
        return (f'<div class="accc"><p class="accn">{avatar(c, "../")}<span><a href="../candidats/{c["slug"]}.html"><b>{e(c["nom"])}</b></a>'
                f'<span class="accp">{e(c["parti"])}</span></span></p>{text}<p class="pv">{meta}</p></div>')

    items = []
    for ag, a, b, n, q in out:
        slug = f'{a["slug"]}-ou-{b["slug"]}'
        faf = (docs / f"face-a-face/{slug}.html").exists()
        lien = f' <a href="../face-a-face/{slug}.html">Voir leur face-à-face</a>' if faf else ""
        items.append(
            f'<li class="acc" style="--c:var(--c-{q["theme"]})"><p class="tag">{e(themes[q["theme"]]["nom"])}</p>'
            f'<p class="st"><a href="../sujets/{q["slug"]}.html">{e(q["texte"])}</a></p>'
            f'<p class="pv">Tous les deux : <b>{e(LABEL[v(a, q)])}</b></p>'
            f'<div class="accg">{col(a, q)}{col(b, q)}</div>'
            f'<p class="accm">Sur les {n} sujets où l\'on connaît leurs deux positions, ils sont d\'accord à {round(ag * 100)} % en moyenne.{lien}</p></li>')
    liste = "".join(items) if items else "<li>Aucun accord de ce type pour l'instant.</li>"
    body = f"""<h1>Accords inattendus : quand des candidats que tout oppose disent la même chose</h1>
<p class="lead">Deux candidats à la présidentielle 2027 rarement d'accord… qui défendent pourtant la même position sur un sujet précis. Chaque position avec sa citation et sa source.</p>
{cta("../", "Et vous, de quels candidats êtes-vous le plus proche ?", "#v=accords")}
<ol class="acclist">{liste}</ol>
<section class="method"><h2>Comment cette liste est établie</h2><p>Calcul automatique à partir des positions sourcées, mis à jour avec elles. Sont retenues les paires de candidats dont on connaît au moins {ACC_MIN} positions en commun, qui sont d'accord à moins de {round(ACC_MAX * 100)} % en moyenne (100 % pour des positions identiques, 25 points de moins par cran d'écart) et qui ont exactement la même position sur une affirmation. Elles sont classées de la moins d'accord à la plus d'accord, puis par ordre alphabétique. Pour varier, chaque candidat et chaque affirmation apparaissent au plus {ACC_REP} fois ; l'affirmation retenue est d'abord celle où les deux positions ont une citation, puis la plus tranchée, puis celle que le moins de candidats partagent. Les taux d'accord de toutes les paires sont en <a href="../donnees/accords-entre-candidats.csv" download>données ouvertes</a>.</p></section>
<p><a href="../face-a-face/">Tous les face-à-face</a> · <a href="../sujets/">Tous les sujets</a> · <a href="../candidats/">Tous les candidats</a></p>"""
    (docs / "accords").mkdir(exist_ok=True)
    (docs / "accords/index.html").write_text(page(title="Accords inattendus entre candidats à la présidentielle 2027", path="accords/", prefix="../",
        desc="Des candidats à la présidentielle 2027 que presque tout oppose, mais d'accord sur un point précis : retraite, nucléaire, RIC… Citations et sources à l'appui.",
        body=body, crumbs=[("A voté !", "../"), ("Accords inattendus", None)]), encoding="utf-8")
    return ["accords/"]


def presse_page(data: dict, fil: list, docs, contact: str) -> list[str]:
    """Espace presse : présentation, chiffres clés calculés à chaque mise à jour, visuels, contact."""
    (docs / "presse").mkdir(parents=True, exist_ok=True)
    cands, qs = data["candidats"], data["questions"]
    pos = [p for c in cands for p in c["positions"].values() if isinstance(p.get("v"), int)]
    nbase = sum(1 for q in qs if not q.get("avance"))
    chiffres = [
        (len(cands), "candidats déclarés", "tous ceux qui ont annoncé leur candidature, selon la même règle"),
        (len(qs), "affirmations", f"{nbase} dans le questionnaire, {len(qs) - nbase} de plus dans la version approfondie"),
        (len(pos), "positions sourcées", f"dont {sum(1 for p in pos if p.get('cite'))} avec la citation exacte du candidat ou de son programme"),
        (len(fil), "faits au fil de la campagne", "depuis le 23 novembre 2026, sans sondages ni commentaires"),
        (2, "mises à jour par jour", "nouvelles positions, candidatures et retraits, fil de la campagne"),
    ]
    tuiles = "".join(f'<li><b>{n}</b><span class="k">{e(lab)}</span><span>{e(d)}</span></li>' for n, lab, d in chiffres)
    contact_html = (f'<a href="mailto:{e(contact)}">{e(contact)}</a>' if contact else
                    '<a href="https://github.com/jleforestier1/boussole-2027/issues/new" rel="noopener" target="_blank">formulaire public du projet</a>')
    visuels = "".join(f'<li><a href="../{f}" download>{e(t)}</a> <span class="small">({e(d)})</span></li>' for f, t, d in [
        ("icon-512.png", "Logo", "PNG 512 × 512"), ("og.png", "Visuel du site", "PNG 1200 × 630"),
        ("og-defi.png", "Visuel du défi entre proches", "PNG 1200 × 630"), ("og-duel.png", "Visuel du duel", "PNG 1200 × 630")])
    embed = '<iframe src="https://avote2027.fr/" title="A voté ! Quel candidat partage vos idées ?" width="100%" height="760" style="border:0;border-radius:16px" loading="lazy"></iframe>'
    widget_embed = '<iframe src="https://avote2027.fr/widget/" title="L\'affirmation du jour – A voté !" width="100%" height="380" style="border:0;max-width:640px" loading="lazy"></iframe>'
    body = f"""<h1>Espace presse</h1>
<p class="lead"><b>A voté !</b> est un comparateur gratuit, indépendant et sans publicité pour l'élection présidentielle de 2027. En 25 affirmations (5 minutes), ou 10 en version express, chacun découvre de quels candidats il est le plus proche. Chaque position des candidats renvoie à sa source : programme, déclaration ou vote.</p>
<ul class="chiffres">{tuiles}</ul>
<p class="small">Chiffres mis à jour automatiquement le {e(date_fr(data["maj"]))}.</p>
<h2>Le défi entre proches : « Confrontez vos amis. Si vous l'osez. »</h2>
<p><a href="../defi/"><img src="../og-defi.png" alt="Visuel du défi : « Tu crois connaître mes idées ? », toi contre moi, complicité et accord" width="1200" height="630" loading="lazy" style="width:100%;height:auto;border-radius:16px;border:2.5px solid var(--line)"></a></p>
<p>On dit qu'il ne faut jamais parler politique à table. Le défi propose l'inverse : chacun répond à 10 affirmations, puis envoie le lien à ses proches ou dans un groupe. Les autres doivent deviner ses réponses. Résultat : un score de complicité, un taux d'accord, un classement de « qui vous connaît le mieux »… et le sujet qui fâche. Le défi compare des idées, pas des camps, et rien n'est envoyé sur un serveur : les réponses voyagent dans le lien. Adresse directe : <a href="../defi/">avote2027.fr/defi/</a>.</p>
<p><b>En version groupe</b> : un lien posté dans la conversation de la famille ou des amis, chacun répond aux mêmes 10 affirmations, et tout le monde découvre qui pense comme qui : son allié, son contradicteur, le duo le plus soudé, le duo le plus opposé et le sujet qui divise le groupe. Aucun candidat n'y apparaît.</p>
<h2>Ce qui le distingue</h2>
<ul>
<li><b>Tout est sourcé</b> : programme officiel, déclaration ou vote, et la citation exacte pour {round(100 * sum(1 for p in pos if p.get('cite')) / max(len(pos), 1))} % des positions (affichée sous chaque position). Sans source vérifiable, la position reste « inconnue », jamais déduite de l'étiquette politique.</li>
<li><b>Strictement neutre</b> : les mêmes règles pour tous les candidats, publiées dans la <a href="../#v=methode">méthode</a> ; ordre alphabétique, photos en noir et blanc, couleurs réservées aux thèmes, réponses présentées de façon symétrique.</li>
<li><b>Vivant</b> : un <a href="../fil/">fil de la campagne</a> mis à jour matin et soir, relié au questionnaire. Chaque proposition sourcée met à jour la position du candidat, et le résultat de chacun signale ce qui a changé depuis sa dernière visite. Un journal public, chaîné et vérifiable, garde la trace de chaque modification.</li>
<li><b>Ludique</b> : un duel « qui est d'accord avec quoi ? » avec un niveau difficile qui oppose des candidats proches, un défi entre amis où l'on devine les réponses des autres, un candidat mystère à deviner chaque jour, des <a href="../accords/">« accords inattendus »</a> entre candidats que tout oppose, et une affiche « Mon programme » à partager, sans aucun candidat dessus.</li>
<li><b>Respectueux</b> : pas de compte, pas de cookie, pas de traceur ; les réponses restent dans le navigateur.</li>
<li><b>Transparent</b> : le code et toutes les données sont publics sur <a href="https://github.com/jleforestier1/boussole-2027" rel="noopener" target="_blank">GitHub</a>, et les positions sourcées sont téléchargeables en <a href="../donnees/positions.csv" download>fichier CSV</a>, comme les <a href="../donnees/accords-entre-candidats.csv" download>taux d'accord entre candidats</a>, aussi référencé sur <a href="https://www.data.gouv.fr/datasets/positions-sourcees-des-candidats-a-lelection-presidentielle-2027-a-vote" rel="noopener" target="_blank">data.gouv.fr</a>.{f' La fréquentation est publique elle aussi : <a href="https://{AUD}.goatcounter.com/" rel="noopener" target="_blank">statistiques de visite</a> (compteur anonyme, sans cookie, mis à jour chaque heure).' if AUD else ''}</li>
</ul>
<h2>Pour explorer</h2>
<ul>
<li><a href="../">Le questionnaire</a>, en version express, classique ou approfondie</li>
<li><a href="../candidats/">Les fiches des candidats</a> et <a href="../sujets/">les sujets</a> : qui est pour, qui est contre</li>
<li><a href="../face-a-face/">Les face-à-face</a> : deux candidats comparés, là où ils s'opposent et là où ils se rejoignent</li>
<li><a href="../fil/">Le fil de la campagne</a> (aussi en <a href="../fil.xml">RSS</a>)</li>
</ul>
<h2>Intégrer le questionnaire</h2>
<p>Rédactions, associations, enseignants : le questionnaire peut être intégré gratuitement, tel quel, dans une page.</p>
<pre class="code">{e(embed)}</pre>
<h2>Intégrer l'affirmation du jour</h2>
<p>Un petit encart qui change chaque jour : une affirmation du questionnaire, à laquelle on répond d'un geste avant de poursuivre le test sur le site. Sans cookie ni mesure d'audience. <a href="../widget/">Voir l'encart</a>.</p>
<pre class="code">{e(widget_embed)}</pre>
<h2>Enseignants</h2>
<p>Un <a href="../enseignants/">grand quiz par équipes</a> pour la classe, au vidéoprojecteur, calé sur le programme d'enseignement moral et civique : les institutions, le vote, s'informer pendant une campagne. Aucun candidat ni opinion, chaque réponse renvoie à un texte officiel.</p>
<h2>Visuels à télécharger</h2>
<ul>{visuels}</ul>
<h2>Qui est derrière ?</h2>
<p>Un particulier, bénévole, sans lien avec un parti, un candidat ou une organisation. Le site ne reçoit d'argent d'aucun parti ni candidat ; il est financé par des dons ponctuels de lecteurs, dont les montants sont publiés chaque mois. Les <a href="../#v=mentions">mentions légales</a> précisent le statut de l'éditeur.</p>
<h2>Contact</h2>
<p>Pour toute demande de la presse : {contact_html}.</p>"""
    (docs / "presse/index.html").write_text(page(title="Espace presse – A voté !, le comparateur sourcé de la présidentielle 2027", path="presse/", prefix="../",
        desc="A voté ! : comparateur gratuit, neutre et sourcé pour la présidentielle 2027. Chiffres clés, méthode, visuels et contact presse.",
        body=body, crumbs=[("A voté !", "../"), ("Espace presse", None)]), encoding="utf-8")
    return ["presse/"]


def enseignants_page(data: dict, docs) -> list[str]:
    """Page pour les enseignants : le mode classe et le déroulé d'une séance (EMC). Aucune donnée collectée."""
    (docs / "enseignants").mkdir(parents=True, exist_ok=True)
    cal = data.get("calendrier") or {}
    insc = next((x for x in cal.get("etapes", []) if x.get("id") == "inscription"), None)
    insc_txt = f" (jusqu'au {date_fr(insc['date'])})" if insc else ""
    bo = "https://www.education.gouv.fr/bo/2024/Hebdo24/MENE2413934A"
    body = f"""<h1>Enseignants : le grand quiz de la présidentielle</h1>
<p class="lead">Un jeu par équipes, au vidéoprojecteur, pour comprendre comment on élit le président de la République. Il suit le programme d'enseignement moral et civique de 3e et de terminale. Volontairement général : aucun candidat, aucune citation, aucune opinion. Gratuit, sans compte, sans collecte de données.</p>
<p><a class="btn" href="../#v=classe">Lancer une partie</a></p>
<h2>Le jeu</h2>
<p>De 2 à 4 équipes, trois manches, 3 ou 5 questions par manche (environ 25 ou 40 minutes). Vous pouvez ne garder qu'une ou deux manches.</p>
<ul>
<li><b>Les règles du jeu démocratique</b> : le mandat, la Constitution, qui vote les lois, qui nomme le Premier ministre, la dissolution, le chef des armées, l'intérim, les principes de la République, le rôle des partis, la proclamation des résultats.</li>
<li><b>Voter et élire</b> : qui peut voter et à quel âge, l'inscription{insc_txt}, la procuration, l'isoloir et le secret du vote, le vote blanc, les parrainages, la durée des mandats, les grandes dates du droit de vote (1944, 1974).</li>
<li><b>S'informer pendant une campagne</b> : distinguer un fait d'une opinion, les règles des sondages, le temps de parole dans les médias, ce que la loi appelle une « fausse information », le financement des campagnes.</li>
</ul>
<p>Après chaque question, l'encadré <b>« À retenir »</b> explique la réponse et renvoie au texte officiel : la Constitution (site du Conseil constitutionnel), service-public.gouv.fr ou vie-publique.fr. Les réponses sont mélangées à chaque partie. À la fin, un podium et le récapitulatif « Ce que la classe a appris », manche par manche, à imprimer.</p>
<h2>Lien avec le programme</h2>
<p>Le programme d'enseignement moral et civique publié au <a href="{bo}" rel="noopener">Bulletin officiel n° 24 du 13 juin 2024</a> s'applique en 3e et en terminale depuis la rentrée 2026, quelques mois avant l'élection.</p>
<ul>
<li><b>3e, « Faire vivre la démocratie »</b> : les règles du jeu démocratique (la Constitution et ses évolutions, comme l'élection du président au suffrage universel direct en 1962 et le quinquennat en 2000) ; l'opinion (information et désinformation, sondages, loi du 22 décembre 2018, distinction entre croyance, opinion et savoir) ; l'engagement collectif (campagnes électorales, élections et référendum, le vote n'étant pas obligatoire).</li>
<li><b>Terminale, « La vie démocratique : débat, délibération et prise de décision »</b> : le rôle des partis et le pluralisme (article 4 de la Constitution), l'opinion publique et les sondages, la fiabilité des sources, la légitimité des élus.</li>
</ul>
<p>En choisissant les manches, le jeu sert aussi au cycle 3 (le vote, la démocratie, les symboles de la République) et en seconde ou en première pour une révision rapide.</p>
<h2>Comment jouer</h2>
<ol>
<li>Choisissez les manches, formez les équipes et donnez-leur un nom à l'écran.</li>
<li>Chaque équipe écrit sa réponse (A, B, C ou D) sur une ardoise ou une feuille avant la fin du compte à rebours de 20 secondes.</li>
<li>Révélez la réponse, touchez les équipes qui ont trouvé (ou tapez 1, 2, 3, 4), puis lisez ensemble l'encadré « À retenir ».</li>
<li>Au clavier : flèche droite pour avancer, F pour le plein écran.</li>
</ol>
<h2>Une séance de 55 minutes</h2>
<ol>
<li><b>5 minutes : la règle du jeu.</b> On joue sur des faits établis par des textes officiels. Personne n'a à donner son opinion.</li>
<li><b>25 minutes : la partie courte</b> (9 questions, une manche après l'autre).</li>
<li><b>15 minutes : remonter à la source.</b> Par groupes, les élèves ouvrent la source d'une réponse et répondent : qui publie ce texte ? Est-ce un texte de loi, une fiche d'information officielle ? De quand date-t-il ? Puis chaque groupe écrit une phrase qui est un fait et une phrase qui est une opinion sur l'élection.</li>
<li><b>10 minutes : retour collectif.</b> Le récapitulatif « Ce que la classe a appris », puis, pour les élèves qui auront 18 ans, la vérification de l'inscription sur les listes électorales.</li>
</ol>
<h2>Neutralité</h2>
<p>Le quiz ne mentionne aucun candidat ni aucun parti, et ne demande l'avis de personne. Il porte sur les règles communes à tous : les institutions, le vote, l'information. Chaque réponse cite son texte de référence. Si une réponse vous paraît inexacte ou datée, {f'<a href="mailto:{e(CONTACT)}">écrivez-nous</a>' if CONTACT else 'signalez-le'}.</p>
<h2>Sans compte, sans collecte</h2>
<p>Pas d'inscription, pas de cookie, pas de publicité. Les scores restent à l'écran et disparaissent quand on ferme la page. Après une première visite, le site fonctionne aussi sans connexion.</p>"""
    (docs / "enseignants" / "index.html").write_text(page(
        title="Enseignants : le grand quiz de la présidentielle 2027 en classe – A voté !", path="enseignants/", prefix="../",
        desc="Un jeu par équipes gratuit et neutre pour la classe, calé sur le programme d'EMC de 3e et de terminale : les institutions, le vote, s'informer pendant une campagne. Sans candidat ni opinion, chaque réponse sourcée.",
        body=body, crumbs=[("A voté !", "../"), ("Enseignants", None)]), encoding="utf-8")
    return ["enseignants/"]


def mail_equipe() -> str:
    """Lien courriel pré-rempli pour compléter ou corriger une fiche : le même modèle pour tous les candidats."""
    corps = ("Candidat :\n\nAffirmation du questionnaire :\n\nLien public (site, vidéo, article) :\n\n"
             "Phrase exacte qui répond à l'affirmation :\n\nDate de publication :\n")
    return f"mailto:{CONTACT}?subject=" + quote("Compléter une fiche") + "&body=" + quote(corps)


def equipes_page(data: dict, docs) -> list[str]:
    """Page pour les candidats et leurs équipes : comment figurer sur le site, compléter ou corriger une fiche."""
    if not CONTACT:
        return []
    (docs / "equipes").mkdir(parents=True, exist_ok=True)
    qs = data["questions"]
    listes = "".join(
        f'<section class="theme" style="--c:var(--c-{t["id"]})"><h2>{e(t["nom"])}</h2><ul class="plist">'
        + "".join(f'<li><a href="../sujets/{q["slug"]}.html">{e(q["texte"])}</a></li>' for q in qs if q["theme"] == t["id"])
        + '</ul></section>' for t in data["themes"])
    body = f"""<h1>Candidats et équipes de campagne</h1>
<p class="lead">Comment figurer sur « A voté ! », compléter une fiche ou corriger une erreur. C'est gratuit, et les règles sont les mêmes pour tous.</p>
<p><a class="btn" href="{e(mail_equipe())}">Écrire à l'équipe</a></p>
<p>Ou directement à <a href="mailto:{e(CONTACT)}">{e(CONTACT)}</a>.</p>
<h2>Figurer sur le site</h2>
<p>Toute personne qui a annoncé publiquement sa candidature et ne l'a pas retirée est ajoutée, quels que soient sa notoriété ou ses soutiens. Il suffit d'un lien public vers cette annonce. Une fois publiée la liste officielle du Conseil constitutionnel, en mars 2027, seuls les candidats qui y figurent resteront dans l'outil.</p>
<h2>Ajouter ou modifier une position</h2>
<p>Envoyez, pour chaque affirmation :</p>
<ol>
<li><b>Un lien public</b> : votre site, votre programme, une vidéo, un article ou un vote. Une réponse donnée seulement par courriel ne peut pas servir de source, car les lecteurs ne pourraient pas la vérifier.</li>
<li><b>La phrase exacte</b> qui répond à l'affirmation, ou la minute dans une vidéo. Elle sera citée telle quelle.</li>
<li><b>La date</b> de publication. La position la plus récente fait foi.</li>
</ol>
<p>La phrase doit répondre à l'affirmation elle-même. Un principe général ou une étiquette politique ne suffit pas : dans ce cas, la position reste « inconnue », et l'affirmation ne compte pas pour ce candidat.</p>
<h2>Corriger une erreur</h2>
<p>Indiquez la position concernée et la source qui la contredit. La correction suit les mêmes règles.</p>
<h2>La photo</h2>
<p>C'est celle de l'article Wikipédia du candidat. À défaut, c'est le premier portrait de son espace presse, si la page autorise explicitement sa réutilisation (« à reprendre librement », licence Creative Commons…). Sinon, la fiche affiche ses initiales.</p>
<h2>Ce que nous ne faisons pas</h2>
<ul>
<li>Aucune position n'est ajoutée, retirée ou reformulée sans source publique, même à la demande du candidat.</li>
<li>Aucune mise en avant, payante ou non : les candidats sont présentés par ordre alphabétique, sauf dans les résultats du test, où l'ordre dépend des réponses de chacun.</li>
<li>Les affirmations du questionnaire ne sont pas adaptées à un candidat.</li>
</ul>
<p>Le détail des règles est dans la <a href="../#v=methode">méthode</a>, avec le journal public des modifications.</p>
<h2>Les {len(qs)} affirmations du questionnaire</h2>
<p>Ouvrez une affirmation pour lire l'explication et les positions déjà sourcées.</p>
{listes}"""
    (docs / "equipes" / "index.html").write_text(page(
        title="Candidats et équipes de campagne : figurer sur A voté !, compléter une fiche", path="equipes/", prefix="../",
        desc="Candidat à la présidentielle 2027 ou membre d'une équipe : comment figurer sur A voté !, ajouter une position sourcée ou corriger une erreur. Gratuit, mêmes règles pour tous.",
        body=body, crumbs=[("A voté !", "../"), ("Équipes de campagne", None)]), encoding="utf-8")
    return ["equipes/"]


def widget_page(data: dict, docs) -> None:
    """Encart à intégrer (iframe) : l'affirmation du jour, la même pour tous ce jour-là. Aucun cookie, aucune mesure d'audience,
    aucune ressource extérieure. Répondre ouvre le test sur le site avec cette première réponse."""
    (docs / "widget").mkdir(parents=True, exist_ok=True)
    themes = {t["id"]: t["nom"] for t in data["themes"]}
    qs = [{"id": q["id"], "t": q["texte"], "th": themes.get(q["theme"], "")} for q in data["questions"] if not q.get("avance")]
    js = json.dumps(qs, ensure_ascii=False).replace("</", "<\\/")
    html_ = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>L'affirmation du jour – A voté !</title><meta name="robots" content="noindex">
<style>
:root{{--ink:#13204A;--gr:#475079;--line:#C5CDE0;--paper:#F3F5FA}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:transparent}}
.w{{background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden;max-width:640px}}
.tri{{height:6px;background:linear-gradient(90deg,#1D3C9E 0 33.3%,#fff 33.3% 66.6%,#D3262E 66.6%)}}
.in{{padding:16px 18px 14px}}.k{{display:flex;justify-content:space-between;gap:10px;color:var(--gr);font-size:.85rem;font-weight:700}}
h1{{font-size:1.25rem;line-height:1.25;margin:10px 0 14px}}
.o{{display:grid;grid-template-columns:repeat(5,1fr);gap:6px}}
.o a{{display:flex;align-items:center;justify-content:center;text-align:center;min-height:52px;padding:6px 4px;border:1px solid var(--line);border-radius:12px;color:var(--ink);text-decoration:none;font-weight:700;font-size:.82rem;line-height:1.15}}
.o a:hover,.o a:focus-visible{{border-color:var(--ink);outline:none;background:var(--paper)}}
.f{{display:flex;justify-content:space-between;gap:10px;align-items:center;margin-top:12px;font-size:.8rem;color:var(--gr)}}.f a{{color:var(--ink);font-weight:700}}
@media (max-width:460px){{.o{{grid-template-columns:1fr}}.o a{{min-height:40px;justify-content:flex-start;padding:8px 12px}}}}
</style></head><body>
<div class="w"><div class="tri"></div><div class="in">
<p class="k" style="margin:0"><span>L'affirmation du jour</span><span id="th"></span></p>
<h1 id="q"></h1>
<div class="o" id="o" role="group" aria-label="Votre avis"></div>
<p class="f"><span>Répondez, puis comparez-vous aux candidats. Gratuit, neutre, sans compte.</span><a href="{SITE}" target="_blank" rel="noopener">A voté !</a></p>
</div></div>
<script>
(function(){{var Q={js};var d=Math.floor(Date.now()/864e5);var q=Q[((d%Q.length)+Q.length)%Q.length];
document.getElementById("q").textContent=q.t;document.getElementById("th").textContent=q.th;
var L=[[2,"Tout à fait d'accord"],[1,"Plutôt d'accord"],[0,"Neutre"],[-1,"Plutôt pas d'accord"],[-2,"Pas du tout d'accord"]];
document.getElementById("o").innerHTML=L.map(function(x){{return '<a target="_blank" rel="noopener" href="{SITE}#v=express&qa='+q.id+'.'+x[0]+'">'+x[1]+'</a>'}}).join("");}})();
</script></body></html>
"""
    (docs / "widget" / "index.html").write_text(html_, encoding="utf-8")


def ics(cal: dict) -> str:
    """Fichier agenda (iCalendar) des grandes étapes, en journées entières."""
    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//A vote 2027//Calendrier presidentielle//FR", "CALSCALE:GREGORIAN",
           "X-WR-CALNAME:Présidentielle 2027", "X-WR-TIMEZONE:Europe/Paris"]
    for x in cal["etapes"]:
        d = date.fromisoformat(x["date"])
        titre = x["titre"] + (" (date limite)" if x.get("statut") == "limite" else " (date prévue)" if x.get("statut") == "prevu" else "")
        desc = " ".join(t for t in (x.get("heure") and f"Avant {x['heure']}.", x.get("detail"), f"Source : {x['src']}") if t)
        out += ["BEGIN:VEVENT", f"UID:{x['id']}-2027@avote2027.fr", "DTSTAMP:20261207T000000Z",
                f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{date.fromordinal(d.toordinal() + 1):%Y%m%d}",
                f"SUMMARY:{esc(titre)}", f"DESCRIPTION:{esc(desc)}", f"URL:{SITE}calendrier/", "TRANSP:TRANSPARENT", "END:VEVENT"]
    out.append("END:VCALENDAR")
    lines = []
    for l in out:  # repli des lignes longues (RFC 5545 : 75 octets)
        b = l.encode()
        while len(b) > 74:
            cut = 74
            while (b[cut] & 0xC0) == 0x80:
                cut -= 1
            lines.append(b[:cut].decode()); b = b" " + b[cut:]
        lines.append(b.decode())
    return "\r\n".join(lines) + "\r\n"


def calendrier_page(cal: dict, docs) -> list[str]:
    """Calendrier officiel du scrutin : compte à rebours, étapes datées et sourcées, fichier agenda."""
    if not cal.get("etapes"):
        return []
    (docs / "calendrier").mkdir(parents=True, exist_ok=True)
    (docs / "calendrier/presidentielle-2027.ics").write_text(ics(cal), encoding="utf-8", newline="")
    today = date.today().isoformat()
    t1 = cal["tours"][0] if cal.get("tours") else cal["etapes"][-1]["date"]
    nxt = next((x["id"] for x in cal["etapes"] if x["date"] >= today), "")
    def li(x: dict) -> str:
        d = date.fromisoformat(x["date"])
        etat = "passe" if x["date"] < today else "next" if x["id"] == nxt else ""
        st = {"limite": "au plus tard", "prevu": "date prévue"}.get(x.get("statut", ""), "")
        quand = f'{JOURS[d.weekday()].capitalize()} {date_fr(x["date"], jour=False)}' + (f' à {x["heure"]}' if x.get("heure") else "")
        acts = "".join(f'<a class="btn sm" href="{e(x[k]["url"])}" rel="noopener" target="_blank">{e(x[k]["texte"])}</a>'
                       for k in ("action", "action2") if x.get(k))
        parts = [f'<span class="cal-n">Prochaine étape</span>',
                 f'<p class="cal-w">{e(quand)}' + (f' <span class="cal-s">{st}</span>' if st else "") + '</p>',
                 f'<h2>{e(x["titre"])}</h2>']
        if x.get("detail"):
            parts.append(f'<p>{e(x["detail"])}</p>')
        if acts:
            parts.append(f'<p class="cal-a">{acts}</p>')
        parts.append(f'<p class="fs"><a href="{e(x["src"])}" rel="noopener nofollow" target="_blank">Source : {e(host(x["src"]))}</a></p>')
        return (f'<li class="cal-e {etat}" data-d="{x["date"]}" id="{e(x["id"])}">'
                f'<time datetime="{x["date"]}"><span class="cd">{d.day}</span><span class="cm">{MOIS_COURT[d.month - 1]}</span></time>'
                f'<div class="cal-c">{"".join(parts)}</div></li>')

    jours = (date.fromisoformat(t1) - date.today()).days
    body = f"""<h1>Le calendrier de la présidentielle 2027</h1>
<div class="cal-j" data-t1="{t1}"><b id="calJ">{max(jours, 0)}</b><span>jours avant le premier tour, {"prévu " if cal.get("alerte") else ""}le {e(date_fr(t1))}</span></div>
<p class="lead">Les grandes étapes officielles du scrutin, de la convocation des électeurs au second tour. Chaque date renvoie à sa source.</p>
{f'<p class="cal-alerte" role="note"><b>Dates susceptibles de changer.</b> {e(cal["alerte"]["texte"])} <a href="{e(cal["alerte"]["src"])}" rel="noopener nofollow" target="_blank">Source : {e(host(cal["alerte"]["src"]))}</a></p>' if cal.get("alerte") else ""}
<p class="cal-dl"><a class="btn" href="presidentielle-2027.ics" download>Ajouter ces dates à mon agenda</a></p>
<ol class="cal">{"".join(li(x) for x in cal["etapes"])}</ol>
{cta("../", "En attendant le premier tour, comparez vos idées à celles des candidats.")}
<script>(function(){{var t=new Date().toISOString().slice(0,10),n=null;document.querySelectorAll(".cal-e").forEach(function(l){{var d=l.getAttribute("data-d");l.classList.remove("next");l.classList.toggle("passe",d<t);if(!n&&d>=t){{n=l;l.classList.add("next")}}}});var j=document.querySelector(".cal-j"),k=Math.round((new Date(j.getAttribute("data-t1")+"T12:00:00")-new Date(t+"T12:00:00"))/864e5);document.getElementById("calJ").textContent=Math.max(k,0)}})();</script>"""
    (docs / "calendrier/index.html").write_text(page(title="Présidentielle 2027 : le calendrier officiel (dates des tours, inscription, parrainages)", path="calendrier/", prefix="../",
        desc="Premier tour prévu le 18 avril 2027, second tour le 2 mai : toutes les dates clés de la présidentielle, avec leurs sources, et un fichier pour votre agenda.",
        body=body, crumbs=[("A voté !", "../"), ("Calendrier", None)]), encoding="utf-8")
    return ["calendrier/"]


def retraits_html(retraits: list) -> str:
    if not retraits:
        return ""
    lis = "".join(f'<li><b>{e(r["nom"])}</b> ({e(r["parti"])}) : {e(r["exclu"])}'
                  + (f' <a href="{e(r["src"])}" rel="noopener nofollow" target="_blank">Source</a>' if r.get("src") else "") + "</li>"
                  for r in sorted(retraits, key=lambda r: last_name_key(r["nom"])))
    return f'<section class="others"><h2>Ont retiré leur candidature</h2><ul>{lis}</ul></section>'


def fil_page(fil: list, cands: list, themes: dict, docs, retraits: list = ()) -> list[str]:
    """Le fil de la campagne : page publique et flux RSS. Faits datés et sourcés, aucun avis (règles : UPDATE.md)."""
    byid = {c["id"]: c for c in cands}
    gone = {r["id"]: r for r in retraits}
    (docs / "fil").mkdir(parents=True, exist_ok=True)
    days, html_days = {}, []
    for it in fil:
        days.setdefault(it["date"], []).append(it)
    for d, items in days.items():
        lis = []
        for k, it in enumerate(items):
            who = [byid[c] for c in it.get("candidats", []) if c in byid]
            left = [gone[c] for c in it.get("candidats", []) if c in gone]
            t = themes.get(it.get("theme"))
            lis.append(
                f'<li class="fi" id="f-{d}-{k}"><p class="fm"><span class="ft">{FIL_LABEL[it["type"]]}</span>'
                + (f'<span class="tag" style="--c:var(--c-{t["id"]})">{e(t["nom"])}</span>' if t else "") + "</p>"
                + f'<p class="fh">{e(it["titre"])}</p>'
                + (f'<p class="fw">' + "".join(f'<span class="who"><span class="av" aria-hidden="true">{e(initials(r["nom"]))}</span><span>{e(r["nom"])}</span></span>' for r in left)
                   + "".join(f'<a class="who" href="../candidats/{c["slug"]}.html">{avatar(c, "../")}<span>{e(c["nom"])}</span></a>' for c in who) + "</p>" if who or left else "")
                + (f'<q class="cite">{e(it["cite"])}</q>' if it.get("cite") else "")
                + f'<p class="fs"><a href="{e(it["src"])}" rel="noopener nofollow" target="_blank">Source : {e(host(it["src"]))}</a></p></li>')
        html_days.append(f'<section class="fday"><h2>{e(date_fr(d).capitalize())}</h2><ol class="flist">{"".join(lis)}</ol></section>')
    body = f"""<h1>Le fil de la campagne</h1>
<p class="lead">Chaque jour, les faits de la présidentielle 2027 : candidatures, programmes, propositions, avec les mots des candidats et la source. Pas de sondages, pas de commentaires.</p>
<p class="frss">Suivre le fil : <a href="../fil.xml">RSS</a>{"".join(f', <a href="{e(u)}" rel="me noopener" target="_blank">{e(n)}</a>' for n, u in RESEAUX.items())}{f' · <a href="{e(DON)}" rel="noopener" target="_blank">Soutenir ce suivi quotidien</a>' if DON else ""}</p>
<details class="unknown"><summary>Ce qui entre dans le fil, et ce qui n'y entre pas</summary><ul>
<li>Entrent : déclarations et retraits de candidature, ralliements, publications de programme, propositions nouvelles annoncées par un candidat, dates et décisions officielles.</li>
<li>N'entrent pas : sondages, petites phrases et attaques entre candidats, commentaires et analyses.</li>
<li>Chaque fait est daté et renvoie à sa source ; une proposition est citée avec les mots du candidat ou de son programme.</li>
<li>Au plus deux faits par candidat et par jour, et les nouveautés de tous les candidats sont recherchées, pas seulement celles des plus médiatisés.</li>
</ul></details>
{cta("../", "Comparez vos idées aux positions de chaque candidat, sources à l'appui.")}
{"".join(html_days) or '<p class="empty">Le fil commence bientôt.</p>'}"""
    (docs / "fil/index.html").write_text(page(title="Le fil de la campagne présidentielle 2027 : les faits, jour après jour", path="fil/", prefix="../",
        desc="Candidatures, programmes, propositions des candidats à la présidentielle 2027, jour après jour, avec les sources. Sans sondages ni commentaires.",
        body=body, crumbs=[("A voté !", "../"), ("Le fil de la campagne", None)]), encoding="utf-8")
    # Flux RSS
    from email.utils import format_datetime
    from datetime import datetime, timezone
    items = "".join(
        f"<item><title>{e(it['titre'])}</title><link>{SITE}fil/#f-{it['date']}-{days[it['date']].index(it)}</link>"
        f"<guid isPermaLink=\"false\">{e(it['date'] + '|' + it['titre'])}</guid>"
        f"<pubDate>{format_datetime(datetime.fromisoformat(it['date']).replace(hour=8, tzinfo=timezone.utc))}</pubDate>"
        f"<description>{e((('« ' + it['cite'] + ' » ') if it.get('cite') else '') + 'Source : ' + it['src'])}</description></item>"
        for it in fil[:50])
    (docs / "fil.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>A voté ! Le fil de la campagne</title><link>{SITE}fil/</link>
<description>Les faits de la présidentielle 2027, jour après jour, avec les sources.</description><language>fr</language>{items}</channel></rss>
""", encoding="utf-8")
    return ["fil/"]


def generate(data: dict, docs, fil: list = ()) -> list[str]:
    """Écrit docs/candidats/*.html, docs/sujets/*.html, docs/fil/, docs/sitemap.xml, docs/robots.txt. Renvoie les chemins publiés."""
    global DON, RESEAUX, AUD, CONTACT
    DON = data.get("don") or ""
    CONTACT = data.get("contact") or ""
    AUD = data.get("audience") or ""
    RESEAUX = data.get("reseaux") or {}
    themes = {t["id"]: t for t in data["themes"]}
    qs = data["questions"]
    cands = sorted(data["candidats"], key=lambda c: last_name_key(c["nom"]))
    known = lambda c, qid: isinstance((c["positions"].get(qid) or {}).get("v"), int)

    for d in ("candidats", "sujets"):
        shutil.rmtree(docs / d, ignore_errors=True)
        (docs / d).mkdir(parents=True)
    paths = [""]

    def pos_html(p: dict, prefix: str) -> str:
        src = p.get("src") if re.match(r"^https?://", p.get("src") or "") else None
        bits = [f'<b>{e(LABEL[p["v"]])}</b>']
        if p.get("note"):
            bits.append(f'. {e(p["note"])}')
        if src:
            bits.append(f' <a href="{e(src)}" rel="noopener nofollow" target="_blank">Source</a>')
        if p.get("date"):
            bits.append(f' ({e(p["date"])})')
        if p.get("cite"):
            bits.append(f'<q class="cite">{e(p["cite"])}</q>')
        return "".join(bits)

    faf_paths, faf = face_a_face(cands, qs, docs, known)
    paths += faf_paths

    # ---------- Pages candidats ----------
    for c in cands:
        n = sum(known(c, q["id"]) for q in qs)
        sections = []
        for t in data["themes"]:
            items = [q for q in qs if q["theme"] == t["id"] and known(c, q["id"])]
            if not items:
                continue
            lis = "".join(
                f'<li><p class="st">{e(q["texte"])}</p><p class="pv">{pos_html(c["positions"][q["id"]], "../")}</p>'
                f'<p class="more"><a href="../sujets/{q["slug"]}.html">Ce qu\'en pensent les autres candidats</a></p></li>'
                for q in items)
            sections.append(f'<section class="theme" style="--c:var(--c-{t["id"]})"><h2>{e(t["nom"])}</h2><ul class="plist">{lis}</ul></section>')
        unknown = [q for q in qs if not known(c, q["id"])]
        prog = c.get("programme_url") if re.match(r"^https?://", c.get("programme_url") or "") else None
        ph = c.get("photo")
        others = "".join(f'<li><a href="{o["slug"]}.html">{e(o["nom"])}</a></li>' for o in cands if o is not c)
        body = f"""<div class="hero">{avatar(c, "../", "xl")}<div><h1>{e(c["nom"])}</h1><p class="party">{e(c["parti"])}</p>
<p class="facts"><span class="pill">{n} position{"s" if n > 1 else ""} sourcée{"s" if n > 1 else ""} sur {len(qs)}</span>{f'<a class="pill" href="{e(prog)}" rel="noopener nofollow" target="_blank">Programme et site officiel</a>' if prog else ""}</p></div></div>
{f'<p class="statut">{e(c["statut"])}</p>' if c.get("statut") else ""}
<p class="lead">Les positions de {e(c["nom"])} sur les {len(qs)} sujets du questionnaire « A voté ! », chacune avec sa source.</p>
{cta("../", f"Répondez aux mêmes affirmations et voyez votre accord avec {e(c['nom'])} et avec chaque autre candidat.", f"#c={c['id']}")}
{cand_fil(data.get("filc", {}).get(c["id"], []))}
{"".join(sections) or '<p class="empty">Aucune position sourcée pour l’instant. Cette page sera complétée dès qu’une source sera publiée.</p>'}
{f'<details class="unknown"><summary>{len(unknown)} sujet{"s" if len(unknown) > 1 else ""} sans position connue</summary><ul>' + "".join(f'<li><a href="../sujets/{q["slug"]}.html">{e(q["texte"])}</a></li>' for q in unknown) + '</ul></details>' if unknown and n else ""}
{f'<p class="credit">Photo : {photo_credit(ph)}.</p>' if ph else ""}
{f'<p class="more">Vous faites partie de cette campagne ? <a href="../equipes/">Compléter ou corriger cette fiche</a></p>' if CONTACT else ""}
{f'<section class="others"><h2>Face-à-face</h2><ul class="links">' + "".join(f'<li><a href="../face-a-face/{s_}.html">{e(c["nom"])} ou {e(o["nom"])}</a></li>' for o, s_ in faf.get(c["id"], [])) + '</ul></section>' if faf.get(c["id"]) else ""}
<section class="others"><h2>Les autres candidats</h2><ul class="links">{others}</ul></section>"""
        desc = (f"Le programme de {c['nom']} ({c['parti']}) pour la présidentielle 2027, position par position : retraites, salaires, "
                f"immigration, énergie, Europe… Sources à l'appui, et votre accord avec ce candidat en 5 minutes.")
        path = f"candidats/{c['slug']}.html"
        (docs / path).write_text(page(title=f"{c['nom']} : programme et positions, présidentielle 2027", desc=desc, path=path, prefix="../",
                                      body=body, crumbs=[("A voté !", "../"), ("Candidats", "./"), (c["nom"], None)]), encoding="utf-8")
        paths.append(path)

    # ---------- Pages sujets ----------
    for i, q in enumerate(qs):
        t = themes[q["theme"]]
        groups = []
        for v in ORDER:
            cs = [c for c in cands if known(c, q["id"]) and c["positions"][q["id"]]["v"] == v]
            rows = "".join(
                f'<li>{avatar(c, "../")}<div><a class="nm" href="../candidats/{c["slug"]}.html">{e(c["nom"])}</a> <span class="pt">{e(c["parti"])}</span>'
                f'<p class="pv">{pos_html(c["positions"][q["id"]], "../").split("</b>", 1)[1].lstrip(". ") or ""}</p></div></li>' for c in cs)
            groups.append(f'<section class="grp"><h2><span class="cnt">{len(cs)}</span>{e(LABEL[v])}</h2>'
                          f'{f"<ul class=clist>{rows}</ul>" if cs else "<p class=none>Aucun candidat.</p>"}</section>')
        unk = [c for c in cands if not known(c, q["id"])]
        pour = sum(1 for c in cands if known(c, q["id"]) and c["positions"][q["id"]]["v"] > 0)
        contre = sum(1 for c in cands if known(c, q["id"]) and c["positions"][q["id"]]["v"] < 0)
        same_theme = [x for x in qs if x["theme"] == q["theme"] and x is not q]
        body = f"""<p class="tag" style="--c:var(--c-{t['id']})">{e(t["nom"])}</p>
<h1 class="q">{e(q["texte"])}</h1>
<p class="lead">Ce qu'en pensent les {len(cands)} candidats déclarés à l'élection présidentielle de 2027 : {pour} plutôt ou tout à fait d'accord, {contre} plutôt pas ou pas du tout d'accord, {len(unk)} sans position connue.</p>
{f'<p class="aide">{e(q["aide"])}</p>' if q.get("aide") else ""}
{cta("../", "Répondez à cette affirmation et aux autres : vous saurez de quels candidats vous êtes le plus proche.", f"#q={q['id']}")}
{"".join(groups)}
{f'<details class="unknown"><summary>Position inconnue pour {len(unk)} candidat{"s" if len(unk) > 1 else ""}</summary><p>' + ", ".join(f'<a href="../candidats/{c["slug"]}.html">{e(c["nom"])}</a>' for c in unk) + '</p></details>' if unk else ""}
<section class="others"><h2>Autres sujets : {e(t["nom"])}</h2><ul class="links">{"".join(f'<li><a href="{x["slug"]}.html">{e(x["texte"])}</a></li>' for x in same_theme) or "<li><a href=./>Tous les sujets</a></li>"}</ul>
<p><a href="./">Tous les sujets</a></p></section>"""
        desc = f"{short(q['texte'], 110)} Pour : {pour}, contre : {contre}. La position de chaque candidat à la présidentielle 2027, avec sa source."
        path = f"sujets/{q['slug']}.html"
        (docs / path).write_text(page(title=f"{short(q['texte'], 70)} Ce qu'en pensent les candidats 2027", desc=desc, path=path, prefix="../",
                                      body=body, crumbs=[("A voté !", "../"), ("Sujets", "./"), (t["nom"], None)]), encoding="utf-8")
        paths.append(path)

    # ---------- Index ----------
    cards = "".join(
        f'<li><a class="card" href="{c["slug"]}.html">{avatar(c, "../", "lg")}<b>{e(c["nom"])}</b><span>{e(c["parti"])}</span>'
        f'<small>{sum(known(c, q["id"]) for q in qs)} positions sourcées sur {len(qs)}</small></a></li>' for c in cands)
    body = f"""<h1>Les candidats à la présidentielle 2027 et leurs positions</h1>
<p class="lead">Les {len(cands)} personnes qui ont annoncé leur candidature, par ordre alphabétique. Ouvrez une fiche pour lire chacune de leurs positions et sa source.</p>
{cta("../", "Comparez vos idées à celles de chaque candidat en 25 affirmations.", "#v=candidats")}
<ul class="cards">{cards}</ul>
{retraits_html(data.get("retraits", []))}"""
    (docs / "candidats/index.html").write_text(page(title="Candidats à la présidentielle 2027 : programmes et positions sourcées", path="candidats/", prefix="../",
        desc=f"Les {len(cands)} candidats déclarés à la présidentielle 2027 et leurs positions sur {len(qs)} sujets, avec les sources.",
        body=body, crumbs=[("A voté !", "../"), ("Candidats", None)]), encoding="utf-8")
    paths.append("candidats/")

    secs = []
    for t in data["themes"]:
        lis = "".join(f'<li><a href="{q["slug"]}.html">{e(q["texte"])}</a></li>' for q in qs if q["theme"] == t["id"])
        secs.append(f'<section class="theme" style="--c:var(--c-{t["id"]})"><h2>{e(t["nom"])}</h2><ul class="links col">{lis}</ul></section>')
    body = f"""<h1>Qui est pour, qui est contre ? Les sujets de la présidentielle 2027</h1>
<p class="lead">Pour chacun des {len(qs)} sujets du questionnaire, la position de chaque candidat, avec sa source.</p>
{cta("../", "Donnez votre avis sur ces sujets et voyez de quels candidats vous êtes le plus proche.")}
{"".join(secs)}"""
    (docs / "sujets/index.html").write_text(page(title="Présidentielle 2027 : qui est pour, qui est contre, sujet par sujet", path="sujets/", prefix="../",
        desc=f"Retraites, SMIC, immigration, nucléaire, Europe, institutions… La position de chaque candidat à la présidentielle 2027 sur {len(qs)} sujets.",
        body=body, crumbs=[("A voté !", "../"), ("Sujets", None)]), encoding="utf-8")
    paths.append("sujets/")

    # Candidats retirés : leur ancienne adresse reste valable et indique le retrait.
    for r in data.get("retraits", []):
        path = f"candidats/{slug_name(r['nom'])}.html"
        body = f"""<h1>{e(r["nom"])}</h1><p class="party">{e(r["parti"])}</p>
<p class="statut">{e(r["exclu"])}{f' (<a href="{e(r["src"])}" rel="noopener nofollow" target="_blank">source</a>)' if r.get("src") else ""}.</p>
<p class="lead">Conformément à la règle d'inclusion du site, {e(r["nom"])} n'apparaît plus dans le questionnaire ni dans les comparaisons.</p>
{cta("../", "Comparez vos idées à celles des candidats encore en lice.", "#v=candidats")}
<p><a href="./">Tous les candidats</a></p>"""
        (docs / path).write_text(page(title=f"{r['nom']} : candidature retirée (présidentielle 2027)", path=path, prefix="../",
            desc=f"{r['nom']} ({r['parti']}) a retiré sa candidature à l'élection présidentielle de 2027.",
            body=body, crumbs=[("A voté !", "../"), ("Candidats", "./"), (r["nom"], None)]), encoding="utf-8")

    paths += fil_page(list(fil), cands, themes, docs, data.get("retraits", []))
    paths += presse_page(data, list(fil), docs, data.get("contact") or "")
    paths += calendrier_page(data.get("calendrier") or {}, docs)
    paths += enseignants_page(data, docs)
    paths += equipes_page(data, docs)
    paths += accords_page(cands, qs, themes, docs, known)
    widget_page(data, docs)

    # Page d'erreur (adresse inexistante) : liens absolus, car GitHub Pages la sert à n'importe quelle profondeur. Hors sitemap.
    nb = len(cands)
    body404 = f"""<h1>Cette page n'existe pas</h1>
<p class="lead">L'adresse est peut-être incomplète, ou la page a été déplacée. Tout le reste est là :</p>
<ul>
<li><a href="/">Faire le test</a> : 25 affirmations, 5 minutes, pour voir de quels candidats vous êtes le plus proche.</li>
<li><a href="/candidats/">Les {nb} candidats</a> et leurs positions sourcées.</li>
<li><a href="/fil/">Le fil de la campagne</a>, mis à jour matin et soir.</li>
<li><a href="/calendrier/">Le calendrier</a> de l'élection.</li>
</ul>"""
    html404 = page(title="Page introuvable – A voté !", path="404.html", prefix="/", desc="Cette page n'existe pas.",
                   body=body404, crumbs=[("A voté !", "/"), ("Page introuvable", None)])
    (docs / "404.html").write_text(html404.replace('<link rel="canonical"', '<meta name="robots" content="noindex">\n<link rel="canonical"', 1), encoding="utf-8")

    today = date.today().isoformat()
    (docs / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
        "".join(f"  <url><loc>{SITE}{p}</loc><lastmod>{today}</lastmod></url>\n" for p in paths) + "</urlset>\n", encoding="utf-8")
    (docs / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n", encoding="utf-8")
    return paths


def add_slugs(questions: list[dict], candidats: list[dict]) -> None:
    seen = set()
    for q in questions:
        s = slug_text(q["texte"]) or q["id"]
        if s in seen:
            s = f"{s}-{q['id']}"
        seen.add(s)
        q["slug"] = s
    seen = set()
    for c in candidats:
        s = slug_name(c["nom"]) or c["id"]
        if s in seen:
            s = f"{s}-{c['id']}"
        seen.add(s)
        c["slug"] = s
