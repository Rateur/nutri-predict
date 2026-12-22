# Modélisation des données — méthode Merise

Le modèle part des besoins du coach : un utilisateur a **un profil**, se **pèse** au plus une fois par jour,
**consigne** ses repas en s'appuyant (ou non) sur un **aliment** du référentiel, et utilise le **chatbot**.
Les prédictions du modèle sont journalisées **sans lien avec l'utilisateur** pour le monitoring.

## MCD — modèle conceptuel

```mermaid
erDiagram
    direction LR
    UTILISATEUR ||--o| PROFIL : "possède (0,1 — 1,1)"
    UTILISATEUR ||--o{ MESURE : "se pèse (0,n — 1,1)"
    UTILISATEUR ||--o{ JETON_RENOUVELLEMENT : "détient (0,n — 1,1)"
    UTILISATEUR |o--o{ EVENEMENT_CHAT : "déclenche (0,n — 0,1)"
    UTILISATEUR ||--o{ ENTREE_JOURNAL : "consigne (0,n — 1,1)"
    ALIMENT |o--o{ ENTREE_JOURNAL : "correspond à (0,n — 0,1)"

    UTILISATEUR {
        int id PK
        string email UK
        string mot_de_passe_hache
        string role
        datetime consentement_sante
        datetime creation
        datetime derniere_activite
    }
    PROFIL {
        char sexe
        int annee_naissance
        float taille_cm "chiffré"
        string niveau_activite
        string objectif
        float poids_cible_kg "chiffré"
        string antecedents "chiffré, facultatif"
    }
    MESURE {
        int id PK
        date jour
        float poids_kg "chiffré"
        float tour_taille_cm "chiffré"
    }
    ALIMENT {
        int id PK
        string source
        string id_source
        string nom
        string marque
        string groupe
        float energie_kcal
        float proteines_lipides_glucides "pour 100 g"
        char nutriscore
    }
    ENTREE_JOURNAL {
        int id PK
        date jour
        string libelle
        float quantite_g
        float energie_proteines_glucides_lipides "recopiés"
    }
    JETON_RENOUVELLEMENT {
        string jti PK
        datetime expiration
        bool revoque
    }
    EVENEMENT_CHAT {
        int id PK
        datetime date
        string fournisseur
        float latence_ms
        int jetons
        string outils
        bool repli
    }
    JOURNAL_PREDICTION {
        int id PK
        datetime date
        string version_modele
        int age_poids_taille_tour "arrondis"
        float masse_grasse_pct
    }
```

| Association | Cardinalités | Règle de gestion |
|---|---|---|
| POSSÉDER (Utilisateur — Profil) | 0,1 — 1,1 | Le profil est créé après l'inscription ; il appartient à un seul utilisateur. |
| SE PESER (Utilisateur — Mesure) | 0,n — 1,1 | Une seule mesure par jour : la dernière saisie du jour remplace la précédente. |
| CONSIGNER (Utilisateur — Entrée) | 0,n — 1,1 | Chaque entrée du journal appartient à un utilisateur. |
| CORRESPONDRE (Aliment — Entrée) | 0,n — 0,1 | Une entrée peut être libre (aliment absent du référentiel). Les valeurs nutritionnelles sont **recopiées** : corriger le référentiel ne réécrit pas l'historique. |
| DÉTENIR (Utilisateur — Jeton) | 0,n — 1,1 | Un jeton de renouvellement par session, révocable. |
| DÉCLENCHER (Utilisateur — Événement chat) | 0,n — 0,1 | L'événement survit à la suppression du compte, mais anonymisé (lien mis à NULL). |
| JOURNAL_PRÉDICTION | entité isolée | Volontairement sans lien vers l'utilisateur (minimisation RGPD). |

## MLD — modèle logique

