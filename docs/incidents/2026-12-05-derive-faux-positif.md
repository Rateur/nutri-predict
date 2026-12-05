# Incident — fausse alerte de dérive causée par l'affichage du bilan

| | |
|---|---|
| Date | 05/12/2026 |
| Détecté par | Test du monitoring en bac à sable (métrique `nutripredict_input_drift_score`) |
| Composant | `app/coach_service.py`, `build_summary` |
| Gravité | Moyenne : aucune donnée fausse montrée à l'utilisateur, mais alerte de dérive erronée, journal des prédictions pollué et compteurs de prédictions surestimés |
| Suivi | Carte « Incident : fausse dérive des entrées » du [Kanban](https://github.com/users/Rateur/projects/4) |
| Correctif | Branche `fix/derive-faux-positif`, fusionnée dans `dev` |

## 1. Détection

Pendant le test de la chaîne de monitoring, un seul compte (le profil de démonstration) a rechargé son bilan 40 fois.
Les métriques exposées par `/metrics` ont alors affiché :

```
nutripredict_input_drift_score{feature="height_cm"} 1.045
nutripredict_input_drift_score{feature="sex"}       0.989
nutripredict_input_drift_score{feature="age"}       0.685
nutripredict_predictions_total{model_version="bodyfat-20261205-534fb15"} 40.0
```

Trois variables dépassent le seuil de 0,5 écart-type : la règle `DeriveDesEntrees` serait passée en *firing* au bout
de 30 minutes alors qu'**aucune nouvelle population** n'utilisait l'application.

## 2. Diagnostic

1. **Le compteur ne correspond à aucun usage réel** : 40 prédictions alors que l'utilisateur n'a jamais appelé
   `POST /api/v1/coach/bodyfat`.
2. **Le journal confirme** :
   `SELECT count(*), count(DISTINCT age || '-' || waist_cm) FROM journal_prediction;` → `46 | 1`.
   Une seule combinaison d'entrées, répétée.
3. **Remontée du code** : `GET /api/v1/coach/summary` → `build_summary` → `predict_bodyfat`, la fonction
   **instrumentée** (métriques, fenêtre de dérive, journal). Chaque affichage du bilan était donc compté comme une
   nouvelle prédiction.
4. **Cause racine** : confusion entre « afficher un résultat » et « servir une prédiction ». La fenêtre de dérive
   (200 dernières entrées) se remplissait des mesures d'une seule personne (29 ans, 178 cm, homme), très éloignées de la
   moyenne NHANES (37,6 ans, 167,6 cm, 50 % de femmes) : le score montait mécaniquement.

## 3. Reproduction en développement

Test automatisé `tests/test_monitoring.py::test_dashboard_views_do_not_inflate_predictions_or_drift` :
40 appels à `/api/v1/coach/summary` par le même compte, puis vérification du nombre de lignes du journal.

Sur le code d'avant correctif, le test échoue :

```
>  assert session.scalar(select(func.count(PredictionLog.id))) == before + 1
E  AssertionError: assert 40 == (0 + 1)
```

## 4. Correctif, étape par étape

1. Mémoriser, par utilisateur, le dernier profil compté : `(jour, entrées du modèle)`.
2. Dans `build_summary`, n'appeler la prédiction instrumentée que si ce couple a changé, c'est-à-dire une fois par jour,
   ou plus tôt si une nouvelle mesure modifie les entrées.
3. Sinon, appeler le modèle directement (même résultat affiché, sans métrique ni journal).
4. Extraire `domain_warnings` pour que l'avertissement « âge hors domaine » reste affiché dans les deux cas.
5. Rejouer toute la suite de tests (94 tests) : verte. Le test de non-régression passe.

Limite connue, notée dans le code : la mémoire est propre au processus. Avec plusieurs workers, il faudra la déplacer
dans un cache partagé (Redis).

## 5. Versionnement

- Branche `fix/derive-faux-positif` créée depuis `dev`.
- Un commit `fix(monitoring)` avec le correctif, le test de non-régression et ce document.
- Fusion dans `dev` avec un commit de merge (`--no-ff`) qui garde la trace de la branche.

## 6. Ce que l'incident apprend

- Une métrique métier doit compter un **événement métier** (une estimation demandée), pas un affichage.
- Le test en bac à sable a payé : l'anomalie est apparue avant la mise en production.
