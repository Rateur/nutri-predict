#!/usr/bin/env bash
# NutriPredict en une commande, dans Docker : vérifie, prépare .env, démarre la pile, contrôle et fait le bilan.
# Le modèle de langage (Ollama) tourne hors Docker, sur la machine : sous Windows, scripts/start.ps1 le lance
# puis appelle ce script dans WSL. Sous Linux, lancez Ollama vous-même (port OLLAMA_PORT) ou --sans-ia.
#
#   bash scripts/start.sh                  image publiée, coach sur le modèle local
#   bash scripts/start.sh --sans-ia        coach en mode secours, sans modèle de langage
#   bash scripts/start.sh --build          reconstruit l'image depuis le code (tag « local »)
#   bash scripts/start.sh --modele gemma4:12b-it-qat
set -euo pipefail
cd "$(dirname "$0")/.."

MODELE="gemma4:26b"
IA=1
BUILD=0
while [ $# -gt 0 ]; do
    case "$1" in
        --sans-ia) IA=0 ;;
        --build) BUILD=1 ;;
        --modele) MODELE="${2:?--modele attend un nom de modèle}"; shift ;;
        -h|--aide|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Option inconnue : $1 (voir --aide)" >&2; exit 2 ;;
    esac
    shift
done

etape() { printf '\n\033[35m==> %s\033[0m\n' "$1"; }
erreur() { printf '\033[31mERREUR : %s\033[0m\n' "$1" >&2; exit 1; }
# Valeur d'une variable (environnement, sinon .env, sinon la valeur par défaut), sans l'afficher. Même ordre que Compose.
lire_env() {
    local v="${!1:-}"
    [ -n "$v" ] || v="$(grep -E "^$1=" .env 2>/dev/null | tail -n 1 | cut -d= -f2- || true)"
    printf '%s' "${v:-$2}"
}
secret() { head -c 32 /dev/urandom | base64 | tr '+/' '-_' | tr -d '\n'; }
sous_wsl() { grep -qi microsoft /proc/version 2>/dev/null; }

etape "Vérifications"
command -v docker >/dev/null || erreur "Docker est introuvable. Installez Docker Engine (ou Docker Desktop) puis relancez."
docker compose version >/dev/null 2>&1 || erreur "docker compose (v2) est introuvable."
docker info >/dev/null 2>&1 || erreur "Le service Docker ne répond pas (sudo service docker start ?)."

if [ ! -f .env ]; then
    etape "Premier lancement : création de .env avec des secrets aléatoires"
    cp .env.example .env
    for cle in ENCRYPTION_KEY JWT_SECRET POSTGRES_PASSWORD GRAFANA_PASSWORD ALERT_WEBHOOK_TOKEN EXPORT_SALT DEMO_PASSWORD; do
        sed -i "s|^$cle=\$|$cle=$(secret)|" .env
    done
    chmod 600 .env
    echo "Fichier .env créé (jamais commité). Le mot de passe du compte de démo est DEMO_PASSWORD."
    [ -z "$(find sauvegardes -maxdepth 1 -name '*.dump' -print -quit 2>/dev/null)" ]         || echo "Attention : des sauvegardes existent ; elles ne se relisent qu'avec l'ancienne ENCRYPTION_KEY."
fi
manquants=""
for cle in ENCRYPTION_KEY JWT_SECRET POSTGRES_USER POSTGRES_PASSWORD GRAFANA_PASSWORD ALERT_WEBHOOK_TOKEN DEMO_PASSWORD; do
    [ -n "$(lire_env "$cle" "")" ] || manquants="$manquants $cle"
done
[ -z "$manquants" ] || erreur "valeurs vides dans .env :$manquants (voir les commentaires de .env.example)."

NUTRI_PORT="$(lire_env NUTRI_PORT 8000)"
GRAFANA_PORT="$(lire_env GRAFANA_PORT 3000)"
OLLAMA_PORT="$(lire_env OLLAMA_PORT 11435)"
for port in "$NUTRI_PORT" "$GRAFANA_PORT" 9090 9093; do
    proprietaire="$(docker ps --format '{{.Names}} {{.Ports}}' | grep -E "[:.]$port->" | grep -v '^nutri-predict-' | cut -d' ' -f1 || true)"
    [ -z "$proprietaire" ] || erreur "le port $port est déjà pris par le conteneur « $proprietaire ». \
Choisissez-en un autre dans .env (NUTRI_PORT=8020 ou GRAFANA_PORT=3020) ou arrêtez ce conteneur."
done

export NUTRI_PORT GRAFANA_PORT OLLAMA_PORT
profils=()
if [ "$IA" -eq 1 ]; then
    curl -fsS --max-time 3 "http://127.0.0.1:$OLLAMA_PORT/api/version" >/dev/null 2>&1 \
        || erreur "Ollama ne répond pas sur 127.0.0.1:$OLLAMA_PORT. Sous Windows, lancez scripts/start.ps1 ; \
ailleurs, démarrez Ollama (OLLAMA_HOST=127.0.0.1:$OLLAMA_PORT OLLAMA_CONTEXT_LENGTH=16384 ollama serve) ou relancez avec --sans-ia."
    # Le relais écoute sur la passerelle du réseau Docker par défaut, jamais sur toutes les interfaces.
    OLLAMA_RELAIS_IP="$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')"
    export OLLAMA_RELAIS_IP
    export LLM_API_URL="http://host.docker.internal:11436/v1/chat/completions"
    export LLM_MODEL="$MODELE" LLM_API_KEY="ollama-local" LLM_REASONING_EFFORT="none" LLM_TIMEOUT_SECONDS="90"
    profils=(--profile ia)