- **utilisateur** (<u>id</u>, email, password_hash, role, health_consent_at, created_at, last_seen_at)
- **profil** (<u>#user_id</u>, sex, birth_year, height_cm, activity, goal, target_weight_kg, antecedents, updated_at)
- **mesure** (<u>id</u>, #user_id, day, weight_kg, waist_cm) — unique (user_id, day)
- **aliment** (<u>id</u>, source, source_id, name, name_search, brand, groupe, kcal, protein_g, carbs_g, fat_g, sugars_g, fiber_g, sat_fat_g, salt_g, nutriscore) — unique (source, source_id)
- **entree_journal** (<u>id</u>, #user_id, #food_id, day, label, quantity_g, kcal, protein_g, carbs_g, fat_g, created_at)
- **jeton_renouvellement** (<u>jti</u>, #user_id, expires_at, revoked)
- **evenement_chat** (<u>id</u>, #user_id, created_at, provider, latency_ms, prompt_tokens, completion_tokens, tools, fallback)
- **journal_prediction** (<u>id</u>, created_at, model_version, sex, age, weight_kg, height_cm, waist_cm, body_fat_pct, latency_ms)

Clés étrangères : `ON DELETE CASCADE` depuis utilisateur (droit à l'effacement en une requête),
`SET NULL` pour aliment → entrée et utilisateur → événement de chat.

## MPD — modèle physique

Le MPD est le code SQLAlchemy de `app/models.py`. Le script PostgreSQL correspondant est généré par
`python -m app.db` dans [`schema_postgresql.sql`](schema_postgresql.sql) ; il s'exécute sans erreur sur PostgreSQL 16
(conteneur `db` de `docker-compose.yml`) et SQLite (développement et tests).

Contraintes portées par la base (et pas seulement par l'API) : unicités, `CHECK` sur sexe / activité /
objectif / source / énergie (0–900 kcal) / quantité (0–3 kg), clés étrangères.
Index : `ix_aliment_name_search` (nom exact ou début du nom ; la recherche par mots, `LIKE '%mot%'`, lit les 30 222 lignes), `ix_journal_user_day` (journal d'un utilisateur sur une période),
`ix_entree_journal_day` (extraction de tous les comptes depuis une date).

## Choix du SGBD

| Besoin | PostgreSQL (production) | SQLite (dev, tests) |
|---|---|---|
| Données relationnelles avec intégrité (FK, CHECK, unicité) | oui | oui (FK activées par `PRAGMA foreign_keys=ON`) |
| Accès concurrent de l'API et des tâches de purge | oui (MVCC) | limité : réservé au poste de dev |
| Données de santé : transactions ACID, sauvegardes, rôles | oui | non pertinent |
| Zéro installation pour la démo et la CI | — | oui |

Sauvegardes : `scripts/sauvegarde.sh` (`pg_dump`, gardées 30 jours), restauration en une transaction par
`scripts/restauration.sh`. Rôles : la démo n'en crée pas, l'API se connecte avec le compte propriétaire créé par
l'image PostgreSQL (limite connue).

Une base documentaire (MongoDB) a été écartée : les données sont fortement structurées et reliées
(utilisateur → mesures → journal → aliments), et l'intégrité référentielle est une exigence RGPD
(suppression en cascade).

## Sécurité et RGPD dans le modèle

- **Chiffrement applicatif AES-256-GCM** des données de santé (taille, poids, tour de taille, poids cible, antécédents)
  via les types `EncryptedFloat` et `EncryptedText` : un vol de la base ne donne pas ces valeurs dans les tables du compte.
  Le journal des prédictions garde, lui, des mesures arrondies en clair, sans identifiant : avec très peu de comptes, sexe et âge
  permettraient de recouper. La clé est fournie par l'environnement, jamais versionnée.
- **Mots de passe** hachés avec scrypt (n = 2^14, r = 8, p = 5, un des réglages minimaux de l'OWASP ; paramètres gardés avec le
  hachage, sel aléatoire, comparaison en temps constant).
- **Minimisation** : année de naissance plutôt que date ; journal des prédictions sans identifiant et arrondi ;
  événements de chat sans le texte des messages.
- Registre et durées de conservation : [`../rgpd/registre-des-traitements.md`](../rgpd/registre-des-traitements.md).

## Installation et import (reproductible)

```bash
python -m pipeline.import_db   # crée les tables puis importe data/processed/foods.parquet (idempotent)
python -m app.seed_demo        # profil de démonstration FICTIF, 8 semaines de pesées et de repas
python -m pipeline.purge --dry-run   # simulation de la procédure de tri RGPD
```

## Évolution du schéma

| Date | Changement | Script pour une base existante (PostgreSQL) |
|---|---|---|
| 05/12/2026 | Antécédents déclarés, chiffrés, dans `profil` | `ALTER TABLE profil ADD COLUMN antecedents VARCHAR(400);` |
| 22/12/2026 | Garde-fou retiré d'`evenement_chat` (donnée de santé reliée au compte), table réécrite pour effacer les valeurs du disque ; index sur `entree_journal.day` | Appliqué au démarrage par `init_db` (`app/db.py`), relançable et testé |

`create_all` crée les tables manquantes mais ne modifie pas une table existante : `init_db` applique donc lui-même ces deux
changements. Il n'y a pas de retour arrière : une version antérieure à la 2.3.3 attend la colonne supprimée. Au-delà de ce
projet, ces évolutions seraient gérées par un outil de migration (Alembic).
