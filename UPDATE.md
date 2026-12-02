# Mise à jour automatique (2 fois par jour)

Ce fichier est le mode d'emploi de la routine qui met à jour « A voté ! ». Il s'applique aussi à toute mise à jour manuelle.

## Règles de neutralité (non négociables)

1. **Inclusion** : toute personne ayant annoncé publiquement sa candidature et ne l'ayant pas retirée. Aucune autre condition (notoriété, sondages, parti). Après la publication officielle par le Conseil constitutionnel (fin mars 2027), seuls les candidats officiels restent.
2. **Jamais de déduction** : une position n'est codée que sur la base d'une source explicite (programme, déclaration, vote). Sinon `null`.
   Test à appliquer à chaque position : la source contient-elle une phrase du candidat (ou de son programme) sur **la mesure elle-même**, ou sur son contraire direct ? Critiquer un adversaire, une formule polémique, la ligne de son parti ou le vote d'un autre élu ne suffit pas. Si on doit raisonner « donc il est pour / contre », c'est une déduction : `null`.
   Lire la source avant de coder : ouvrir la page (programme officiel en priorité, puis article). Un extrait de moteur de recherche ne suffit que s'il contient lui-même l'énoncé explicite.
   Avant de publier, relire chaque position modifiée avec sa source et annuler celles qui ne passent pas le test.
   Chaque nouvelle position porte un champ `cite` : la citation exacte, copiée mot pour mot depuis la source (300 caractères maximum).
3. **Même exigence pour tous** : même niveau de preuve, mêmes types de sources, même effort de recherche.
4. **Sources** : site officiel du candidat ou du parti, interview, compte rendu officiel, scrutin public, presse de référence. Les comparateurs (monvote2027, ElyséeScope, votons-2027, candidator…) servent à trouver des pistes, jamais de source.
5. **Position la plus récente** : si un candidat change d'avis, on code la nouvelle position et on le dit dans la note.
6. **Notes** : factuelles, neutres, sans adjectif évaluatif, 160 caractères maximum.
7. **Questions, calcul et présentation** : la routine ne modifie jamais `data/questions.json`, `docs/index.html`, `docs/pages.css`, `build.py` ni `tools/pages.py`.

## Étapes d'une mise à jour

1. **Liste des candidats** : vérifier les candidatures annoncées et les retraits depuis la dernière mise à jour (presse de référence, recensements comme candidator.fr ou Touteleurope pour repérer, puis confirmation par une source primaire ou de presse).
   - Nouveau candidat → créer `research/<id>.json` (format identique aux autres fiches, 41 clés `q1`…`q41`).
     Puis sa photo : `python3 tools/photos.py <id>` (ou `python3 tools/photos.py <id> "Titre exact de l'article Wikipédia"` en cas d'homonymie). Le script ne prend que l'image principale de l'article Wikipédia, hébergée sur Wikimedia Commons, et enregistre auteur et licence dans `data/photos.json`. Ouvrir `docs/img/<id>.jpg` pour vérifier qu'il s'agit bien de la personne, puis régler `pos` et `zoom` dans `data/photos.json` pour que le visage soit centré et occupe environ les deux tiers du cercle, comme pour les autres. Sans article illustré : pas de photo (le site affiche les initiales). Ne jamais prendre une photo ailleurs.
   - Retrait confirmé → ajouter `"exclu": "Retrait le JJ/MM/AAAA (source)"` dans sa fiche (elle est alors ignorée par `build.py`, mais conservée).
   - Candidat sans photo dont l'article Wikipédia devient illustré → lancer `python3 tools/photos.py --all`, puis vérifier le cadrage de la même façon.
   - Statut particulier (candidature suspendue à un vote, etc.) → champ `"statut"` court, neutre, et le retirer quand il n'est plus d'actualité.
2. **Positions** : chercher les nouveaux programmes publiés et les déclarations récentes. Ordre de priorité :
   1. combler les `null` (traiter d'abord les candidats ayant le plus de `null`, pour équilibrer l'effort) ;
   2. remplacer les sources secondaires (fiches de l'Institut Montaigne, sites d'information non référencés, reprises de dépêches) par une source primaire ou de presse de référence ;
   3. remplacer les sources antérieures à 2025 par des sources plus récentes quand elles existent.
   Limiter chaque passage à environ 60 recherches web au total ; ce qui n'est pas traité le sera au passage suivant.
3. **Générer** : `python3 build.py` doit se terminer sans erreur. Il régénère `docs/data.js` et aussi les pages publiques `docs/candidats/`, `docs/sujets/`, `docs/sitemap.xml` : elles font partie du commit (`git add -A`).
4. **Journal** : ajouter une entrée par changement significatif dans `data/journal.json`, au format `{"date": "AAAA-MM-JJ", "texte": "…"}`. Exemples : « Ajout de X (candidature annoncée le …) », « Retrait de Y », « Z : position mise à jour sur l'âge de la retraite (programme publié le …) », « 12 positions complétées pour W ». Pas d'entrée s'il n'y a rien de nouveau.
5. **Publier** : un seul commit par mise à jour, message en français résumant les changements, puis push sur `main` (GitHub Pages republie automatiquement). Si rien n'a changé, ne rien committer.
