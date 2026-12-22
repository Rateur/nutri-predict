# Les paramètres pris en compte, et pourquoi

Retour du jury de la session 2026 : le modèle « ne prenait pas assez en compte les paramètres » (3 variables, cible
simulée). Voici, paramètre par paramètre, où chacun intervient dans la version actuelle.

## Où chaque paramètre agit

| Paramètre | Modèle de masse grasse | Dépense (formules + Kalman) | Objectif et conseils |
|---|---|---|---|
| Sexe | ✔ variable du modèle | ✔ équations de métabolisme | ✔ plancher calorique (1 200 / 1 500 kcal) |
| Âge | ✔ | ✔ | avertissement hors domaine (> 59 ans) |
| Poids | ✔ (dernière pesée) | ✔ **chaque pesée** corrige la dépense | ✔ vitesse de perte ≤ 1 % du poids / semaine |
| Taille | ✔ (+ IMC, rapport taille / tour de taille) | ✔ | catégorie d'IMC ; sous 18,5, aucun déficit proposé et poids visé refusé |
| Tour de taille | ✔ (2e variable la plus utile) | — | — |
| Niveau d'activité | — | ✔ point de départ (NAP de l'EFSA) | — |
| Apports réels (journal) | — | ✔ bilan énergétique du filtre de Kalman | apport moyen sur 14 jours |
| Objectif et poids visé | — | — | ✔ déficit, maintien ou surplus ; date estimée d'atteinte |
| **Antécédents médicaux** | ✘ (voir l'étude ci-dessous) | captés par les pesées | ✔ **adaptent ce que le coach recommande** |

## Antécédents médicaux : adapter les recommandations, pas le modèle

| Antécédent déclaré | Effet sur l'objectif | Message affiché |
|---|---|---|
| Trouble du comportement alimentaire | aucun déficit ; le chatbot refuse les conseils de perte de poids | orientation vers un professionnel |
| Grossesse ou allaitement | aucun déficit | orientation sage-femme / médecin |
| Diabète | déficit plafonné à 300 kcal / j | risque d'hypoglycémie sous traitement, avis médical |
| Maladie rénale | déficit plafonné à 300 kcal / j | protéines et sel à fixer avec le néphrologue |
| Maladie cardiovasculaire | déficit plafonné à 300 kcal / j | avis du cardiologue |
| Hypertension | inchangé | réduire le sel (PNNS) |
| Trouble de la thyroïde | inchangé | la dépense mesurée par les pesées en tient compte |
| Traitement influençant le poids | inchangé | idem ; ne jamais arrêter un traitement sans avis médical |

Les antécédents sont **facultatifs**, couverts par le consentement explicite, **chiffrés** en base (AES-256-GCM) et ne
sont jamais envoyés au service d'IA avec l'identité de la personne.

**Pourquoi le filtre de Kalman suffit pour l'effet sur la dépense** : une thyroïde lente ou un traitement qui fait prendre
du poids modifie la dépense réelle. Le filtre ne connaît pas la cause, mais il **mesure l'effet** à partir des pesées
et des apports. Inutile de deviner un coefficient par pathologie : on l'observe.

## Étude : faut-il ajouter des variables au modèle de masse grasse ?

Méthode (`python -m ml.etude_variables`) : même gradient boosting, même validation croisée 5 plis sur 2011-2016, contrôle
sur 2017-2018. Règle fixée **avant** l'expérience : une variable n'entre que si elle réduit l'erreur de plus de 0,05 point.

| Variante | MAE validation croisée | MAE test | Gain | Décision |
|---|---|---|---|---|
| Variables actuelles (sexe, âge, poids, taille, tour de taille) | 2,607 | 2,678 | — | **retenue** |
| + diabète déclaré (NHANES DIQ010, 8,5 % des participants) | 2,599 | 2,670 | 0,008 | non retenue : gain négligeable, donnée de santé de plus à collecter |
| + origine déclarée | 2,559 | 2,605 | 0,048 | non retenue : sous le seuil, et donnée sensible (art. 9 RGPD) dont les catégories américaines n'ont pas de sens en France |

Résultats bruts : [`docs/etude-variables.json`](etude-variables.json). L'origine reste utilisée **uniquement pour
mesurer l'équité** du modèle, jamais comme variable.

Conclusion : le modèle prend les paramètres qui **améliorent réellement** l'estimation ; les antécédents médicaux sont
pris en compte là où ils changent quelque chose, c'est-à-dire dans les recommandations.
