# Accessibilité : audit du 6 décembre 2026

Deux audits indépendants, au regard de WCAG 2.2 niveau AA (et RGAA 4.1 pour l'application). Ils ont été faits dans Chrome piloté par Playwright :

- clavier, contrastes calculés depuis les couleurs CSS ;
- largeur de 320 px et zoom à 200 % ;
- espacement du texte (1.4.12) et couleurs forcées ;
- JavaScript coupé, mouvement réduit.

L'application a été testée avec une API simulée. Aucun lecteur d'écran réel (NVDA, VoiceOver) n'a été utilisé : les annonces des zones `aria-live` sont déduites des changements du DOM.

## Site de présentation (`site/`)

Aucun blocage. Défauts corrigés :

| Critère | Constat | Correction |
|---|---|---|
| 2.4.7 | Focus de la vidéo invisible : son contour de 1 px écrasait `:focus-visible` | Contour de 3 px sur `video:focus-visible` |
| 1.4.11 | Onglet choisi du nuage signalé par un soulignement jaune à 1,77:1, perdu en couleurs forcées | Carré vert plein devant la méthode choisie, bordé dans tous les cas |
| 1.4.10 | À 320 px, le tableau du banc d'essai élargissait la ligne du coach (354 px) | Trois colonnes courtes, sans défilement |
| 1.4.1 | Lien « Mentions légales » de la même couleur que le texte, sans soulignement | Lien sorti du paragraphe, dans la colonne Auteur du pied de page |
| 3.3.1 | Calculateur : une saisie hors bornes gardait l'ancien résultat sans rien dire | Champ marqué `aria-invalid`, bornes affichées |
| 4.1.3 | Le compteur animé du calculateur envoyait 44 annonces au lecteur d'écran | Une seule annonce, 500 ms après la saisie |
| 1.4.11 | Bordure des champs à 2,69:1, points du nuage à 1,8:1 | Bordure `#737F70` (3,5:1), points à 70 % d'opacité (3,2:1) |
| 1.3.1 | Quatre en-têtes de ligne vides dans le tableau des preuves | Une ligne par mesure, chacune avec son en-tête (`scope="row"`) |
| 1.2.1 | Vidéo sans équivalent textuel | « Ce que montre la vidéo », étape par étape |
| 1.4.10 | Bouton Copier qui masquait une partie de la commande à 320 px | Marge au-dessus du code |
| 1.4.13 | Étiquette du nuage impossible à fermer au clavier | Échap la ferme |

Corrigé aussi :

- touches Origine et Fin dans les onglets ;
- panneau du nuage atteignable au clavier ;
- noms courts pour les figures SVG, pour ne plus lire la légende deux fois ;
- textes des figures agrandis sur téléphone ;
- ordre de lecture du haut de page ;
- logo du pied de page décoratif ;
- échec de la copie annoncé.

Refonte du 22 décembre 2026, revérifiée dans Chrome de 320 à 1 920 px, en français et en anglais, sur l'accueil, les mentions légales et le lecteur de rapports :

- barre fixe avec la section en cours (`aria-current`) ; sur téléphone, un `popover` natif qu'Échap ferme et qui marche sans script ;
- aucun texte sous 16 px (hors figures), aucun défilement horizontal ;
- contraste mesuré sur les pixels, dégradés compris : 4,5:1 au moins ;
- rapports lus dans le lecteur PDF du navigateur, avec un sommaire en liens ; sur téléphone, le PDF s'ouvre dans le lecteur de l'appareil.

Le chiffre affiché sans script (2 290) ne correspondait pas au calcul (2 302). Il est désormais calculé par `app/science.py`.

La police du texte, [Luciole](https://www.luciole-vision.com/), a été dessinée pour les lecteurs malvoyants et validée par des études de lecture.

## Application (`app/static/`)

Aucun blocage. Défauts corrigés (non-régression : 5 tests de `tests/test_interface.py`, qui échouent tous sur l'ancien code) :

| Critère | Constat | Correction |
|---|---|---|
| 2.4.7 | Focus invisible sur les cases et les radios : `input:focus { outline: none }` annulait `:focus-visible` | Règle retirée : contour plein de 3 px |
| 2.4.1, 2.4.3 | Le lien « Aller au contenu » ramenait toujours à « Mon bilan » | Il mène au titre de la vue affichée, sans changer de vue |
| 3.3.1, 4.1.3 | Erreurs serveur avalées (ajout refusé, export, suppression…) ; date future possible dans le journal | Erreur affichée 8 s ; date ramenée à aujourd'hui |
| 1.4.10 | À 320 px, Journal et Modèle débordaient ; 12 cellules de nutriments masquées sous 560 px | Grilles `minmax(0, 1fr)`, tableaux défilants dans une région nommée, aucune colonne masquée |
| 2.4.11 | Champs cachés sous la barre de navigation collante au clavier | `scroll-padding-top`, barre non collante sur mobile |
| 2.4.3 | Focus perdu (sur `body`) après une erreur de connexion, un envoi au coach ou un retrait | Focus rendu au champ en erreur, au bouton, au « Retirer » voisin |
| 3.3.1 | Erreurs non reliées aux champs, messages collés sans ponctuation | `aria-invalid` et `aria-describedby`, messages en phrases, validation native à l'inscription |
| 1.1.1 | Graphiques nommés par leur légende : l'`aria-label` chiffré était écrasé | Nom chiffré, légende en description, pesées et prévision aussi en tableau |
| 1.4.11 | Points de pesée à 2,4:1, bande d'intervalle à 1,25:1 | 6,1:1, contour de bande à 4,5:1 |
| 1.4.3 | Nutri-Score B, C, D entre 3,3 et 4,4:1 | Plus de 5,2:1 |
| 3.3.2 | Placeholder seule étiquette (code-barres, question au coach) | Étiquettes visibles, « 8 à 14 chiffres » |
| 1.3.5 | Année de naissance sans `autocomplete` | `autocomplete="bday-year"` |

Corrigé aussi : titre de page par vue, focus sur le titre de la vue, suggestions du coach désactivées pendant l'envoi,
défilement sans animation si l'on réduit les mouvements, boutons « Ajouter {aliment} » nommés un par un.

Reste à faire : un passage avec NVDA ou VoiceOver, et des messages de validation de l'API en français (ceux de Pydantic
arrivent encore en anglais, rarement depuis la validation native).
