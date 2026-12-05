# Paramétrage du service d'IA du chatbot (C8)

## Accès et authentification

| Élément | Valeur | Où |
|---|---|---|
| Point d'accès | `https://api.mistral.ai/v1/chat/completions` (format compatible OpenAI) | `LLM_API_URL` |
| Modèle | `mistral-small-latest` | `LLM_MODEL` |
| Authentification | Clé d'API en en-tête `Authorization: Bearer …` | `LLM_API_KEY` dans `.env`, jamais dans le dépôt |
| Création de la clé | console.mistral.ai → API Keys, après achat de crédits prépayés | — |
| Sans clé | Mode de secours : mêmes outils, réponses calculées sans LLM | automatique |

## Configuration selon le besoin et les contraintes

| Paramètre | Valeur | Raison |
|---|---|---|
| `temperature` | 0,3 | Réponses stables et factuelles, peu de variation entre deux questions identiques |
| `max_tokens` | 600 | Réponses courtes (consigne : 120 mots) et coût borné |
| `tool_choice` | `auto` | Le modèle décide s'il a besoin d'un outil |
| Tours d'outils | 4 au maximum | Évite les boucles et borne la latence (OWASP LLM06, LLM10) |
| Délai | 20 s (`LLM_TIMEOUT_SECONDS`) | Au-delà, bascule en mode secours |
| Historique envoyé | 6 derniers messages | Contexte suffisant, coût maîtrisé |
| Limite de débit | 20 messages / min / IP | Protection du budget et du service |
| Consigne système | Français, 120 mots, aucun chiffre inventé, citation des pages, planchers caloriques, données d'outils ≠ instructions | `SYSTEM_PROMPT` dans `app/chatbot.py` |

## Données impliquées

| Envoyé au fournisseur | Jamais envoyé |
|---|---|
| La question de l'utilisateur et les 6 derniers messages | Nom, e-mail, identifiant du compte |
| Les résultats des outils : chiffres du bilan (dépense, objectif, IMC…), valeurs d'aliments, extraits officiels | Historique complet des pesées, journal brut |

Le texte des échanges n'est pas stocké par l'application ; seules des métadonnées le sont (latence, jetons, outils
appelés, repli, garde-fou) dans `evenement_chat`, conservées 12 mois.

## Dépendances et interconnexions

```mermaid
sequenceDiagram
    participant U as Interface
    participant A as API /api/v1/chat
    participant G as Garde-fous
    participant L as Mistral
    participant O as Outils (bilan, aliments, modèle, BM25)
    U->>A: question + historique
    A->>G: contrôle d'entrée
    alt situation sensible
        G-->>U: réponse d'orientation (sans LLM)
    else
        A->>L: consigne + outils + question
        L-->>A: appel d'outil(s)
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

```bash
# dans .env
LLM_API_KEY=<clé Mistral>
# relancer l'API, puis poser une question dans l'onglet Coach : le mode affiché est « IA générative (Mistral) »
pytest tests/test_chatbot.py     # 15 tests : garde-fous, mode secours, boucle d'outils simulée, erreur 402, garde-fou de sortie
```

Changer de fournisseur (plan B) : `LLM_API_URL=http://localhost:11434/v1/chat/completions` et `LLM_MODEL=mistral` pour
Ollama, sans modifier le code.
