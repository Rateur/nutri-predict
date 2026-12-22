# Questions probables du jury et réponses préparées

Réponses courtes (30 secondes), suivies de la preuve à montrer. Règle d'or : **répondre, puis montrer**.

## Données (E1)

1. **Vos données sont-elles réelles ?** Oui. Le modèle est entraîné sur 9 281 adultes et testé sur 2 426 autres, tous de
   l'enquête NHANES : leur masse grasse a été **mesurée** par DXA (CDC, domaine public). Aucune cible n'est simulée. *Montrer `quality_report.json`.*
2. **Pourquoi des données américaines ?** C'est la seule grande base ouverte avec une mesure DXA et des mensurations.
   C'est une limite assumée, écrite dans la fiche du modèle ; la validation sur une population française est la première
   condition de la PoC.
3. **Où est le big data ?** Open Food Facts : 4,8 millions de produits, environ 6 Go en Parquet. DuckDB l'interroge en SQL
   à distance en ne lisant que les colonnes utiles. *Montrer `off_france_top.sql`.*
4. **Quelles sont vos 5 sources d'extraction ?** Fichiers (NHANES, Ciqual), API REST (Open Food Facts), scraping
   (Santé publique France), big data (Parquet OFF via DuckDB), base de données (export SQL de la base de l'application).
5. **Comment avez-vous nettoyé ?** Avec des règles nommées et comptées : scan DXA incomplet (2 976 lignes), mineurs
   (6 350), mesures manquantes (1 586), incohérence calorique d'Atwater pour Open Food Facts (343)…
6. **Qu'avez-vous fait quand une source est tombée ?** Le site Ciqual était en maintenance : bascule vers le dépôt officiel
   sur Recherche Data Gouv (Ciqual 2025). Mangerbouger.fr était en maintenance et anses.fr protégé contre les robots :
   scraping de Santé publique France, dont le robots.txt l'autorise.
7. **Pourquoi PostgreSQL ?** Données relationnelles, intégrité référentielle (suppression en cascade = droit à
   l'effacement), transactions ACID pour des données de santé. SQLite seulement en développement.
8. **Comment protégez-vous les données de santé ?** Chiffrement AES-256-GCM colonne par colonne, clé hors du dépôt,
   consentement explicite horodaté, purge automatique, export et effacement en libre-service.
9. **Le RGPD s'applique-t-il vraiment ?** Oui : poids et mesures d'une personne = données de santé (art. 9). Base légale :
   consentement explicite. En production réelle, il faudrait un hébergeur certifié HDS.
10. **Vos sauvegardes ?** `pg_dump` à chaque lancement (au plus une par jour), relue avant d'être gardée, 30 jours de
    rotation inscrits au registre ; restauration en une seule transaction, testée en CI (perte totale, archive
    corrompue). Les mesures restent chiffrées dans la sauvegarde, et la clé n'est jamais rangée avec elle.
11. **Un compte effacé revient-il après une restauration ?** Non : le script compare les comptes présents avant la
    restauration (empreintes, jamais d'e-mail en clair) et efface de nouveau ceux qui avaient disparu, puis supprime
    toutes les sessions. Limite écrite au registre : un effacement fait entre la dernière sauvegarde et une perte totale.

## IA et service (E2, E3)

12. **Pourquoi un gradient boosting ?** Données tabulaires de taille moyenne : il a battu la régression linéaire en
    validation croisée (MAE 2,60 contre 2,72) sans réglage excessif. Un réseau de neurones n'apporte rien ici.
13. **Comment savez-vous que le modèle est bon ?** Il est comparé à une formule publiée (RFM 2018) sur des personnes de
    2017-2018 jamais vues : 2,68 points d'erreur contre 3,16, soit 15 % de moins. Et il est meilleur dans chaque sous-groupe.
14. **Pourquoi un découpage temporel ?** Pour simuler l'arrivée de nouvelles personnes après l'entraînement ; c'est plus
    exigeant qu'un découpage aléatoire.
15. **Que veut dire votre intervalle à 90 % ?** Quantile 90 % des erreurs hors pli de la validation croisée (méthode « CV » au sens
    de MAPIE, sans garantie théorique) : il contient la vraie valeur dans 89 % des cas du test. Il est plus étroit
    qu'il ne faudrait dans certains groupes (femmes, IMC sous 25) : un intervalle adaptatif (régression quantile
    conformalisée) est la suite prévue. On affiche toujours une fourchette, jamais un chiffre seul.
16. **Le modèle est-il équitable ?** On mesure l'erreur par sexe, âge, IMC et origine. L'origine n'est **pas** une variable
    du modèle, elle ne sert qu'à vérifier l'équité. Le modèle bat RFM partout.
17. **Quelle variable compte le plus ?** Le sexe puis le tour de taille (importance par permutation), cohérent avec la
    physiologie. Réserve de la documentation de scikit-learn : poids, taille et tour de taille varient ensemble, donc
    l'importance de chacun est probablement sous-estimée.
18. **À quoi sert le filtre de Kalman ?** À corriger la formule de dépense avec les pesées réelles. Il gère le bruit (eau,
    digestion) et les jours manquants, et donne un intervalle de confiance. Sur le profil de démonstration : 2 890 kcal
    prédits par la formule, 2 630 ± 208 kcal estimés d'après ses pesées.
19. **Vous avez simulé des données pour le Kalman ?** Oui, à deux endroits, et c'est écrit : dans les **tests**, pour
    vérifier qu'il retrouve une dépense connue d'avance, et dans le **profil de démonstration**, fictif par respect du
    RGPD, dont les pesées sont simulées à partir d'une dépense cachée (2 650 kcal au départ, `app/seed_demo.py`). Aucun
    modèle n'est entraîné sur des données simulées.
20. **Pourquoi le modèle de Hall plutôt que 7 700 kcal par kg ?** La règle des 7 700 suppose une perte linéaire sans fin ;
    le corps s'adapte. Hall linéarisé : la perte ralentit, ce qui donne des attentes réalistes et moins d'abandon.
21. **Pourquoi un modèle local pour la démo, et Mistral pour une version hébergée ?** Même code, deux configurations.
    En démo, sur mon PC (RTX 4070) : pas de réseau ni de crédits, et aucune donnée de santé ne quitte la machine. Sur
    un serveur sans GPU, Mistral Small : meilleur en français au benchmark de 5 services, société et hébergement
    européens, impact publié. Gemini gratuit est exclu par ses propres CGU.
22. **Pourquoi Gemma 4 26B ?** Banc d'essai de 7 modèles dans le vrai chatbot, sur les 8 questions de la démo : 8/8 bons
    outils, 8/8 réponses conformes, aucune page inventée, 7,8 s de médiane, et le même score dans les deux séries (coach
    2.3.3 puis 2.4.0). Ministral 3 8B fait aussi bien dans la seconde, plus vite et avec 6 Go : c'est le choix pour un
    poste plus léger. Le chiffre attendu (5 questions sur 8) est comparé au calcul de l'application. C'est un mélange
    d'experts : 26 milliards de paramètres mais 3,8 actifs par jeton, donc il tient le débordement en mémoire vive. Plus
    gros n'est pas mieux : Ministral 8B fait 8/8, gpt-oss 20B 6/8.
23. **Et si le modèle tombe ou rame pendant la démo ?** Mode de secours automatique : mêmes outils, mêmes chiffres, sans
    LLM. L'alerte `ChatbotEnModeSecours` prévient l'équipe. Plan B : `gemma4:12b-it-qat`, même score.
24. **À quoi sert votre banc d'essai ?** À choisir le modèle sur des faits, et à faire progresser le coach. Il a donné cinq
    réglages, verrouillés chacun par un test : une seule prévision, celle de Hall ; la masse grasse lue dans le profil ; une
    recherche qui ignore la ponctuation (« riz blanc cuit ») ; cinq appels d'outils au plus par tour ; la prévision demandée
    (« 300 kcal de moins, dans 3 mois ») calculée par l'application, jamais par le modèle.
25. **Comment empêchez-vous le chatbot d'halluciner ?** Il ne produit aucun chiffre lui-même : bilan, aliments, masse grasse
    et prévision viennent d'outils testés. Les extraits officiels sont fournis avant l'appel, et une page citée qui n'y
    figure pas est retirée de la réponse et comptée dans une métrique.
26. **Injection de prompt ?** Outils en lecture seule, liés au compte côté serveur, résultats présentés comme des données,
    4 tours et 5 appels par tour au maximum, garde-fous déterministes avant et après le LLM, historique compris : une phrase
    bloquée n'est jamais renvoyée au modèle au message suivant.
27. **Que voit le modèle de l'utilisateur ?** La question, et son bilan (antécédents déclarés compris) si la question parle de
    lui ou si le modèle appelle l'outil ; jamais le nom ni l'e-mail. « Combien de calories dans une pomme ? » part sans le
    bilan : c'est la minimisation. En local, rien ne sort du PC (seul un code-barres inconnu est cherché sur Open Food Facts) ; en version
    hébergée, Mistral (UE) reçoit ces données pseudonymisées. Le texte n'est pas stocké.
28. **Pourquoi BM25 et pas des embeddings ?** Le coach cherche dans les dix pages de recommandations du rapport : 26 passages
    sur les 102 extraits. BM25 répond en moins d'une milliseconde, sans modèle à héberger, et on sait pourquoi un passage remonte.

## Application et industrialisation (E3, E4)

29. **Comment fonctionne l'authentification ?** JWT d'accès de 15 minutes et jeton de renouvellement de 7 jours, avec
    rotation à chaque usage ; la réutilisation d'un jeton déjà échangé révoque tous les jetons de renouvellement de
    l'utilisateur, donc toutes ses sessions. L'interface ne renouvelle qu'une fois quand plusieurs appels reçoivent 401.
30. **Quelles protections OWASP ?** Contrôle par objet (aucun identifiant d'utilisateur dans les routes), validation stricte
    (champs inconnus refusés), limitation de débit, réponse identique pour e-mail inconnu ou mauvais mot de passe, CSP
    stricte, en-têtes de sécurité, codes-barres validés avant tout appel externe.
31. **Comment testez-vous ?** 768 tests, dont 24 parcours dans un vrai Chrome, 90 % de couverture, seuil bloquant à 80 %,
    exécutés sur PostgreSQL en CI.
32. **Que fait votre CI ?** Lint, tests sur PostgreSQL, couverture, vérification des règles d'alerte, construction et
    démarrage de l'image.
33. **Et la chaîne MLOps ?** Tests des données, entraînement suivi par MLflow, validation (le modèle doit battre RFM sinon
    la chaîne s'arrête), rapport d'évaluation posté sur la pull request
    ([exemple](https://github.com/Rateur/nutri-predict/pull/1)). La comparaison porte sur la formule, pas sur le
    modèle en service : un recul se lit dans la fiche du modèle avant de fusionner. Jusqu'au 22 décembre, un `| tee` avalait
    le code d'erreur et la chaîne serait restée verte : trouvé en relisant, corrigé avec un test.
34. **Comment livrez-vous ?** Sur un tag de version : la CI est rejouée, l'image est publiée sur GHCR, puis la release est
    créée avec la fiche du modèle.
35. **Pourquoi pas de React ?** Pas d'étape de build, page légère, CSP stricte sans exception : c'est aussi un choix
    d'éco-conception.
36. **Accessibilité ?** Critères RGAA dans chaque user story, puis un audit WCAG 2.2 niveau AA (6 décembre 2026) dont tous
    les points sont traités : focus visible, erreurs annoncées, 320 px sans débordement, graphiques décrits par leurs
    chiffres. 5 tests les verrouillent (`test_interface.py`) ; détail dans `docs/accessibilite.md`. Étape suivante : un essai
    avec un lecteur d'écran et ses utilisateurs.
37. **Comment avez-vous travaillé en agile seul ?** Kanban public, six lots courts, une branche par sujet, une revue à chaque
    fusion. Git montre la cadence réelle : une refonte en deux journées intensives les 5 et 6 décembre, puis des versions
    étiquetées, de la 2.0.0 à la 2.4.0. Les pistes écartées sont tracées avec leur raison. En équipe, j'ajouterais
    un point quotidien et une rétrospective à date fixe.

## Monitoring et incident (E5)

38. **Quelles métriques suivez-vous ?** Disponibilité, erreurs 5xx, latence p95, échecs de connexion, latence du modèle,
    dérive des entrées, part hors domaine, repli du chatbot, erreurs et jetons LLM, et la disponibilité réelle par une
    sonde boîte noire de `/ready` (API + base). 12 règles d'alerte, seuils justifiés et testés par `promtool test rules`.
39. **Comment calculez-vous la dérive ?** Écart entre la moyenne des 200 dernières entrées et la moyenne d'entraînement,
    en écarts-types. Au-delà de 0,5 (effet « moyen » de Cohen) pendant 30 minutes : alerte.
40. **Vos alertes fonctionnent-elles vraiment ?** Prometheus → Alertmanager → webhook de l'application protégé par jeton
    → journal JSON, compteur et liste pour l'administrateur. Testé de bout en bout dans Docker : je simule une panne du
    LLM, le webhook reçoit l'alerte 30 s après son déclenchement. Et ce test a d'abord **échoué** : c'est mon second incident.
41. **Pourquoi l'alerte ne partait-elle pas ?** Les 8 erreurs sont arrivées entre deux collectes de Prometheus : la série
    du compteur est née directement à 8, et `increase()` ne voyait aucune hausse. Correctif : créer les séries à 0 au
    démarrage, borner les raisons d'erreur (4 valeurs au lieu du nom de l'exception) et alerter sur la somme. Leçon :
    une alerte se teste en la voyant partir.
42. **Racontez votre incident.** Le monitoring a montré une dérive (scores jusqu'à 1,05) alors qu'un seul utilisateur
    rechargeait son bilan : chaque affichage comptait comme une prédiction. Reproduit par un test (40 lignes au lieu
    d'une), corrigé (un profil compte une fois par jour), fusionné depuis une branche `fix/`, documenté.
43. **Quand réentraîner ?** Dérive persistante plus de 24 h, plus de 20 % d'entrées hors domaine, ou nouvelle vague NHANES.
    Export pseudonymisé pour analyser la population, puis chaîne MLOps.

## Paramètres et antécédents

44. **Votre modèle prend-il assez de paramètres en compte ?** Oui, et chacun est justifié : sexe, âge, poids, taille, tour
    de taille pour la masse grasse ; poids quotidien, apports et activité pour la dépense ; objectif, poids visé et
    antécédents pour les recommandations. *Montrer `docs/parametres-pris-en-compte.md`.*
45. **Et les antécédents médicaux ?** Ils sont dans le profil, facultatifs et chiffrés. Ils **adaptent les
    recommandations** : aucun déficit en cas d'antécédent de trouble alimentaire ou de grossesse, déficit plafonné à
    300 kcal pour le diabète, une maladie rénale ou cardiaque.
46. **Pourquoi ne pas les mettre dans le modèle ?** Je l'ai testé : ajouter le diabète réduit l'erreur de 0,008 point,
    rien. Règle fixée avant l'expérience : 0,05 point minimum. On ne collecte pas une donnée de santé sans gain (RGPD,
    minimisation). Et l'effet réel d'une thyroïde ou d'un traitement sur la dépense est **mesuré** par le filtre de Kalman.

## Questions pièges

47. **Qu'est-ce qui a changé depuis la session précédente ?** Le socle. La cible était calculée par une formule ; elle est
    maintenant mesurée par DXA sur 11 707 adultes. Le modèle doit battre une formule publiée pour être livré, et la dépense
    est apprise sur les vraies pesées. J'ai suivi la remarque du jury point par point (`docs/parametres-pris-en-compte.md`).
48. **Est-ce un dispositif médical ?** Non : bien-être, sans diagnostic ni traitement. Le coach oriente vers un
    professionnel dans les situations sensibles. C'est un système à risque limité au sens de l'AI Act (transparence).
49. **Quelle est la suite ?** Valider le modèle sur une population française, essayer le filtre de Kalman sur de
    vrais suivis de 6 à 8 semaines, et déployer en hébergement HDS. C'est écrit dans l'avis de la PoC. Côté produit :
    masquer la masse grasse et l'IMC quand un antécédent de trouble alimentaire est déclaré, et reconnaître les phrases
    sur l'image du corps.
50. **Combien ça coûte ?** 0 € pour le développement et la démonstration, qui tourne sur mon PC.
    Une démo hébergée sans données réelles : environ 5 € par mois de serveur, plus environ 5 € de crédits Mistral. Avec de vraies
    données, ce qui coûte n'est pas le serveur mais la conformité : chez OVHcloud, par exemple, l'option HDS exige un
    support Business ou Enterprise. Je ne l'ai pas chiffré précisément, c'est pour ça que je ne l'ai pas fait.
51. **Le mettriez-vous en ligne ?** Pas en l'état. L'avis de la PoC pose trois conditions avant de recevoir de vraies
    données : valider le modèle sur une population française, mesurer le filtre sur de vrais suivis, et héberger chez un
    hébergeur certifié HDS, après une analyse d'impact. Aujourd'hui, le code est libre (MIT) et s'installe en une
    commande : chacun garde ses données chez lui.
52. **Pourquoi ce sujet ?** Parce que les applications de nutrition affichent un objectif faux avec beaucoup d'assurance,
    et que ce sont les personnes les plus fragiles qui en paient le prix. Je voulais un outil qui mesure au lieu de
    supposer, et qui sache dire non : c'est pour ça que les garde-fous passent avant le modèle de langage.
53. **Votre outil est-il risqué pour une personne qui a un trouble de l'image du corps ?** Il n'est pas conçu pour ces
    personnes : il affiche des chiffres corporels, et c'est un risque connu des applications de suivi. Des signes de
    trouble alimentaire orientent vers un professionnel avant même le modèle de langage, et un antécédent déclaré supprime
    tout déficit et tout conseil de perte. Étape suivante, avant toute ouverture au public : masquer la masse grasse et l'IMC pour ces
    profils, et reconnaître les phrases sur l'image du corps.
