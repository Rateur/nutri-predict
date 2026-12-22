# Registre des activités de traitement — NutriPredict

Registre tenu au titre de l'article 30 du RGPD. Responsable de traitement : porteur du projet NutriPredict
(projet de certification, données de démonstration fictives uniquement). Dernière mise à jour : décembre 2026.

> Les poids, mesures et objectifs liés à une personne sont des **données concernant la santé** (art. 9 RGPD) :
> leur traitement repose sur le **consentement explicite** de l'utilisateur (art. 9.2.a), recueilli à l'inscription
> par une case non pré-cochée et horodaté (`utilisateur.health_consent_at`). En production réelle, l'hébergement
> devrait être certifié HDS (art. L.1111-8 du Code de la santé publique).

| # | Traitement | Finalité | Base légale | Données | Personnes | Destinataires | Durée de conservation | Mesures de sécurité |
|---|---|---|---|---|---|---|---|---|
| 1 | Gestion des comptes | Authentifier l'utilisateur | Exécution du service (art. 6.1.b) | e-mail, mot de passe haché, rôle, dates | Utilisateurs | Application | Jusqu'à suppression du compte, ou **24 mois** d'inactivité | scrypt, JWT courts (15 min), jetons de renouvellement révocables |
| 2 | Suivi nutritionnel | Estimer dépense, masse grasse, prévision de poids | **Consentement explicite** (art. 9.2.a) | sexe, année de naissance, taille, poids, tour de taille, objectif, journal alimentaire, antécédents déclarés (facultatifs) | Utilisateurs | Application | Comme le compte ; effacement immédiat sur demande (`DELETE /api/v1/me`) | Chiffrement AES-256-GCM des mesures et des antécédents, accès limité au titulaire du compte |
| 3 | Chatbot nutrition | Répondre aux questions avec les outils du coach | Consentement explicite (art. 9.2.a) | question ; si elle parle de la personne, son bilan, dont les antécédents déclarés, **sans identité** | Utilisateurs | Modèle local (démonstration : aucun transfert) ; en version hébergée, sous-traitant Mistral AI (UE) | Non conservé par l'application (texte jamais stocké) | Pseudonymisation : aucun nom ni e-mail envoyé ; minimisation : une question générale part sans le bilan ; garde-fous santé |
| 4 | Journal des échanges du chatbot | Superviser le service (latence, coût, erreurs) | Intérêt légitime (art. 6.1.f) | compte, date, fournisseur, latence, nombre de jetons, outils appelés | Utilisateurs | Équipe technique | **12 mois** | Aucun texte de conversation ; quand un garde-fou de santé répond, l'échange est enregistré **sans le compte** et sans le motif, qui n'est que compté dans Prometheus |
| 5 | Journal des prédictions | Détecter la dérive du modèle | Intérêt légitime (art. 6.1.f) | sexe, âge, mesures **arrondies**, résultat, version du modèle | Aucun identifiant ; recoupable par sexe et âge si la base compte très peu de comptes | Équipe technique | **90 jours** | Pas d'identifiant, mesures arrondies |
| 6 | Journaux techniques (logs) | Sécurité, diagnostic d'incidents | Intérêt légitime (art. 6.1.f) | route, statut, latence, identifiant de requête | Utilisateurs | Équipe technique | 30 jours au plus (rotation de l'hébergeur ; en démonstration, taille bornée par Docker) | Pas de corps de requête ni de donnée de santé dans les logs, erreurs comprises (pile d'appels sans variables, erreurs SQL sans paramètres) |
| 7 | Export pseudonymisé | Suivi de dérive, préparation d'un réentraînement | Intérêt légitime (art. 6.1.f) | apports quotidiens agrégés, identifiant haché salé | Utilisateurs | Équipe data | 90 jours | Hachage SHA-256 salé, sel hors dépôt |

## Droits des personnes

| Droit | Mise en œuvre |
|---|---|
| Accès et portabilité | `GET /api/v1/me/export` : toutes les données du compte en JSON |
| Rectification | Modification du profil et des mesures dans l'application |
| Effacement | `DELETE /api/v1/me` : suppression en cascade (profil, mesures, journal, jetons) ; événements de chat anonymisés ; le compte effacé subsiste au plus 30 jours dans les sauvegardes, qui ne sont jamais consultées, et toute restauration réapplique les effacements (`scripts/restauration.sh`). Limite : un effacement fait entre la dernière sauvegarde et une perte totale de la base ne peut pas être réappliqué ; en production, les effacements seraient journalisés hors de la base |
| Retrait du consentement | Équivaut à l'effacement des données de santé (traitement 2 impossible sans consentement) |

## Procédure de tri

| Données | Règle | Traitement | Fréquence |
|---|---|---|---|
| Journal des prédictions | plus de 90 jours | **automatisé** : `python -m pipeline.purge` | à chaque démarrage de la pile (service `init`) et après chaque restauration |
| Événements de chat | plus de 12 mois | **automatisé** : `python -m pipeline.purge` | à chaque démarrage de la pile (service `init`) et après chaque restauration |
| Jetons de renouvellement | expirés ou révoqués ; tous supprimés après une restauration | **automatisé** : `python -m pipeline.purge` | à chaque démarrage de la pile (service `init`) et après chaque restauration |
| Comptes inactifs | 24 mois sans connexion | **automatisé** après un e-mail de prévenance à 23 mois (**manuel**, hors périmètre de la démo) | à chaque démarrage de la pile (service `init`) |
| Exports pseudonymisés `data/raw/app_*.parquet` | plus de 90 jours | **manuel** : suppression par l'équipe data | mensuelle |
| Demande d'effacement | à réception | **automatisé** par l'utilisateur (`DELETE /api/v1/me`) | immédiate |
| Sauvegardes `sauvegardes/*.dump` | plus de 30 jours | **automatisé** : `scripts/sauvegarde.sh` (rotation après chaque sauvegarde relue) | à chaque sauvegarde : au plus une par jour au lancement, plus les sauvegardes manuelles |

La pile ne tourne que pendant les séances d'utilisation : purge et rotation s'exécutent au démarrage suivant, si bien
qu'une donnée échue peut rester sur le disque jusqu'à ce démarrage. En production, le planificateur du serveur (cron)
lancerait les mêmes commandes chaque jour.

Le mode `--dry-run` de la purge compte les lignes concernées sans rien supprimer ; il est exécuté avant
chaque mise en production d'une nouvelle règle.

## Sauvegardes (mesure de sécurité, art. 32.1.c)

Une sauvegarde n'est pas un traitement de plus : c'est une mesure de sécurité du traitement 2.
- **Contenu** : toute la base, au format `pg_dump -Fc`. Mesures, taille, poids visé et antécédents restent chiffrés en
  AES-256-GCM ; l'e-mail, le sexe, l'année de naissance et le journal alimentaire sont en clair, comme dans la base.
- **Clé** : `ENCRYPTION_KEY` n'est jamais rangée dans `sauvegardes/` ; sans elle, une sauvegarde ne rend pas les données
  de santé lisibles.
- **Emplacement** : dossier `sauvegardes/` du projet, sur le disque de la machine, ignoré par Git et par Docker ; accès
  limité au compte de l'utilisateur.
- **Durée** : 30 jours, rotation automatique (procédure de tri ci-dessus). Une sauvegarde d'avant la 2.3.3 garde la colonne
  des garde-fous jusqu'à cette échéance ; une restauration la supprime de nouveau au démarrage.
- **Copie hors de la machine** : seulement sur un support chiffré.
