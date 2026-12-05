# Préparer l'oral : fiches, repères de temps, répétitions

Format de la séance : **80 minutes** de présentations enchaînées (E1 15, E2 15, E3 20, E4 20, E5 10), puis **10 minutes**
d'échange. En distanciel : partage d'écran depuis ce PC, démo en direct avec le modèle local.

## 1. Repères de temps

Regarder l'horloge au **début** de la diapositive de mi-parcours. Si l'heure affichée est dépassée de plus d'une minute,
raccourcir les exemples des diapositives suivantes, **jamais** les bilans.

| Épreuve | Diapositives | Début dans la séance | Diapositive de mi-parcours | Doit commencer à (dans l'épreuve) |
|---|---|---|---|---|
| E1 Données | 1 → 14 | 0:00 | 8 « Big data » | 6:45 |
| E2 Veille, service d'IA | 15 → 25 | 15:00 | 20 « Synthèse technique » | 6:30 |
| E3 Modèle et MLOps | 26 → 39 | 30:00 | 33 « Tests de tous les points d'accès » | 9:20 |
| E4 Application | 40 → 53 | 50:00 | 47 « Coordination agile » | 9:30 |
| E5 Monitoring, incident | 54 → 62 | 70:00 | 58 « Diagnostic et reproduction » | 4:15 |

Les durées de chaque diapositive et le texte à dire sont dans `presentation/NutriPredict-notes-orateur.pdf`.

## 2. Fiches mémo par épreuve

Trois messages à faire passer, les chiffres à connaître par cœur, la phrase qui fait la transition.

### E1 — Données (C1 → C5)
- **Messages** : 1) cinq modes d'extraction réels ; 2) un nettoyage traçable, règle par règle ; 3) une base conforme au
  RGPD, données de santé chiffrées.
- **Chiffres** : 22 619 → 11 707 adultes NHANES ; 4,8 M produits Open Food Facts lus en SQL ; 30 222 aliments ;
  343 incohérences d'Atwater ; 7 traitements au registre ; purge à chaque démarrage (service `init`).
- **Transition** : « Ces données alimentent un coach qui parle : comment l'ai-je choisi et paramétré ? »

### E2 — Veille, benchmark, service d'IA (C6 → C8)
- **Messages** : 1) une veille d'une heure par semaine qui a produit des décisions ; 2) un benchmark avec des critères,
  y compris les services écartés ; 3) un service paramétré, sécurisé et monitoré.
- **Chiffres** : 8 flux, 32 articles la semaine 49 ; AI Act art. 50 applicable depuis le 2 août 2026 ; 5 services cloud
  comparés ; 7 modèles locaux mesurés sur les 8 questions de la démo, Gemma 4 26B retenu (8/8 outils, 8/8 exactes,
  ~12 s) ; le banc d'essai a trouvé 3 défauts de mon code, corrigés avec un test chacun.
- **Transition** : « Le service d'IA s'appuie sur un modèle maison : voyons comment il est exposé et surveillé. »

### E3 — Modèle, exposition, MLOps (C9 → C13)
- **Messages** : 1) le modèle bat la science publiée sur des personnes jamais vues ; 2) chaque paramètre est justifié,
  les antécédents adaptent les conseils ; 3) une chaîne MLOps qui refuse de livrer un modèle moins bon.
- **Chiffres** : MAE 2,68 contre 3,16 pour RFM (−15 %), R² 0,84 ; intervalle à 90 % couvert à 89 % ; + diabète = 0,008
  point de gain ; dépense démo 2 890 → 2 630 ± 208 kcal ; 117 tests, 87 % de couverture.
- **Transition** : « Ce modèle vit dans une application : de l'analyse du besoin à la livraison. »

### E4 — Application (C14 → C19)
- **Messages** : 1) l'accessibilité est dans les critères d'acceptation ; 2) une architecture sobre validée par une
  preuve de concept, avec un avis ; 3) un pilotage agile tracé jusque dans Git.
- **Chiffres** : 10 user stories ; contrastes de 6,5:1 à 13,5:1 ; 62 cartes Kanban dont 53 faites et 6 abandons motivés ;
  27 branches fusionnées ; interface sans framework < 100 Ko.
- **Transition** : « Une application en production doit être surveillée : voici un incident réel. »

### E5 — Monitoring et incident (C20 → C21)
- **Messages** : 1) des seuils justifiés, une chaîne d'alerte testée de bout en bout ; 2) un incident détecté en bac à
  sable, reproduit par un test, corrigé et versionné ; 3) ce que j'en retiens.
- **Chiffres** : 12 règles d'alerte, dont une sonde boîte noire de `/ready` (API + base) ; seuil de dérive 0,5 écart-type (effet moyen de Cohen) ; 40 prédictions fantômes,
  46 lignes pour 1 profil ; branche `fix/derive-faux-positif` ; second incident trouvé en testant la pile Docker :
  alerte `ErreursLLM` muette (série née à 8 entre deux collectes), corrigée, alerte reçue en 30 s.

## 3. Répondre aux questions

1. **Écouter jusqu'au bout**, reformuler en une phrase si la question est longue.
2. **Répondre en 30 secondes**, puis **montrer la preuve** (fichier, test, capture) : la banque de réponses est dans
   [`questions-jury.md`](questions-jury.md).
3. Si l'on ne sait pas : « Je ne l'ai pas mesuré ; voici comment je le vérifierais » (puis la méthode). Ne jamais inventer.
4. Garder ouverts pendant l'oral : le dépôt GitHub, `docs/competences.md`, l'application, la page « Le modèle ».

## 4. Distanciel : réglages

- Partager **une fenêtre** (le PDF puis le navigateur) plutôt que tout l'écran ; notifications Windows coupées
  (mode Ne pas déranger), fermer les messageries.
- Caméra à hauteur des yeux, casque avec micro ; une bouteille d'eau.
- Brancher le PC sur secteur, profil d'alimentation « Performances » (le modèle local tourne sur la carte graphique).
- Garder le PDF ouvert dans un second onglet : si la démo plante, on bascule sur les captures sans perdre de temps.

## 5. Plan de répétition (de décembre au jour J)

| Quand | Quoi |
|---|---|
| Semaine 1 | Lire les notes orateur à voix haute, épreuve par épreuve, sans chronomètre |
| Semaine 2 | E1 + E2 chronométrées ; noter où l'on dépasse ; refaire la démo E3 trois fois |
| Semaine 3 | Séance complète de 80 min chronométrée, enregistrée ; se réécouter |
| Semaine 4 | Séance complète devant quelqu'un qui pose les questions de `questions-jury.md` au hasard |
| J-2 | Dernière séance complète ; vérifier la démo avec `scripts/demo.ps1` |
| J-1 | Check-list technique du [guide de démo](guide-demo.md), rien de nouveau à apprendre |

Option forte pour E3 : se peser chaque matin à partir de maintenant et tenir son journal dans NutriPredict. En janvier,
on peut montrer **sa propre** dépense réelle apprise par le filtre, en plus du profil fictif.
