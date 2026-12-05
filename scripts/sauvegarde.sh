#!/usr/bin/env bash
# Sauvegarde de la base de la pile dans sauvegardes/ : pg_dump au format custom (compressé), archive relue, puis
# rotation (fichiers de plus de 30 jours supprimés : durée inscrite au registre RGPD).
#   bash scripts/sauvegarde.sh          Windows, depuis le dossier du projet : wsl bash scripts/sauvegarde.sh
# start.sh en lance une à chaque démarrage (au plus une par jour). Restauration : scripts/restauration.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077   # sans effet sur un disque Windows (/mnt/c) : la protection y vient des droits du profil Windows
mkdir -p sauvegardes
fichier="sauvegardes/${PREFIXE:-nutripredict}-$(date +%Y%m%d-%H%M%S).dump"
trap 'rm -f "$fichier.en-cours"' EXIT
# -T : sans pseudo-terminal, sinon l'archive binaire est corrompue. Variables développées dans le conteneur.
# shellcheck disable=SC2016
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$fichier.en-cours"
docker compose exec -T db pg_restore --list < "$fichier.en-cours" > /dev/null
mv "$fichier.en-cours" "$fichier"
# Rotation seulement après une sauvegarde relue : jamais de suppression sans copie plus récente valide.
find sauvegardes -maxdepth 1 -name '*.dump' -mmin +43200 -delete
echo "Sauvegarde : $fichier ($(du -h "$fichier" | cut -f1))"
