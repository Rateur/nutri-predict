# Gestion de projet (C16)

## Méthode

Projet mené seul : **Kanban et lots courts**, sans prétendre à des rituels d'équipe qui n'ont pas eu lieu.

| Rôle | Tenu par |
|---|---|
| Product owner : priorise le backlog selon les critères du référentiel | l'apprenant |
| Développeur | l'apprenant |
| Parties prenantes : retours sur les livrables | formateur Simplon, jury |

| Pratique | Quand | Trace |
|---|---|---|
| Choisir le lot suivant dans le backlog | avant chaque lot | cartes estimées en points, trois au plus « En cours » |
| Revue | à chaque fusion | tests lancés en local, commit de merge, carte déplacée ; CI sur `dev` et `main` depuis le 5 décembre, sur chaque pull request depuis le 22 |
| Bilan | fin de lot, ou après un incident | [incidents](incidents/), décisions abandonnées ci-dessous |

**Cadence réelle**, lisible dans Git : première version les 28 et 29 octobre 2026 ; refonte complète en deux journées
intensives, les 5 et 6 décembre (environ 160 commits) ; corrections après audit à partir du 20 décembre. Dans une équipe,
j'ajouterais ce que ce rythme ne permettait pas : un point quotidien et une rétrospective à date fixe.

## Outils de pilotage

- **Kanban** : tenu sur Notion pendant le projet, puis repris tel quel sur [GitHub Projects](https://github.com/users/Rateur/projects/4), à côté du
  code et public. Colonnes Backlog → À faire → En cours (3 cartes au plus) → En revue → Fait / Abandonné.
  Chaque carte porte son lot (champ « Sprint »), les épreuves et compétences visées, la branche Git et les points.
  Vues : Kanban, Sprints, Compétences, Incidents et bugs, Abandons motivés, Backlog ; graphique des points par lot.
  Automatisations : une issue ou une pull request du dépôt entre dans le Backlog, passe En cours quand une pull
  request la référence et Fait à la fusion.
- **Backlog** : les cartes « Backlog » et « À faire » du même tableau, priorisées (haute, moyenne, basse).
- **Git** : `main` toujours stable, `dev` intégration, une branche par sujet (`feature/*`, `fix/*`, `docs/*`,
  `chore/*`), fusion avec commit de merge (`--no-ff`) pour garder la trace de chaque sujet dans l'historique.
- **CI** : chaque push sur ces branches lance les tests. Depuis le 22 décembre 2026, une branche entre dans `dev` par une
  pull request, fusionnée une fois la CI verte ; avant, les fusions se faisaient en local
  (la « pull request #2 » d'octobre, visible dans l'historique, vient du premier dépôt, remplacé par celui-ci le 5 décembre).

## Lots

| Lot | Objectif | Livré |
|---|---|---|
| S1 Cadrage & veille | Comprendre le retour du jury et le référentiel, choisir l'approche | Audit, référentiel, Kanban, stratégie Git, veille, benchmark |
| S2 Données | Données réelles, base RGPD, API de données | Pipeline 5 sources, nettoyage, Merise, registre, purge, API `/data` |
| S3 Modèles IA | Modèle supervisé et estimation personnelle | Masse grasse (MAE −15 % vs RFM), Kalman, Hall |
| S4 Application | API, chatbot, interface | JWT, coach, chatbot outillé, interface accessible |
| S5 MLOps & monitoring | Industrialiser | CI, CD, MLOps, Prometheus / Grafana / Alertmanager, 2 incidents résolus |
| S6 Soutenance | Préparer l'oral | Rapports, diaporama chronométré, répétitions |

## Décisions abandonnées (et pourquoi)

| Piste | Raison de l'abandon |
|---|---|
| Garder l'ancien RandomForest | Cible simulée par une formule : retour du jury |
| Jeu MyFitnessPal | Pas de poids, accès sur demande, données collectées par scraping |
| Comparer les équations de métabolisme sur CALERIE | Portail d'accès indisponible, conditions non confirmées |
| Interface Streamlit | Montre mal l'API et le front (C10, C17) |
| Gemini gratuit | CGU 2026 : interdit pour des utilisateurs européens et pour l'avis médical |
| Hébergement Hugging Face Spaces Docker | Devenu payant en 2026 |

## Suivi de l'avancement

Le Kanban (cartes et points par colonne) et le graphique des points par lot servent d'indicateurs.
