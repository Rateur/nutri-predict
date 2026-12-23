# Benchmark des services d'IA pour le chatbot du coach (C7)

Réalisé en décembre 2026. Tarifs et quotas relevés sur les pages officielles à cette date ; ils changent souvent et
doivent être revérifiés avant toute mise en production.

## 1. Le besoin, reformulé

Le coach doit répondre en français, en quelques phrases, à des questions sur l'alimentation, l'objectif calorique ou un
aliment, **sans jamais inventer de chiffre** : il appelle les outils de l'application (bilan, aliments, masse grasse,
prévision, recommandations officielles).

| Ensemble fonctionnel | Exigence |
|---|---|
| F1 Compréhension et rédaction en français | Réponse naturelle, courte, sans faute |
| F2 Appel d'outils | Choix du bon outil et arguments JSON valides, plusieurs outils par tour |
| F3 Données et conformité | Données de santé pseudonymisées : hébergement UE préféré, pas d'entraînement sur nos requêtes |
| F4 Coût et disponibilité | Moins de 5 € par mois pour la démonstration ; latence sous 5 s |
| F5 Éco-responsabilité | Modèle de petite taille, mesure d'impact publiée par l'éditeur |

Contraintes : pas de carte GPU, intégration en Python, fonctionnement dégradé possible sans le service (mode de secours).

## 2. Services étudiés

| Service | F1 français | F2 outils | F3 données | F4 coût / accès | F5 éco-responsabilité |
|---|---|---|---|---|---|
| **Mistral AI** (Mistral Small, API La Plateforme) | Très bon (éditeur français) | Oui, format compatible OpenAI | Société française, hébergement UE | Crédits prépayés, quelques euros pour le projet ; plus d'appels API dans l'offre gratuite | Analyse de cycle de vie publiée (2025) ; petit modèle |
| **OpenAI** (GPT mini) | Très bon | Oui (format de référence) | Société américaine, transfert hors UE encadré | Paiement à l'usage, carte bancaire | Ordre de grandeur de consommation par requête communiqué, sans méthodologie détaillée |
| **Google Gemini** (Flash, offre gratuite) | Bon | Oui | Transfert hors UE | Gratuit, mais CGU de 2026 : offre payante obligatoire pour des utilisateurs de l'EEE, et interdiction de « fournir un avis médical » | Mesure d'énergie par requête publiée (2025) |
| **Groq** (modèles ouverts sur puces LPU) | Bon selon le modèle | Oui | Société américaine | Offre gratuite limitée en requêtes par minute et par jour | Matériel présenté comme sobre, peu de données publiées |
| **Ollama** (local, modèle 7-8 milliards de paramètres) | Correct | Oui, selon le modèle | Tout reste sur le poste | Gratuit ; latence élevée sans GPU | Pas de centre de données, mais un portable consomme plus par réponse |

## 3. Services non étudiés en détail, et pourquoi

| Service | Raison |
|---|---|
| Azure OpenAI, AWS Bedrock, Google Vertex AI | Mêmes modèles que ci-dessus via un cloud d'entreprise : contrat et compte cloud disproportionnés pour un projet de cette taille |
| Anthropic Claude (Haiku) | Qualité comparable aux services étudiés, sans hébergement UE garanti et sans offre gratuite : aucun avantage décisif sur Mistral pour ce besoin |
| Modèles spécialisés santé (ex. Med-PaLM) | Accès restreint, et le coach ne fait pas de médical ; risque de glisser vers l'avis médical |
| Hugging Face Inference (Spaces Docker) | Spaces Docker passés en offre payante en 2026 ; l'API serverless gratuite n'offre pas d'appel d'outils fiable sur tous les modèles |

## 4. Conclusions

**Retenu : Mistral Small via l'API La Plateforme.**
- Avantages : meilleur français, appels d'outils natifs, société et hébergement européens (F3), coût de quelques euros
  pour toute la démonstration, impact environnemental documenté, format compatible OpenAI (aucun enfermement).
- Inconvénients : crédits prépayés obligatoires (plus d'appels API gratuits), dépendance à un service externe.
  Réponse : mode de secours sans LLM intégré à l'application, et alerte `ChatbotEnModeSecours` dans le monitoring.

**Pour la démonstration : un modèle local (mise à jour du 5 décembre 2026).** La soutenance se fait à distance sur un
poste équipé d'une carte graphique (RTX 4070, 8 Go). Un modèle ouvert servi par Ollama supprime la dépendance au réseau
et aux crédits, et aucune donnée ne quitte la machine. Sept modèles ont été mesurés dans le vrai chatbot : voir
[modeles-locaux.md](modeles-locaux.md). Retenu : `gemma4:26b`, 8/8 en 7,8 s de médiane. L'exigence de 5 s vise le
service hébergé ; en local, la justesse et des données qui ne quittent pas la machine passent avant. Mistral Small reste le choix pour une version hébergée
sur un serveur sans GPU.

**Autre plan B** : Groq en développement, sans données réelles (transfert hors UE).

**Écartés** : Gemini gratuit (interdit pour des utilisateurs européens et pour tout avis médical selon ses CGU),
OpenAI (données hors UE sans avantage décisif sur le français ou les outils).

## Sources

- Mistral AI, limites et facturation : https://docs.mistral.ai/admin/billing-usage/usage-limits
- Mistral AI, contribution à un standard environnemental pour l'IA (2025) : https://mistral.ai/news/our-contribution-to-a-global-environmental-standard-for-ai
- Conditions d'utilisation de Google AI Studio / Gemini API : https://aistudio.google.com/docs/terms
- Groq, limites de débit : https://console.groq.com/docs/rate-limits
- Hugging Face Spaces, offres : https://huggingface.co/docs/hub/en/spaces-overview
