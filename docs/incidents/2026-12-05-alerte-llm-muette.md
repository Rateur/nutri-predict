# Incident — l'alerte « erreurs du LLM » restait muette sur une rafale d'erreurs

| | |
|---|---|
| Date | 05/12/2026 |
| Détecté par | Test de bout en bout de la stack Docker (API, PostgreSQL, Prometheus, Alertmanager, Grafana) dans WSL |
| Composant | `app/monitoring.py` (compteur `nutripredict_llm_errors_total`), règle `ErreursLLM` de `monitoring/alerts.yml` |
| Gravité | Haute pour l'exploitation : une panne du fournisseur de LLM pouvait passer inaperçue. Aucun impact pour l'utilisateur, qui recevait une réponse en mode secours |
| Suivi | Carte « Bug : alerte ErreursLLM muette » du [Kanban](https://github.com/users/Rateur/projects/4) |
| Correctif | Branche `fix/alerte-llm-muette`, fusionnée dans `dev` |

## 1. Détection

Le scénario de test simule une panne du LLM : l'API est démarrée avec une adresse de LLM injoignable, puis 8 questions
sont posées au coach depuis le conteneur. L'application se comporte comme prévu (8 réponses en mode secours) et
compte bien les erreurs :

```
nutripredict_llm_errors_total{reason="ConnectError"} 8.0
```

Mais après 5 minutes (collecte toutes les 15 s, évaluation toutes les 15 s, regroupement Alertmanager de 30 s),
**aucune alerte** dans Prometheus ni dans Alertmanager, et le webhook de l'application n'a rien reçu.

## 2. Diagnostic

1. **La règle est chargée** : `GET /api/v1/rules` montre `ErreursLLM` avec l'expression
   `increase(nutripredict_llm_errors_total[10m]) > 5`.
2. **La métrique est collectée** : la cible `api:8000` est `up` et la série vaut 8.
3. **Mais `increase()` vaut 0** : l'historique de la série sur 15 minutes ne contient que des 8. Elle n'a jamais valu 0.
4. **Cause racine** : un compteur Prometheus avec étiquettes ne crée sa série qu'au premier `.inc()`. Les 8 erreurs de
   connexion, instantanées, sont toutes arrivées **entre deux collectes** : la série est née directement à 8, et
   `increase()` ne voit aucune hausse entre deux échantillons égaux. Une vraie panne qui commence par une rafale
   d'erreurs aurait donc pu rester muette.
5. **Défaut aggravant** : l'étiquette `reason` reprenait le nom de la classe d'exception (`ConnectError`,
   `ReadTimeout`…), un ensemble non borné ; on ne pouvait donc pas créer les séries à l'avance, et la règle comptait
   chaque type d'erreur séparément.

## 3. Reproduction en développement

Sur le code d'avant correctif, la série n'existe pas tant qu'aucune erreur n'a eu lieu :

```
>>> REGISTRY.get_sample_value("nutripredict_llm_errors_total", {"reason": "connexion"})
None
```

Test automatisé `tests/test_monitoring.py::test_alerted_counters_exist_at_zero_before_the_first_error` : chaque
raison d'erreur doit exister **avant** la première erreur, chaque exception doit être classée dans une raison
bornée, et la règle doit sommer toutes les raisons.

## 4. Correctif, étape par étape

1. Remplacer le nom de l'exception par 4 raisons bornées : `connexion`, `delai`, `http`, `reponse_invalide`
   (fonction `llm_error_reason` dans `app/chatbot.py`).
2. Créer ces 4 séries à 0 au démarrage de l'application, ainsi que celle du service Open Food Facts, alertée de la même
   façon (`app/monitoring.py`).
3. Alerter sur la somme : `sum(increase(nutripredict_llm_errors_total[10m])) > 5`, pour que 3 délais et 3 refus de
   connexion fassent aussi un incident.
4. Rejouer la suite de tests (112 tests, verte), puis le **même test de bout en bout** de la stack Docker : l'alerte
   part et atteint le webhook de l'application (résultat dans [docs/monitoring.md](../monitoring.md)).

## 5. Versionnement

- Branche `fix/alerte-llm-muette` créée depuis `dev`.
- Un commit `fix(monitoring)` avec le correctif et le test de non-régression, un commit pour ce document.
- Fusion dans `dev` avec un commit de merge (`--no-ff`).

## 6. Ce que l'incident apprend

- Une alerte se **teste comme du code** : vérifier que la métrique existe ne suffit pas, il faut la voir partir.
- Les compteurs alertés doivent exister à 0 dès le démarrage, avec des étiquettes en nombre fini.
- Second incident trouvé en bac à sable le même jour : le test de bout en bout coûte quelques minutes et évite de
  découvrir le problème pendant une vraie panne.
