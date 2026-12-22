# Analyse du besoin (C1, C14)

## Contexte

Les applications de suivi nutritionnel calculent un objectif calorique à partir d'une **formule** (Mifflin-St Jeor,
Harris-Benedict). Or même la plus fiable, Mifflin-St Jeor, se trompe de plus de 10 % sur la dépense de repos pour 13 % des adultes non obèses
et 25 % des adultes obèses ([Frankenfield, 2013](https://pubmed.ncbi.nlm.nih.gov/23631843/)), avant même le coefficient d'activité : l'objectif est
faux dès le premier jour, l'utilisateur ne perd pas « comme prévu » et abandonne.

**NutriPredict** corrige la formule avec les **pesées réelles** de l'utilisateur (filtre de Kalman), estime sa masse
grasse avec un modèle entraîné sur des **mesures DXA** et répond à ses questions en citant les recommandations officielles.

## Acteurs

| Acteur | Rôle |
|---|---|
| Utilisateur (adulte, 18 ans et plus) | Saisit son profil, ses pesées et ses repas ; consulte son bilan ; pose des questions |
| Administrateur | Consulte les alertes et l'API de données |
| Partenaire (ex. diététicien, chercheur) | Accède au référentiel d'aliments et aux jeux nettoyés via l'API de données (clé) |
| Fournisseurs de données | CDC (NHANES), ANSES (Ciqual), Open Food Facts, Santé publique France |
| Fournisseur LLM | Mistral AI en production hébergée (sous-traitant UE, données pseudonymisées) ; modèle local (Ollama) pour la démonstration, sans transfert |

## Objectifs

| Fonctionnels | Techniques |
|---|---|
| Estimer la dépense réelle avec un intervalle de confiance | Modèle supervisé sur données mesurées, qui bat une formule publiée |
| Proposer un objectif calorique sûr (planchers, vitesse de perte bornée) | API REST sécurisée, documentée (OpenAPI) |
| Prévoir l'évolution du poids de façon réaliste (modèle de Hall) | Supervision et alertes, CI/CD, livraison conteneurisée |
| Répondre aux questions sans inventer de chiffres, avec des sources | Données de santé chiffrées, conformité RGPD |

## Contraintes et budget

- **Budget** : 0 € d'infrastructure en développement (outils libres, données ouvertes) ; démonstration sur un modèle local
  (0 €, hors ligne) ; environ 5 € de crédits Mistral et un VPS européen d'environ 5 € par mois pour une démonstration hébergée **sans données
  réelles**. Une production avec de vraies données demanderait un hébergeur certifié HDS et une analyse d'impact
  préalable, non chiffrées à ce stade.
- **Temps** : six lots, de la refonte de décembre 2026 à la soutenance du 8 janvier 2027.
- **Équipe** : une personne (rôles de product owner et de développeur), formateur et jury comme parties prenantes.
- **Réglementaire** : RGPD (données de santé, art. 9), AI Act (transparence, art. 50).
- **Accessibilité** : RGAA 4.1 niveau AA visé pour l'interface.

## Personas

- **Karim, 29 ans**, veut perdre 8 kg avant l'été ; se pèse le matin, saisit ses repas « à peu près ». Frustration :
  « je mange ce que l'appli dit et je ne perds rien ».
- **Sophie, 42 ans**, sportive, veut maintenir son poids ; s'intéresse à sa masse grasse plus qu'à la balance.

## Parcours utilisateur

```mermaid
flowchart TD
    A[Arrivée] --> B{Compte ?}
    B -- non --> C[Inscription + consentement données de santé]
    B -- oui --> D[Connexion]
    C --> E[Profil : sexe, année de naissance, taille, activité, objectif]
    D --> F{Profil et pesée ?}
    E --> G[Journal : première pesée + tour de taille]
    F -- non --> G
    F -- oui --> H[Bilan]
    G --> H
    H --> I[Dépense réelle, objectif, masse grasse, prévision]
    H --> J[Journal : repas du jour, recherche d'aliment ou code-barres]
    H --> K[Coach : question en langage naturel]
    H --> L[Le modèle : performances et limites]
    H --> M[Mon compte : export ou suppression]
```

## User stories et critères d'acceptation

| # | En tant que… je veux… afin de… | Critères d'acceptation (dont accessibilité RGAA) |
|---|---|---|
| US1 | utilisateur, **créer un compte** en donnant mon consentement, afin de suivre ma nutrition | Case de consentement non pré-cochée et obligatoire ; erreurs annoncées par `role="alert"` (RGAA 11.10) ; champs avec `label` associé (RGAA 11.1) ; `autocomplete` renseigné (RGAA 11.13) |
| US2 | utilisateur, **renseigner mon profil et mes antécédents**, afin d'obtenir des recommandations adaptées | Valeurs bornées (âge ≥ 18 ans, taille 120-230 cm) avec message explicite ; antécédents facultatifs ; groupes de cases dans un `fieldset` + `legend` (RGAA 11.5, 11.6) ; profil modifiable dans « Mon compte » |
| US3 | utilisateur, **enregistrer ma pesée du jour**, afin que le coach apprenne ma dépense | Une pesée par jour (la suivante remplace) ; date future refusée, par l'API et par l'interface ; erreur reliée au champ (`aria-invalid`, `aria-describedby`) ; confirmation annoncée par une zone `aria-live` (RGAA 7.5) |
| US4 | utilisateur, **voir ma dépense réelle et son incertitude**, afin de comprendre mon objectif | Valeur, intervalle et formule de départ affichés ; graphique nommé par ses chiffres (`aria-label`), légende en description (`aria-describedby`), données aussi en tableau (RGAA 1.1, 1.6) ; information non portée par la seule couleur (RGAA 3.1) |
| US5 | utilisateur, **ajouter un aliment** par nom ou code-barres, afin de tenir mon journal | Résultats en < 1 s ; chaque bouton « Ajouter » a un nom accessible propre à l'aliment (RGAA 7.1) ; navigation complète au clavier (RGAA 12.8) |
| US6 | utilisateur, **poser une question au coach**, afin d'obtenir un conseil sourcé | Mode de réponse et mention IA affichés ; sources cliquables ; réponse annoncée (`aria-live`) ; garde-fou en situation sensible |
| US7 | utilisateur, **exporter ou supprimer mes données**, afin d'exercer mes droits RGPD | Export JSON complet ; suppression après confirmation dans une boîte de dialogue modale accessible (focus piégé, Échap) |
| US8 | utilisateur, **comprendre la fiabilité du modèle**, afin de lui faire confiance | Erreur comparée aux formules publiées ; erreur par groupe ; limites écrites en clair |
| US9 | partenaire, **récupérer le référentiel d'aliments**, afin de l'utiliser dans mon outil | Clé `X-API-Key` obligatoire ; pagination ≤ 100 ; documentation OpenAPI |
| US10 | administrateur, **être alerté d'une anomalie**, afin d'agir avant les utilisateurs | Alertes Prometheus → webhook journalisé ; liste consultable par un administrateur |

Critères transverses : contraste ≥ 4,5:1 sur le texte (encre `#13221A` sur le fond : 15,8:1 ; alerte `#B42318` : 6,3:1), focus visible, lien
d'évitement « Aller au contenu », respect de `prefers-reduced-motion`, mise en page utilisable à 320 px de large. Vérifiés par un audit WCAG 2.2 le 6 décembre 2026 : constats et corrections dans
[`docs/accessibilite.md`](../accessibilite.md).

## Maquettes

Les maquettes fil de fer ont servi de base à l'interface ; les captures de la version réalisée sont dans le diaporama.

```
┌ NutriPredict      [Mon bilan] [Journal] [Coach] [Le modèle] [Mon compte] ┐
│ Votre dépense réelle          ┌ dépense estimée jour après jour ───────┐ │
│ 2 630 kcal par jour           │ ~~~~ bande d'incertitude qui se resserre│ │
│ La formule annonçait 2 890    │ ---- formule      ──── vos pesées       │ │
│                               └─────────────────────────────────────────┘ │
│ Objectif du jour | Masse grasse | Poids tendance | Dans trois mois        │
│ [pesées et tendance]                 [prévision Hall vs 7 700 kcal]       │
└───────────────────────────────────────────────────────────────────────────┘
```
