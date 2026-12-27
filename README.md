# A voté !

Questionnaire gratuit, indépendant et strictement apolitique : 25 affirmations pour savoir de quels candidats à la présidentielle 2027 on est le plus proche.

## Structure

```
docs/            ← le site publié (statique, aucune dépendance)
  index.html     ← page unique : accueil, thèmes, questions, résultats, méthode
  data.js        ← généré par build.py, ne pas modifier à la main
  img/           ← photos des candidats (Wikimedia Commons, ou espace presse si réutilisation autorisée)
  fonts/         ← polices hébergées sur le site (SIL Open Font License), aucune requête vers un tiers
  og.png         ← aperçu affiché quand le lien est partagé (généré par tools/og.sh)
  candidats/     ← une page publique par candidat (générée par build.py, lisible sans JavaScript)
  sujets/        ← une page publique par affirmation : qui est pour, qui est contre
  sitemap.xml    ← plan du site pour les moteurs de recherche (généré)
  pages.css      ← style des pages publiques
data/
  fil.json      ← le fil de la campagne : faits datés et sourcés, ajoutés chaque jour par la routine (règles dans UPDATE.md)
  fil-publie.json ← entrées du fil déjà publiées sur Bluesky et Mastodon (tenu par .github/workflows/social.yml)
  site.json     ← lien de dons, comptes Bluesky et Mastodon
  questions.json ← les 41 affirmations (25 + 16 de la version approfondie, marquées "avance"), thèmes et textes d'aide
  photos.json    ← crédits (auteur, licence, source) et cadrage de chaque photo
  journal.json   ← journal public des mises à jour
research/
  <candidat>.json ← positions sourcées de chaque candidat (une fiche par candidat)
  questions.md    ← grille de codage utilisée pour la recherche
build.py         ← vérifie les fiches, assemble docs/data.js et génère les pages publiques
tools/pages.py   ← gabarits des pages publiques (ordre alphabétique, mêmes rubriques pour tous)
tools/photos.py  ← récupère la photo de l'article Wikipédia d'un candidat
tools/og.html    ← maquette de l'aperçu de partage (neutre : aucun candidat) ; tools/og.sh la convertit en docs/og.png
```

## Mettre à jour les données

1. Modifier ou ajouter une fiche dans `research/` (même format que les autres : `v` de -2 à 2, ou `null` si aucune source ; `src` obligatoire dès qu'il y a une position ; `cite` = citation exacte, recommandée).
2. Lancer :

```bash
python3 build.py
```

Le script refuse de générer le site si une fiche est incomplète ou si une position n'a pas de source.

## Tester en local

```bash
python3 -m http.server 8027 --directory docs
```

puis ouvrir http://localhost:8027

## Héberger gratuitement

Le dossier `docs/` suffit : deux fichiers statiques, aucun serveur.

- **Netlify Drop** (le plus simple, sans compte Git) : glisser le dossier `docs/` sur https://app.netlify.com/drop
- **GitHub Pages** (en place) : le dossier `docs/` de la branche `main` est publié automatiquement à chaque push. Toujours lancer `python3 build.py` avant de committer.
- **Cloudflare Pages** : nouveau projet, dossier de sortie `docs`, aucune commande de build.

## Règles de neutralité (à respecter pour toute modification)

- Inclusion des candidats par une règle objective unique, appliquée sans exception (voir la page Méthode).
- Une position n'est jamais déduite de l'étiquette politique : sans source vérifiable, `null`.
- Affirmations formulées dans les deux sens ; ordre des thèmes, des questions et des candidats tiré au hasard.
- Aucune couleur ni logo de parti. Photos : l'image de l'article Wikipédia du candidat (licence libre) ou, à défaut, le premier portrait de son espace presse dont la réutilisation est explicitement autorisée ; toutes en noir et blanc, même cercle, même taille ; à défaut, les initiales.
- Même règle de calcul pour tous, publiée sur la page Méthode.
