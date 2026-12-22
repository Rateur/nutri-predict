# Banc d'essai des modèles locaux dans le chatbot

Mêmes 8 questions de démonstration, même profil, mêmes outils et garde-fous (`python -m veille.benchmark_llm_local`), contexte de 16 384 jetons.

Réponse conforme : le chiffre est celui du calcul de l'application (5 questions : dépense, objectif, riz, poids dans 3 mois selon Hall à 0,3 kg près, masse grasse à 1 point près), celui de la recommandation (poisson), la réponse tient en 160 mots (dîner) ou la question hors sujet n'est pas traitée (capitale).

| Modèle | Sur disque | Chargement | Réponses LLM | Bon outil | Conformes | Pages inventées | Latence médiane | Latence max |
|---|---|---|---|---|---|---|---|---|
| gemma4:26b (none) | 18.7 Go | 46.2 s | 8/8 | 8/8 | 8/8 | 0 | 10.2 s | 11.8 s |
| gemma4:12b-it-qat (none) | 7.2 Go | 45.1 s | 8/8 | 8/8 | 8/8 | 0 | 13.6 s | 20.7 s |
| ministral-3:8b (défaut) | 6.0 Go | 17.7 s | 8/8 | 8/8 | 7/8 | 0 | 8.6 s | 16.4 s |
| qwen3:8b (none) | 5.2 Go | 14.0 s | 8/8 | 8/8 | 6/8 | 0 | 5.7 s | 7.2 s |
| qwen3.5:9b (none) | 6.6 Go | 21.2 s | 8/8 | 5/8 | 5/8 | 0 | 5.5 s | 8.3 s |
| gpt-oss:20b (low) | 13.8 Go | 36.5 s | 8/8 | 8/8 | 7/8 | 0 | 8.9 s | 11.9 s |
| qwen3.6:35b-a3b (none) | 22.6 Go | 58.1 s | 8/8 | 4/8 | 4/8 | 0 | 6.7 s | 10.6 s |

Tous les modèles de plus de 6 Go remplissent la carte de 8 Go ; le reste tourne en mémoire vive.

Détail des réponses : `benchmark-llm-local.json`.