else
    export LLM_API_KEY=""   # clé vide : le coach répond en mode secours, avec les mêmes outils et les mêmes chiffres
fi

if [ "$BUILD" -eq 1 ]; then
    etape "Construction de l'image depuis le code (tag local)"
    export NUTRI_VERSION=local
    # Réseau de l'hôte pour la construction : sous WSL en réseau mirrored, les conteneurs de construction n'ont pas
    # de DNS. Construite ici plutôt que par compose, qui exigerait --allow=network.host.
    docker build --network host -t "ghcr.io/rateur/nutri-predict:local" .
    docker compose "${profils[@]}" up -d --pull missing --no-build --quiet-pull
else
    etape "Démarrage avec l'image publiée ghcr.io/rateur/nutri-predict:$(lire_env NUTRI_VERSION 2.3.3)"
    docker compose "${profils[@]}" up -d --pull missing --no-build --quiet-pull
fi

etape "Import des données et profil de démonstration"
for _ in $(seq 1 120); do
    etat="$(docker compose ps -a init --format '{{.State}} {{.ExitCode}}')"
    case "$etat" in exited\ 0) break ;; exited\ *) docker compose logs init | tail -n 20; erreur "l'initialisation a échoué ($etat)." ;; esac
    sleep 2
done
[ "${etat:-}" = "exited 0" ] || erreur "l'initialisation n'a pas fini en 4 minutes (docker compose logs init)."

etape "Attente de l'API"
for _ in $(seq 1 60); do
    [ "$(docker compose ps api --format '{{.Health}}')" = "healthy" ] && break
    sleep 2
done
[ "$(docker compose ps api --format '{{.Health}}')" = "healthy" ] || { docker compose logs api | tail -n 20; erreur "l'API n'est pas en bonne santé."; }
# Règles et cibles sont montées depuis le dépôt : « up » ne recrée pas un conteneur inchangé, SIGHUP les relit.
# Signal envoyé de l'intérieur : après un « compose … -s HUP », Docker croit le conteneur arrêté à la main et ne le relance plus.
for service in prometheus alertmanager; do
    docker compose exec -T $service kill -HUP 1 >/dev/null 2>&1 || true
done

echec=0
coach="mode secours, sans modèle de langage"
if [ "$IA" -eq 1 ]; then
    etape "Le coach joint-il le modèle local ?"
    if docker compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://host.docker.internal:11436/api/version', timeout=5)" 2>/dev/null; then
        echo "Oui : $MODELE via le relais $OLLAMA_RELAIS_IP:11436."
        coach="modèle local $MODELE"
    else
        echec=1
        coach="mode secours : le relais vers le modèle local est bloqué"
        echo "Non : le relais n'est pas joignable depuis l'API (le coach répondra en mode secours)."
        sous_wsl && echo "Sous WSL avec UFW, autorisez uniquement ce passage (une seule fois) :
  sudo ufw allow in on br-nutri to $OLLAMA_RELAIS_IP port 11436 proto tcp comment 'NutriPredict relais Ollama'"
    fi
fi

etape "L'application est-elle joignable depuis la machine ?"
if curl -fsS --max-time 5 "http://127.0.0.1:$NUTRI_PORT/ready" >/dev/null 2>&1; then
    echo "Oui."
else
    echec=1
    echo "Non : http://127.0.0.1:$NUTRI_PORT ne répond pas depuis la machine, alors que l'API tourne."
    sous_wsl && echo "Sous WSL (réseau mirrored) avec UFW, autorisez uniquement le loopback de la machine (une seule fois) :
  sudo ufw allow in on loopback0 from 127.0.0.1 to 127.0.0.1 port $NUTRI_PORT,$GRAFANA_PORT,9090,9093 proto tcp comment 'NutriPredict navigateur'"
fi

etape "Sauvegarde de la base (au plus une par jour)"
if [ -n "$(find sauvegardes -maxdepth 1 -name 'nutripredict-*.dump' -mmin -1440 -print -quit 2>/dev/null)" ]; then
    echo "Une sauvegarde de moins de 24 h existe déjà."
elif ! bash scripts/sauvegarde.sh; then
    echec=1
    echo "La sauvegarde a échoué ; l'application tourne quand même (relancez : bash scripts/sauvegarde.sh)."
fi
derniere="$(find sauvegardes -maxdepth 1 -name 'nutripredict-*.dump' 2>/dev/null | sort | tail -n 1 || true)"

etape "Bilan"
docker compose "${profils[@]}" ps --format 'table {{.Service}}\t{{.Status}}'
cat <<FIN

  Application  http://127.0.0.1:$NUTRI_PORT   (compte demo@nutripredict.local, mot de passe : DEMO_PASSWORD dans .env)
  Grafana      http://127.0.0.1:$GRAFANA_PORT   (admin, mot de passe : GRAFANA_PASSWORD dans .env)
  Prometheus   http://127.0.0.1:9090     Alertmanager  http://127.0.0.1:9093
  Coach        $coach
  Sauvegarde   ${derniere:-aucune}   (restaurer : bash scripts/restauration.sh)

  Arrêter      docker compose --profile ia down        (les données sont gardées)
  Journaux     docker compose logs -f api
FIN
exit "$echec"
