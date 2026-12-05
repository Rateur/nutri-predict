# Gestion de projet (C16)

## Méthode

Kanban avec des **sprints d'une semaine** (inspiré de Scrum, adapté à une équipe d'une personne) :

| Rôle | Tenu par |
|---|---|
| Product owner : priorise le backlog selon les critères du référentiel | l'apprenant |
| Développeur | l'apprenant |
| Parties prenantes : retours sur les livrables | formateur Simplon, jury (session 2026), testeurs volontaires |

| Rituel | Quand | Objectif partagé |
|---|---|---|
| Planification de sprint | lundi, 30 min | Choisir les cartes du sprint dans le backlog, estimées en points |
| Point quotidien (journal) | chaque jour, 5 min | Noter fait / à faire / blocage dans la carte en cours |
| Revue de sprint | vendredi, 30 min | Démontrer ce qui est fusionné dans `dev` ; mettre à jour le Kanban |
| Rétrospective | vendredi, 15 min | Une chose à garder, une à changer |
| Veille | lundi, 1 h | Voir [organisation de la veille](veille/organisation.md) |

## Outils de pilotage

- **Kanban** : tenu sur Notion pendant le projet, puis repris tel quel sur [GitHub Projects](https://github.com/users/Rateur/projects/4), à côté du
  code et public. Colonnes Backlog → À faire → En cours (3 cartes au plus) → En revue → Fait / Abandonné.
  Chaque carte porte le sprint, les épreuves et compétences visées, la branche Git et les points.
  Vues : Kanban, Sprints, Compétences, Incidents et bugs, Abandons motivés, Backlog ; graphique des points par sprint.
  Automatisations : une issue ou une pull request du dépôt entre dans le Backlog, passe En cours quand une pull
  request la référence et Fait à la fusion.
- **Backlog** : les cartes « Backlog » et « À faire » du même tableau, priorisées (haute, moyenne, basse).
- **Git** : `main` toujours stable, `dev` intégration, une branche `feature/*` ou `fix/*` par carte, fusion avec commit
  de merge (`--no-ff`) pour garder la trace de chaque fonctionnalité dans l'historique.
- **CI** : chaque push lance les tests ; une branche n'est fusionnée que verte.

## Sprints

| Sprint | Objectif | Livré |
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

Le Kanban (cartes et points par colonne) et le graphique des points par sprint servent d'indicateurs ; l'avancement en points
restants par sprint est reporté à chaque revue dans le tableau ci-dessus.
