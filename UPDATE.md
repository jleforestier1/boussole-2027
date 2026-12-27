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
   **À chaque passage, sans exception**, faire au moins ces recherches (sur les 7 derniers jours) : « retire sa candidature présidentielle 2027 », « renonce à la présidentielle 2027 », « se rallie » ou « apporte son soutien » + « présidentielle 2027 », « annonce sa candidature présidentielle 2027 ». Puis vérifier chaque fiche qui a un champ `statut` (vote interne en cours, etc.) : le vote a-t-il eu lieu ? Tout `retrait` du fil de la campagne (voir plus bas) doit être appliqué à la fiche dans le même passage.
   - Nouveau candidat → créer `research/<id>.json` (format identique aux autres fiches, 41 clés `q1`…`q41`).
     Puis sa photo : `python3 tools/photos.py <id>` (ou `python3 tools/photos.py <id> "Titre exact de l'article Wikipédia"` en cas d'homonymie). Le script ne prend que l'image principale de l'article Wikipédia, hébergée sur Wikimedia Commons, et enregistre auteur et licence dans `data/photos.json`. Ouvrir `docs/img/<id>.jpg` pour vérifier qu'il s'agit bien de la personne, puis régler `pos` et `zoom` dans `data/photos.json` pour que le visage soit centré et occupe environ les deux tiers du cercle, comme pour les autres. Sans article illustré : prendre le premier portrait de l'espace presse officiel du candidat **seulement si** la page autorise explicitement la réutilisation des photos (« à reprendre librement », licence Creative Commons…) ; un simple bouton « Télécharger » ne suffit pas. La réduire à 420 px de large dans `docs/img/<id>.jpg` et renseigner `data/photos.json` à la main (`auteur`, `licence`, `source` = la page presse, plus `licence_url` et `modif` si la licence les demande). Sinon : pas de photo (le site affiche les initiales). Ne jamais prendre une photo ailleurs.
   - Retrait confirmé → ajouter `"exclu": "Retrait le JJ/MM/AAAA"` (suivi, le cas échéant, de « : soutien à <Nom> ») et `"exclu_src": "https://…"` dans sa fiche. Elle est alors ignorée par `build.py`, mais conservée : le site affiche la liste « Ont retiré leur candidature » et l'ancienne page du candidat indique le retrait. Ajouter l'entrée `retrait` au fil et une entrée au journal.
   - Candidat sans photo dont l'article Wikipédia devient illustré → lancer `python3 tools/photos.py --all`, puis vérifier le cadrage de la même façon. Une photo d'espace presse est remplacée par celle de Wikipédia dès qu'elle existe (`python3 tools/photos.py <id>`).
   - Statut particulier (candidature suspendue à un vote, etc.) → champ `"statut"` court, neutre, et le retirer quand il n'est plus d'actualité.
2. **Positions** : chercher les nouveaux programmes publiés et les déclarations récentes. Ordre de priorité :
   1. combler les `null` (traiter d'abord les candidats ayant le plus de `null`, pour équilibrer l'effort) ;
   2. remplacer les sources secondaires (fiches de l'Institut Montaigne, sites d'information non référencés, reprises de dépêches) par une source primaire ou de presse de référence ;
   3. remplacer les sources antérieures à 2025 par des sources plus récentes quand elles existent.
   Limiter chaque passage à environ 70 recherches web au total, dont environ 26 pour le fil (voir « Le fil de la campagne ») ; ce qui n'est pas traité le sera au passage suivant.
3. **Générer** : `python3 build.py` doit se terminer sans erreur. Il régénère `docs/data.js`, les exports en données ouvertes `docs/donnees/positions.csv` et `docs/donnees/accords-entre-candidats.csv` et les pages publiques `docs/candidats/`, `docs/sujets/`, `docs/sitemap.xml` : elles font partie du commit (`git add -A`).
4. **Journal** : ajouter une entrée par changement significatif dans `data/journal.json`, au format `{"date": "AAAA-MM-JJ", "texte": "…"}`. Exemples : « Ajout de X (candidature annoncée le …) », « Retrait de Y », « Z : position mise à jour sur l'âge de la retraite (programme publié le …) », « 12 positions complétées pour W ». Pas d'entrée s'il n'y a rien de nouveau.
5. **Publier** : un seul commit par mise à jour, message en français résumant les changements, puis push sur `main` (GitHub Pages republie automatiquement). Si rien n'a changé, ne rien committer.

## Le fil de la campagne (`data/fil.json`)

Chaque matin, ajouter les faits nouveaux de la campagne depuis le dernier passage. Le fil rapporte **des faits, jamais des avis**.

**Le fil est le rendez-vous quotidien du site** : il ne doit jamais rester plusieurs jours sans nouvelle entrée quand la campagne avance. À **chaque passage** (matin et soir), avant les positions :

1. **Recherches générales** sur les dernières 36 heures (environ 6 recherches) : « présidentielle 2027 propose », « présidentielle 2027 programme », « candidat présidentielle 2027 annonce », « présidentielle 2027 candidature », « présidentielle 2027 soutien », plus le flux politique d'une source de référence (franceinfo, Le Monde, Public Sénat ou LCP).
2. **Tour des candidats par roulement** (environ 20 recherches) : trier les identifiants des fiches actives par ordre alphabétique et les répartir en trois groupes (1er, 4e, 7e… ; 2e, 5e, 8e… ; 3e, 6e, 9e…). Groupe du passage = (numéro du jour dans l'année × 2 + 0 le matin ou 1 le soir) modulo 3. Pour chaque candidat du groupe : sa page d'actualités ou de programme officielle si elle existe, puis une recherche presse « <Nom> présidentielle 2027 » sur les dernières 48 heures. Ainsi, chaque candidat est vérifié au moins toutes les 36 heures, quelle que soit sa notoriété.
3. Ajouter les faits qui passent les règles ci-dessous. Si une journée de campagne n'apporte vraiment aucun fait vérifiable, ne rien inventer : le fil reste tel quel.

Format d'une entrée (le fichier est trié du plus récent au plus ancien) :
```json
{"date": "2026-12-05", "type": "proposition", "candidats": ["id"], "theme": "eco", "titre": "…", "cite": "…", "src": "https://…"}
```
- `date` : jour du fait (AAAA-MM-JJ), pas le jour de la mise à jour.
- `type`, une seule valeur parmi :
  - `candidature` : déclaration de candidature, ou décision officielle qui ouvre ou ferme la possibilité de se présenter (Conseil constitutionnel, justice), rapportée sans commentaire ;
  - `retrait` : retrait d'une candidature ;
  - `ralliement` : un candidat déclaré soutient désormais un autre candidat ;
  - `programme` : publication d'un programme ou d'un chapitre de programme ;
  - `proposition` : nouvelle mesure annoncée par un candidat, avec ses propres mots ;
  - `calendrier` : date ou décision institutionnelle (dépôt des parrainages, liste officielle, dates du scrutin).
- `candidats` : identifiants des fiches concernées (liste vide pour `calendrier`).
- `theme` : facultatif, un des six thèmes du questionnaire.
- `titre` : 140 caractères maximum, une phrase factuelle au présent, sans adjectif évaluatif, construite sur le modèle « <Nom> propose de… », « <Nom> publie son programme sur… », « <Nom> annonce sa candidature », « <Nom> retire sa candidature », « <Nom> apporte son soutien à <Nom> ».
- `cite` : obligatoire pour `proposition` et `programme`, facultatif sinon. Extrait exact (300 caractères maximum) des mots du candidat ou de son programme, présent mot pour mot sur la page source.
- `src` : la page qui contient le fait (site officiel du candidat ou du parti, institution, presse de référence). Jamais les comparateurs ni Wikipédia.

Règles de neutralité du fil :
1. **Exclus** : sondages et intentions de vote, petites phrases et attaques entre candidats, commentaires, analyses, affaires sans décision officielle sur la candidature, audiences et chiffres de meeting.
2. **Équilibre** : au plus 2 entrées par candidat et par jour. Chercher les nouveautés de **tous** les candidats (sites officiels de ceux qui ont un `programme_url`, puis presse), pas seulement des plus médiatisés.
3. Une proposition déjà au fil n'y revient pas, sauf si elle change.
4. Si une proposition du fil correspond à une affirmation du questionnaire et passe le test d'énoncé explicite, mettre aussi à jour la position du candidat (avec la même source et la même citation).
5. Dans le doute sur un fait ou sur la neutralité d'une formulation : ne pas l'ajouter.

### Publication sur les réseaux
Les nouvelles entrées du fil (moins de 3 jours) sont publiées automatiquement sur Bluesky et Mastodon par la tâche GitHub `.github/workflows/social.yml` (`tools/social.py`), après chaque mise à jour de `data/fil.json`. Le message reprend l'entrée telle quelle : titre, citation, source, lien vers le fil. Une entrée du fil est donc publique dès son ajout : appliquer les règles du fil avec d'autant plus de soin. En plus, une « affirmation du jour » part chaque matin (passage de 7 h 35 UTC) : une affirmation du questionnaire prise à tour de rôle (rang calculé sur la date, jamais choisie à la main), le décompte des positions sourcées (d'accord, pas d'accord, nuancées) et le lien vers la page du sujet. Elle reflète donc directement les positions sourcées : toute position ajoutée ou corrigée apparaît dans le décompte. Ne jamais modifier `data/fil-publie.json` ni `data/social-quotidien.json` (tenus par la tâche GitHub).

## Le calendrier du scrutin (`data/calendrier.json`)
Grandes étapes officielles (page `/calendrier/`, fichier agenda et compte à rebours de l'accueil). À chaque passage, vérifier si l'une d'elles est devenue officielle ou a changé :
- **Décret de convocation des électeurs** : dès sa publication au Journal officiel, remplacer la date de l'étape `decret` par la date réelle de publication, retirer `"statut": "limite"`, mettre la source Légifrance, et ajouter une entrée `calendrier` au fil.
- **Liste officielle des candidats** (Conseil constitutionnel) : dès sa publication, mettre la date réelle, retirer `"statut": "prevu"`, source officielle, entrée `calendrier` au fil.
- **Dates du scrutin en discussion** (champ `alerte`) : tant que le gouvernement n'a pas tranché entre les 18 avril / 2 mai et les 11 / 25 avril, garder `alerte`. Dès que les dates sont fixées (annonce officielle ou décret) : mettre à jour `tours`, les étapes `tour1`, `tour2`, `campagne`, `inscription`, `parrainages`, `liste` et `decret` selon la source officielle (service-public.gouv.fr, Légifrance ou ministère de l'Intérieur), supprimer `alerte`, entrée `calendrier` au fil et entrée au journal.
- Ne jamais ajouter d'étape sans source officielle ou de presse nationale ; jamais de date de sondage, de débat télévisé ou de meeting.

## Soir du premier tour : mode second tour

Le site a un mode « second tour » : sur l'accueil et la page de résultat, un bandeau propose de se comparer aux deux finalistes, sur les sujets qui les séparent (même traitement pour les deux, ordre alphabétique). Il s'active par `data/site.json` :

```json
"second_tour": {"finalistes": ["id1", "id2"], "src": "https://…"}
```

- **Quand** : dès que le ministère de l'Intérieur publie des résultats du premier tour qui désignent sans ambiguïté les deux candidats qualifiés (passage suivant le 18 avril 2027 au soir, donc en principe celui du 19 avril à 8 h). En cas de doute sur la deuxième place, attendre la proclamation du Conseil constitutionnel.
- **Quoi** : les deux identifiants (`research/<id>.json`) et, dans `src`, l'adresse de la page officielle des résultats. `build.py` refuse tout autre format.
- **Ensuite** : entrée `calendrier` dans le fil (« X et Y qualifiés pour le second tour », avec la source officielle) et entrée au journal. Ne rien modifier d'autre : le bandeau disparaît seul après le jour du second tour.
- Avant le soir du premier tour, laisser `finalistes` vide. Ne jamais y mettre des candidats d'après des sondages ou des estimations.
