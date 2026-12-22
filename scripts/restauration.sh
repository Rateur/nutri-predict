#!/usr/bin/env bash
# Restauration de la base depuis sauvegardes/ (par défaut la plus récente), pile démarrée.
#   bash scripts/restauration.sh [--oui] [--sans-reeffacement] [sauvegardes/nutripredict-AAAAMMJJ-HHMMSS.dump]
#   Windows, depuis le dossier du projet : wsl bash scripts/restauration.sh
# Archive relue, confirmation, copie de sécurité, API arrêtée, restauration en une seule transaction, effacements
# RGPD réappliqués, sessions supprimées, API relancée, purge, déchiffrement vérifié.
set -euo pipefail
cd "$(dirname "$0")/.."
OUI=0; REEFFACER=1; fichier=""
while [ $# -gt 0 ]; do
    case "$1" in
        --oui) OUI=1 ;;
        --sans-reeffacement) REEFFACER=0 ;;
        -h|--aide|--help) sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) echo "Option inconnue : $1 (voir --aide)" >&2; exit 2 ;;
        *) fichier="$1" ;;
    esac
    shift
done
erreur() { printf '\033[31mERREUR : %s\033[0m\n' "$1" >&2; exit 1; }
# shellcheck disable=SC2016  # variables développées dans le conteneur db
sql() { docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -q -tA -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; }
comptes() { echo "select (select count(*) from utilisateur)||' comptes, '||(select count(*) from mesure)||' pesées, '||(select count(*) from entree_journal)||' repas, '||(select count(*) from aliment)||' aliments';" | sql; }

[ -n "$fichier" ] || fichier="$(find sauvegardes -maxdepth 1 -name 'nutripredict-*.dump' 2>/dev/null | sort | tail -n 1 || true)"
[ -f "$fichier" ] || erreur "aucune sauvegarde trouvée (bash scripts/sauvegarde.sh)."
docker compose exec -T db pg_isready -q || erreur "la base ne tourne pas : lancez d'abord scripts/start.sh."
docker compose exec -T db pg_restore --list < "$fichier" > /dev/null || erreur "archive illisible : $fichier. Base inchangée."
echo "Sauvegarde choisie : $fichier"
echo "Base actuelle : $(comptes). Ce qui a été saisi depuis la sauvegarde sera perdu."
if [ "$OUI" -eq 0 ]; then
    [ -t 0 ] || erreur "sans terminal, confirmez avec --oui."
    read -r -p "Tapez RESTAURER pour continuer : " reponse
    [ "$reponse" = "RESTAURER" ] || erreur "abandon. Base inchangée."
fi
# Empreintes des comptes présents : aucun e-mail en clair hors de la base, aucun souci d'échappement dans COPY.
# Vide si seul le compte de démo existe (base recréée après une perte) : rien à réappliquer.
empreintes="$(echo "select md5(email) from utilisateur where exists (select 1 from utilisateur where email <> 'demo@nutripredict.local');" | sql)"
PREFIXE=avant-restauration bash scripts/sauvegarde.sh
docker compose stop api
trap 'docker compose start api >/dev/null' EXIT   # l'API repart aussi en cas d'échec
# shellcheck disable=SC2016
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --single-transaction --no-owner' < "$fichier" \
    || erreur "restauration annulée, rien n'a changé (transaction unique)."
if [ "$REEFFACER" -eq 1 ] && [ -n "$empreintes" ]; then
    n="$({ echo "create temp table avant(h text);"; echo "copy avant from stdin;"; printf '%s\n' "$empreintes" '\.'
           echo "with x as (delete from utilisateur u where not exists (select 1 from avant a where a.h = md5(u.email)) returning 1) select count(*) from x;"; } | sql)"
    echo "Comptes effacés depuis la sauvegarde, effacés de nouveau : $n"
fi
echo "delete from jeton_renouvellement;" | sql   # un jeton révoqué depuis la sauvegarde ne doit pas revivre
trap - EXIT
echo "analyze;" | sql   # statistiques de l'optimiseur : pg_restore ne les restaure pas (documentation PostgreSQL)
docker compose start api >/dev/null              # start et non up : up recréerait l'API sans les réglages LLM de start.sh
# (start relance aussi init, dont l'API dépend : import idempotent, purge, profil de démo recréé du jour)
for _ in $(seq 1 60); do [ "$(docker compose ps api --format '{{.Health}}')" = healthy ] && break; sleep 2; done
[ "$(docker compose ps api --format '{{.Health}}')" = healthy ] || erreur "l'API ne redémarre pas (docker compose logs api)."
docker compose exec -T api python -m pipeline.purge
docker compose exec -T api python -c "from sqlalchemy import select; from app.db import SessionLocal; from app.models import Measurement, Profile; s = SessionLocal(); n = sum(1 for p in s.scalars(select(Profile)) if p.height_cm) + sum(1 for m in s.scalars(select(Measurement)) if m.weight_kg); print(n, 'valeurs chiffrées relues')" \
    || erreur "ENCRYPTION_KEY de .env ne déchiffre pas cette sauvegarde : restaurez la copie sauvegardes/avant-restauration-… avec --sans-reeffacement."
echo "Restauration terminée : $(comptes)."
