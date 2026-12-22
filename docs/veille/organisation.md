# Organisation de la veille (C6)

## Thématiques

| Thématique | Pourquoi pour NutriPredict | Question suivie |
|---|---|---|
| **Réglementaire** : AI Act et RGPD appliqué aux données de santé | Le coach traite des poids et mesures (données de santé, art. 9 RGPD) et dialogue via un LLM (obligation de transparence, art. 50 AI Act) | Quelles obligations s'appliquent à l'application, à quelle date ? |
| **Technique** : LLM avec appels d'outils et sécurité des applications LLM | Le chatbot s'appuie sur l'appel d'outils et doit résister à l'injection de prompt | Comment fiabiliser un chatbot qui ne doit pas inventer de chiffres ? |

## Planification

- **Rythme prévu : 1 h par semaine**, le lundi de 9 h à 10 h, inscrite au Kanban (tâche récurrente « Veille hebdomadaire »).
  Ce qui a vraiment été tenu est dans le [journal des sessions](#journal-des-sessions).
- 15 min : génération et tri de la synthèse automatique (`python veille/rss_digest.py`).
- 30 min : lecture des 3 à 5 articles retenus, annotation « impact pour NutriPredict ».
- 15 min : mise à jour des synthèses thématiques et, si besoin, création d'une tâche dans le Kanban.

## Outils d'agrégation (budget : 0 €)

| Outil | Rôle | Coût |
|---|---|---|
| `veille/rss_digest.py` | Agrège 8 flux RSS/Atom, filtre par mots-clés et par date, produit un Markdown hebdomadaire | 0 € |
| Lecteur RSS (Feedly gratuit ou Thunderbird) | Lecture au fil de l'eau sur téléphone | 0 € |
| Lettres d'information : EU AI Act Newsletter, CNIL | Analyses de fond | 0 € |
| Flux « releases » GitHub des dépendances | Nouvelles versions de scikit-learn, FastAPI, client Mistral | 0 € |

La liste des sources est versionnée dans [`veille/feeds.csv`](../../veille/feeds.csv), avec pour chacune la raison de sa fiabilité.

## Critères de fiabilité des sources

Une source n'entre dans la liste que si elle remplit les cinq critères :

1. **Auteur identifié et compétent**, sans intérêt commercial direct dans le sujet (autorité publique, fondation, auteur reconnu).
2. **Contenu daté et récent** (moins de 12 mois pour la technique), sourcé, en langue correcte.
3. **Source structurée** : flux stable, archives consultables.
4. **Accessible** : gratuite, sans compte, lisible au lecteur d'écran.
5. **Recoupable** : toute information réglementaire est vérifiée à la source officielle (texte sur EUR-Lex ou Légifrance, page de la Commission ou de la CNIL) avant d'être reprise.

## Diffusion

- Synthèse hebdomadaire en **Markdown** dans `docs/veille/digests/` : titres hiérarchisés, liens explicites (« Lire l'article : titre »),
  aucun tableau complexe ni image sans texte. Le Markdown se convertit en HTML ou PDF balisé et se lit au lecteur d'écran.
- Les synthèses thématiques ([réglementaire](synthese-reglementaire.md), [technique](synthese-technique.md)) sont mises à jour
  après chaque session et partagées dans la page Notion du projet.
- Format conforme aux recommandations d'accessibilité de documents (Valentin Haüy, AcceDe) : structure par titres,
  phrases courtes, liens qui ont du sens hors contexte, contraste du thème par défaut.

## Journal des sessions

| Semaine | Durée | Articles retenus | Décisions prises |
|---|---|---|---|
| 2026-S49 | 1 h 30 | 32 retenus par le script, 6 lus en détail | Mention « IA » visible sur chaque réponse du chatbot (AI Act art. 50) ; garde-fous de sortie (OWASP LLM09) ; abandon de Gemini gratuit (CGU) |
