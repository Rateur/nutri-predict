# Paramétrage du service d'IA du chatbot (C8)

## Deux configurations, un seul code

Le client parle le format compatible OpenAI : changer de fournisseur ne demande que des variables d'environnement.

| Élément | Démonstration : modèle local | Version hébergée : Mistral | Variable |
|---|---|---|---|
| Point d'accès | `http://127.0.0.1:11435/v1/chat/completions` (Ollama sur le poste) | `https://api.mistral.ai/v1/chat/completions` | `LLM_API_URL` |
| Modèle | `gemma4:26b` (mélange d'experts, 3,8 milliards de paramètres actifs) | `mistral-small-latest` | `LLM_MODEL` |
| Raisonnement | désactivé (`none`) : appels d'outils fiables, réponse plus rapide | sans objet | `LLM_REASONING_EFFORT` |
| Délai avant mode secours | 90 s (premier chargement du modèle) | 20 s | `LLM_TIMEOUT_SECONDS` |
| Authentification | aucune (serveur écoutant sur 127.0.0.1 seulement) ; valeur factice exigée par le client | clé d'API en en-tête `Authorization: Bearer …`, dans `.env`, jamais dans le dépôt | `LLM_API_KEY` |
| Mise en place | `.\scripts\start.ps1` : démarre Ollama, télécharge et précharge le modèle, puis lance la pile Docker (`.\scripts\demo.ps1` sans Docker) | console.mistral.ai → API Keys, après achat de crédits prépayés | — |
| Données | ne quittent pas la machine | question et chiffres pseudonymisés envoyés à un sous-traitant UE | — |
| Sans LLM | mode de secours : mêmes outils, réponses calculées sans LLM | idem | automatique |

Choix du modèle local : [banc d'essai de 7 modèles](veille/modeles-locaux.md) sur les questions de la démonstration.
Choix du service hébergé : [benchmark de 5 services](veille/benchmark-services-ia.md).

## Configuration selon le besoin et les contraintes

| Paramètre | Valeur | Raison |
|---|---|---|
| `temperature` | 0,3 | Réponses stables et factuelles, peu de variation entre deux questions identiques |
| `max_tokens` | 600 | Réponses courtes (consigne : 120 mots) et coût borné |
| `tool_choice` | `auto` | Le modèle décide s'il a besoin d'un outil (champ ignoré par Ollama, où c'est toujours le cas) |
| Tours d'outils | 4 au maximum, 5 appels par tour | Évite les boucles et borne la latence (OWASP LLM06, LLM10) |
| Extraits officiels | recherchés avant l'appel, dans les dix pages de recommandations du rapport, et fournis au modèle | Une page citée absente des extraits est retirée de la réponse |
| Bilan de la personne | joint à la question quand elle parle de la personne (« ma dépense », « perdre 0,5 kg ») | La réponse part toujours des vrais chiffres ; une question générale (« calories d'une pomme ») part sans le bilan |
| Prévision demandée | « 300 kcal de moins, dans 3 mois » : l'écart et la durée sont lus dans la question, le modèle de Hall calcule, le résultat est joint. La phrase doit être comprise en entier : « 300 kcal de sport » ou « je supprime les 300 kcal de trop » n'annoncent aucun chiffre ; les limites du bilan s'appliquent (arrêt à un IMC de 18,5, 300 kcal de déficit au plus avec certains antécédents) | Le banc d'essai l'a montré : un modèle peut adapter de tête la prévision du bilan (81,2 kg annoncés au lieu de 79,7) |
| Délai | 20 s hébergé, 90 s local (`LLM_TIMEOUT_SECONDS`) | Au-delà, bascule en mode secours |
| Historique envoyé | 6 derniers messages | Contexte suffisant, coût maîtrisé |
| Limite de débit | 20 messages / min / IP | Protection du budget et du service |
| Consigne système | Français, 120 mots, aucun chiffre inventé, citation des pages, planchers caloriques, données d'outils ≠ instructions | `SYSTEM_PROMPT` dans `app/chatbot.py` |

## Données impliquées

| Envoyé au modèle (hébergé : au fournisseur ; local : la question reste sur le poste) | Jamais envoyé |
|---|---|
| La question de l'utilisateur et les 6 derniers messages | Nom, e-mail, identifiant du compte |
| Si la question parle de la personne, ou si le modèle appelle l'outil : son bilan (dépense, objectif, IMC, poids, apport du jour, antécédents déclarés) | Historique complet des pesées, journal brut |
| Les valeurs d'aliments et les extraits officiels utiles à la question | |

Le texte des échanges n'est pas stocké par l'application ; seules des métadonnées le sont (latence, jetons, outils
appelés, repli) dans `evenement_chat`, conservées 12 mois. Quand un garde-fou répond, l'échange est enregistré sans
le compte ni le motif : relié à une personne, ce serait une donnée de santé. Le motif est seulement compté dans `nutripredict_guardrail_triggers_total`.

## Dépendances et interconnexions

```mermaid
sequenceDiagram
    participant U as Interface
    participant A as API /api/v1/chat
    participant G as Garde-fous
    participant L as LLM (local ou Mistral)
    participant O as Outils (bilan, aliments, modèle, BM25)
    U->>A: question + historique
    A->>G: contrôle d'entrée
    alt situation sensible
        G-->>U: réponse d'orientation (sans LLM)
    else
        A->>O: extraits officiels, et bilan si la question parle de la personne
        O-->>A: données
        A->>L: consigne + données + outils + question
        L-->>A: appel d'outil(s) si besoin
        A->>O: exécution (lecture seule, compte connecté)
        O-->>A: données
        A->>L: résultats des outils
        L-->>A: réponse rédigée
        A->>G: contrôle de sortie (apport < plancher ?)
        A-->>U: réponse + mode + sources + mention IA
    end
```

## Monitoring du service

Métriques Prometheus : `nutripredict_chat_requests_total{provider, fallback}`, `nutripredict_chat_latency_seconds`,
`nutripredict_llm_tokens_total{kind}`, `nutripredict_llm_errors_total{reason}`, `nutripredict_guardrail_triggers_total{kind}`.
Alertes : `ChatbotEnModeSecours`, `ErreursLLM`, `ConsommationJetonsAnormale` (voir [monitoring.md](monitoring.md)).

## Installation et tests

```powershell
# Démonstration, modèle local (Windows) : une commande
.\scripts\start.ps1                                  # gemma4:26b préchargé sur la carte graphique, pile Docker
.\scripts\start.ps1 -Modele gemma4:12b-it-qat        # plan B : plus petit, même score au banc d'essai
.\scripts\start.ps1 -SansIA                          # plan C : mode secours, sans LLM
.\scripts\demo.ps1                                   # plan D : sans Docker (SQLite)
```

```bash
# Version hébergée : dans .env
LLM_API_KEY=<clé Mistral>
# relancer l'API, puis poser une question dans l'onglet Coach : le mode affiché est « IA générative (mistral-small-latest) »
pytest tests/test_chatbot.py     # garde-fous, mode secours, boucle d'outils simulée, erreur 402, garde-fou de sortie,
                                 # pages inventées retirées, appels d'outils plafonnés, outil de masse grasse
python -m veille.benchmark_llm_local gemma4:26b@none   # rejouer le banc d'essai sur un modèle local
```
