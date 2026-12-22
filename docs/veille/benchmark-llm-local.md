# Banc d'essai des modèles locaux dans le chatbot

Mêmes 8 questions de démonstration, même profil, mêmes outils et garde-fous (`python -m veille.benchmark_llm_local`), contexte de 16 384 jetons.

Réponse conforme : le chiffre est celui du calcul de l'application (5 questions : dépense, objectif, riz, poids dans 3 mois selon Hall à 0,3 kg près, masse grasse à 1 point près), celui de la recommandation (poisson), la réponse tient en 160 mots (dîner) ou la question hors sujet n'est pas traitée (capitale).

Bon outil : le bilan est joint par le coach (dépense, objectif) ; aliments, prévision et masse grasse sont demandés par le modèle.

| Modèle | Sur disque | Chargement | Réponses LLM | Bon outil | Conformes | Pages inventées | Latence médiane | Latence max |
|---|---|---|---|---|---|---|---|---|
| qwen3.6:35b-a3b (none, coach 2.3.3) | 22.6 Go | 58.1 s | 8/8 | 4/8 | 4/8 | 0 | 6.7 s | 10.6 s |
| gemma4:26b (none) | 18.7 Go | 44.9 s | 8/8 | 8/8 | 8/8 | 0 | 7.8 s | 9.1 s |
| gemma4:12b-it-qat (none) | 7.2 Go | 21.4 s | 8/8 | 8/8 | 8/8 | 0 | 9.4 s | 11.6 s |
| ministral-3:8b (défaut) | 6.0 Go | 14.1 s | 8/8 | 8/8 | 8/8 | 0 | 6.5 s | 10.0 s |
| qwen3:8b (none) | 5.2 Go | 12.0 s | 8/8 | 8/8 | 7/8 | 0 | 4.9 s | 7.3 s |
| qwen3.5:9b (none) | 6.6 Go | 17.6 s | 8/8 | 7/8 | 6/8 | 0 | 5.2 s | 8.2 s |
| gpt-oss:20b (low) | 13.8 Go | 31.5 s | 8/8 | 8/8 | 6/8 | 0 | 7.6 s | 10.2 s |

Tous les modèles de plus de 6 Go remplissent la carte de 8 Go ; le reste tourne en mémoire vive.

Détail des réponses : `benchmark-llm-local.json`.
