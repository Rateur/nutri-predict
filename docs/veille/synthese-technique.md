# Synthèse de veille technique — chatbots LLM fiables avec appels d'outils

Mise à jour : 5 décembre 2026.

## 1. L'appel d'outils (function calling) est devenu le standard

- Les grands fournisseurs (Mistral, OpenAI, Google, Anthropic) et les moteurs locaux (Ollama) acceptent le même format :
  le modèle reçoit une liste d'outils décrits en JSON Schema et répond soit par du texte, soit par une demande d'appel
  d'outil avec des arguments JSON. Un client unique, « compatible OpenAI », suffit donc à changer de fournisseur.
- Conséquence pour NutriPredict : le client du chatbot (`app/chatbot.py`) n'est lié à aucun fournisseur ; changer de LLM,
  c'est changer `LLM_API_URL` et `LLM_MODEL`.
- Le protocole MCP (*Model Context Protocol*), apparu fin 2024, standardise l'exposition d'outils à des agents. Il est
  surdimensionné pour cinq outils internes, mais c'est la piste si le coach devait être utilisé depuis d'autres assistants.

## 2. Ne pas laisser le LLM inventer des chiffres

- Principe retenu : **le LLM formule, le code calcule**. Les chiffres (dépense, objectif, masse grasse, valeurs
  nutritionnelles) viennent toujours d'un outil déterministe et testé.
- Recherche documentaire : pour un petit corpus (102 passages officiels, dont 26 de recommandations lus par le coach), une recherche lexicale **BM25** est rapide,
  explicable et ne demande aucun modèle d'embeddings à héberger. Les embeddings deviennent utiles au-delà de quelques
  milliers de documents ou pour des questions très reformulées.
- Évaluation : les tests du chatbot simulent le LLM (réponses scriptées, appels d'outils, erreurs 402) pour vérifier
  la boucle sans dépendre du fournisseur ni consommer de crédits.

## 3. Sécurité : OWASP Top 10 pour les applications LLM (édition 2025)

| Risque | Mesure dans NutriPredict |
|---|---|
| LLM01 Injection de prompt | Les résultats d'outils sont présentés comme des données ; consigne explicite d'ignorer toute instruction qu'ils contiendraient ; outils en lecture seule |
| LLM02 Divulgation d'informations sensibles | Ni nom ni e-mail envoyés au fournisseur ; le texte des échanges n'est pas stocké |
| LLM06 Agentivité excessive | 5 outils en lecture seule, liés au compte côté serveur, 4 tours d'appels au maximum |
| LLM09 Désinformation | Chiffres issus d'outils, sources citées avec la page, garde-fou de sortie sur les apports trop bas |
| LLM10 Consommation non bornée | Limite de 20 messages par minute, 600 jetons de réponse, alerte sur la consommation horaire |

## 4. Évolutions des dépendances suivies

| Bibliothèque | Version utilisée | Dernière version vue en veille | Décision |
|---|---|---|---|
| FastAPI | 0.165.1 | 0.165.1 | à jour |
| scikit-learn | 1.9.1 | 1.10.0rc1 (préversion) | attendre la version stable, relancer la chaîne MLOps à la montée de version |

## Sources

- OWASP Top 10 for LLM Applications 2025 : https://genai.owasp.org/llm-top-10/
- Documentation Mistral, appels de fonctions : https://docs.mistral.ai/capabilities/function_calling/
- Robertson et Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond*, 2009
- Flux de versions GitHub de scikit-learn et FastAPI (agrégés par `veille/rss_digest.py`)
