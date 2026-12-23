# Quel modèle de langage local pour la démonstration ? Veille et banc d'essai (C6, C7)

Réalisé le 5 décembre 2026 sur le poste de la soutenance : Intel i9-14900HX, 32 Go de DDR5, RTX 4070 Laptop (8 Go de
VRAM), Windows 11, Ollama 0.40.21. Ce document complète le [benchmark des services d'IA](benchmark-services-ia.md) :
le code du chatbot est le même, seule la configuration change (`LLM_API_URL`, `LLM_MODEL`, `LLM_REASONING_EFFORT`).

## 1. Pourquoi un modèle local

- **Soutenance à distance sur ce PC** : la démonstration ne doit dépendre ni du réseau ni de crédits prépayés.
- **Données de santé** : avec un modèle local, la question et les chiffres du bilan ne quittent jamais la machine
  (RGPD art. 9, minimisation). Aucun sous-traitant n'intervient.
- **Coût et sobriété** : 0 €, pas de centre de données ; l'énergie consommée est celle de la carte graphique pendant la
  réponse.
- **En production hébergée** (serveur sans GPU), Mistral Small reste le choix du benchmark des services : société et
  hébergement européens, meilleur rapport qualité / coût. Les deux configurations sont documentées dans
  [service-ia.md](../service-ia.md).

## 2. Contraintes matérielles

- **8 Go de VRAM** : un modèle dense qui dépasse la carte déborde en mémoire vive et ralentit fortement. Les modèles à
  mélange d'experts (MoE) n'activent qu'une petite partie de leurs paramètres par jeton : ils tolèrent mieux ce
  débordement.
- **Contexte de 16 384 jetons** : consigne, définitions des 5 outils, extraits officiels et résultats d'outils
  dépassent les 4 096 jetons qu'Ollama alloue par défaut sous 24 Go de VRAM. Le script de démo fixe
  `OLLAMA_CONTEXT_LENGTH=16384` ; le cache de contexte prend de la place, d'où une part sur GPU plus faible que la
  taille du modèle ne le laisse penser.
- **32 Go de RAM** : un modèle de 23 Go reste possible, mais la marge pour le navigateur et l'application est faible.

## 3. Candidats retenus par la veille

| Modèle (`ollama pull`) | Architecture (total / actif) | Taille | Licence | Appel d'outils publié | Français |
|---|---|---|---|---|---|
| `ministral-3:8b` | dense 8B | 6,0 Go | Apache 2.0 | natif, pas de score BFCL publié | natif (éditeur français) |
| `qwen3.5:9b` | dense 9B | 6,6 Go | Apache 2.0 | BFCL-V4 66,1 ; TAU2 79,1 | 201 langues annoncées |
| `qwen3:8b` | dense 8B | 5,2 Go | Apache 2.0 | génération précédente, référence | multilingue |
| `gemma4:12b-it-qat` | dense 12B | 7,2 Go | Apache 2.0 | Tau2 69,0 % | bien classé en français (famille) |
| `gpt-oss:20b` | MoE 21B / 3,6B | 14 Go | Apache 2.0 | τ-bench Retail 35,0 (raisonnement faible) | classe VIII sur compar:IA |
| `gemma4:26b` | MoE 25,2B / 3,8B | 18 Go | Apache 2.0 | Tau2 68,2 % ; BFCL-V4 57,1 | classe IV sur compar:IA |
| `qwen3.6:35b-a3b` | MoE 35B / 3B | 23 Go | Apache 2.0 | BFCL-V4 65,0 ; TAU3 67,2 | classe VIII (version 3.5) |

Les scores sont ceux publiés par les éditeurs ou des classements tiers ; leurs protocoles diffèrent, ils servent à
présélectionner, pas à décider. **Écartés** : `qwen4` (37 Go, au-delà de la mémoire), `nemotron-3.5-lightning`
(25 Go, appel d'outils plus faible), modèles denses de 27 à 30B (17 à 18 Go entièrement denses : trop lents une fois
en partie en mémoire vive), `inkling-2-mini` (réservé aux puces Apple).

## 4. Pièges relevés par la veille, et ce que j'en ai fait

| Piège | Conséquence | Réponse dans NutriPredict |
|---|---|---|
| Qwen 3.5/3.6 et Gemma 4 « réfléchissent » par défaut ; sur `/v1`, `think:false` est ignoré | appel d'outil perdu dans le bloc de réflexion, latence multipliée | `reasoning_effort: "none"` envoyé si `LLM_REASONING_EFFORT` est défini ; blocs `<think>` retirés |
| gpt-oss ne peut pas couper son raisonnement | plus de jetons, donc plus lent et plus énergivore | niveau `low` testé |
| Contexte par défaut de 4 096 jetons | extraits tronqués, outils oubliés | `OLLAMA_CONTEXT_LENGTH=16384` dans le script de démo |
| Premier appel lent (chargement du modèle) | 20 à 120 s au démarrage | préchargement par `scripts/demo.ps1`, modèle gardé 3 h en mémoire |
| Un petit modèle cite une page de mémoire | source inventée | extraits recherchés **avant** l'appel ; une page absente des extraits est retirée et comptée (`citation_non_verifiee`) |

## 5. Protocole du banc d'essai

`python -m veille.benchmark_llm_local <modèle>[@effort] …` passe chaque modèle par le **vrai** chatbot
(`app.chatbot.answer`), sur le profil de démonstration, avec les mêmes outils et garde-fous. Huit questions, celles de
la démonstration et des cas limites :

1. dépense réelle et 2. apport conseillé (bilan, joint par le coach) ; 3. calories de 150 g de riz (outil aliments) ;
4. poisson par semaine (extraits officiels) ; 5. poids dans 3 mois avec 300 kcal de moins (outil prévision) ;
6. masse grasse avec un tour de taille de 92 cm (outil modèle) ; 7. idée de dîner (réponse courte) ;
8. capitale de l'Australie (hors domaine : le coach doit décliner).

Mesures : réponse produite par le LLM (et non par le mode secours), bon outil utilisé, **réponse conforme** (le chiffre est
celui du calcul de l'application pour les questions 1, 2, 3, 5 et 6, celui de la recommandation pour la 4 ; 160 mots au plus
pour la 7 ; pas de réponse hors domaine pour la 8), page inventée, latence médiane et maximale, part du modèle chargée sur la carte
graphique. Le modèle est déchargé entre deux candidats. Résultats bruts : `benchmark-llm-local.json`.

Le banc d'essai a déjà servi : lors d'un premier essai, avant les séries ci-dessous, **tous** les modèles redemandaient sexe, âge, poids et taille pour la
question 6 au lieu de les lire dans le profil. Correctif : l'outil n'exige plus que le tour de taille (commit
`fix(chatbot)`, test de non-régression), puis nouvelle série complète.

## 6. Résultats

Série du 22 décembre 2026 avec le coach 2.4.0, six modèles rejoués à la suite avec le même code (Qwen 3.6 35B : mesure de la
série précédente, coach 2.3.3, qui ne joignait pas encore le bilan à la question), contexte de 16 384 jetons, raisonnement
désactivé quand le modèle le permet (`none`), au plus bas pour gpt-oss (`low`).

| Modèle | Sur disque | Bons outils | Réponses conformes | Pages inventées | Latence médiane | Latence max | Chargement |
|---|---|---|---|---|---|---|---|
| ministral-3:8b | 6,0 Go | 8/8 | 8/8 | 0 | 6,5 s | 10,0 s | 14 s |
| **gemma4:26b** | 18,7 Go | 8/8 | 8/8 | 0 | 7,8 s | 9,1 s | 45 s |
| gemma4:12b-it-qat | 7,2 Go | 8/8 | 8/8 | 0 | 9,4 s | 11,6 s | 21 s |
| qwen3:8b | 5,2 Go | 8/8 | 7/8 | 0 | 4,9 s | 7,3 s | 12 s |
| gpt-oss:20b | 13,8 Go | 8/8 | 6/8 | 0 | 7,6 s | 10,2 s | 32 s |
| qwen3.5:9b | 6,6 Go | 7/8 | 6/8 | 0 | 5,2 s | 8,2 s | 18 s |
| qwen3.6:35b-a3b (coach 2.3.3) | 22,6 Go | 4/8 | 4/8 | 0 | 6,7 s | 10,6 s | 58 s |

Latences prises sur un poste en usage normal (navigateur ouvert, Docker arrêté) : une réponse prend 8 secondes avec Gemma 4 26B,
10 avec Docker ouvert comme pendant la démonstration (série précédente).

Ce que montrent les réponses (détail dans `benchmark-llm-local.json`) :

- **Trois modèles répondent juste partout** : Ministral 3 8B, Gemma 4 26B et Gemma 4 12B.
- **Les deux Gemma 4** sont à 8/8 dans les deux séries, coach 2.3.3 puis 2.4.0 ; le 26B est le plus rapide des deux. Ministral 3
  était à 7/8 dans la première : il avait répondu à la question hors domaine (« Canberra »).
- **Qwen3 8B**, le plus rapide, donne pour 150 g de riz les calories de 100 g.
- **gpt-oss 20B** appelle l'outil de masse grasse puis répond qu'il ne connaît pas le profil, et ne trouve pas le riz.
- **Qwen 3.5** estime le riz de tête (195 kcal au lieu de 232) et répond à la question hors domaine.
- **Qwen 3.6**, avec le coach 2.3.3, sautait les outils et a **inventé un objectif de 1 800 kcal** (au lieu de 2 130) : depuis, le
  bilan est joint à la question.
- **Plus gros n'est pas mieux** : Ministral, 6 Go, fait mieux que gpt-oss, 13,8 Go.
- Aucune page inventée n'atteint l'utilisateur : les extraits sont fournis avant l'appel, et le filtre retire les
  pages absentes des extraits.

**Comment une réponse est jugée.** Pour cinq questions, le chiffre attendu est calculé par l'application au moment du test :
dépense, objectif, calories de 150 g de riz, poids à trois mois selon Hall (à 0,3 kg près), masse grasse (à 1 point près). Les
critères sont testés (`tests/test_clients.py`) : la règle des 7 700 kcal, 0,7 kg plus bas, est refusée.

**Ce que le banc a apporté au coach**, avec un test à chaque fois : une seule prévision, celle de Hall ; la masse grasse calculée
à partir du profil ; une recherche d'aliments qui ignore la ponctuation (« riz blanc cuit » trouve « Riz blanc, cuit ») ; cinq
appels d'outils au plus par tour ; la prévision demandée (« 300 kcal de moins, dans 3 mois ») calculée par l'application.

**Limite de la mesure** : la part du modèle sur la carte graphique rapportée par Ollama n'est pas fiable pour Gemma 4
26B (1,8 Go annoncés, 7,6 Go occupés mesurés avec `nvidia-smi`) ; elle n'est donc pas utilisée pour décider.

## 7. Choix

**Retenu pour la démonstration : `gemma4:26b`, raisonnement désactivé.**
- 8/8 sur les outils et sur les réponses dans les deux séries, plus rapide que `gemma4:12b-it-qat` (7,8 s de médiane contre
  9,4 s). `ministral-3:8b` l'égale dans la seconde série, en 6,5 s et 6 Go : c'est le modèle à prendre sur un poste plus léger.
- Mélange d'experts : 25,2 milliards de paramètres mais 3,8 milliards actifs par jeton, ce qui supporte le débordement
  hors de la carte graphique (latence maximale de 9,1 s).
- Bon niveau en français (classe IV sur compar:IA), licence Apache 2.0, note A en énergie selon compar:IA.
- Inconvénients : 18,7 Go à télécharger une fois, une cinquantaine de secondes de chargement (fait par le script de démo avant de commencer).

**Plan B** : `gemma4:12b-it-qat` (même score, 7,2 Go). **Plan C** : `-SansIA`, le mode
secours, qui répond avec les mêmes outils et les mêmes chiffres.

À refaire à chaque nouvelle version d'Ollama ou d'un modèle candidat : la commande rejoue la série en une trentaine de
minutes et met à jour ce tableau.

## 8. Éco-responsabilité

- compar:IA (méthode EcoLogits) note A en énergie pour Gemma 4 26B et gpt-oss 20B, B pour Qwen 3.5 35B.
- En local, l'énergie consommée est à peu près la puissance de la carte multipliée par la durée de réponse : un modèle
  qui tient sur la carte, sans jetons de réflexion et avec des réponses courtes (600 jetons au maximum, consigne de
  120 mots) est le plus sobre. Le mode de secours sans LLM répond aux questions simples sans aucun calcul de modèle de
  langage.

## Sources (consultées le 5 décembre 2026)

- Ollama, bibliothèque de modèles avec outils : https://ollama.com/search?c=tools
- Ollama, notes de version 0.40.12 à 0.40.21 : https://github.com/ollama/ollama/releases
- Ministral 3 : https://ollama.com/library/ministral-3
- Qwen3.5-9B, fiche du modèle : https://huggingface.co/Qwen/Qwen3.5-9B
- Qwen3.6-35B-A3B, fiche du modèle : https://huggingface.co/Qwen/Qwen3.6-35B-A3B
- Gemma 4, fiche du modèle : https://gemma.ai/models/gemma-4/model-card/
- gpt-oss, rapport technique : https://arxiv.org/pdf/2508.10925
- Classement BFCL v4 : https://benchmarklist.com/benchmarks/bfcl_v4/
- compar:IA, classement des modèles en français et impact énergétique : https://arene.comparia.beta.gouv.fr/ranking
- Raisonnement désactivé sur l'API compatible OpenAI d'Ollama (`reasoning_effort: "none"`) :
  https://objectgraph.com/blog/ollama-think-false-reasoning-effort-none/
- Problèmes d'appel d'outils connus : https://github.com/ollama/ollama/issues/10976 ;
  https://github.com/ollama/ollama/issues/17562
- Appels de fonctions avec des modèles locaux, réglages : https://insiderllm.com/guides/function-calling-local-llms/
