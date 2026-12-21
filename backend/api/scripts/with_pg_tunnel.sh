#!/usr/bin/env bash
# Ouvre un tunnel kubectl vers le Postgres du lac si nécessaire, puis lance COMMANDE.
# Usage : with_pg_tunnel.sh COMMANDE...
# Le tunnel n'est ouvert que si DATA_PATH est vide (mode lac), que l'hôte du catalogue
# est local et que son port ne répond pas ; un tunnel déjà ouvert est réutilisé.
# Un tunnel ouvert ici est relancé s'il tombe, puis refermé à la fin de la commande.
set -euo pipefail

cd "$(dirname "$0")/../../.."

# Lit une variable du .env (dernière occurrence ; guillemets simples/doubles retirés).
env_value() {
    grep -E "^$1=" .env 2>/dev/null | tail -n 1 | cut -d= -f2- \
        | sed -e "s/^'//" -e "s/'$//" -e 's/^"//' -e 's/"$//'
}

data_path=$(env_value DATA_PATH)
host=$(env_value DUCKLAKE_PG_HOST)
port=$(env_value DUCKLAKE_PG_PORT)
port=${port:-15432}

# Mode fichier (DATA_PATH) ou catalogue non local : rien à ouvrir.
if [[ -n $data_path ]] || ! [[ $host =~ ^(localhost|127\.0\.0\.1|::1)$ ]]; then
    exec "$@"
fi

# Port déjà ouvert (tunnel existant) : on l'utilise tel quel.
if nc -z "$host" "$port" 2>/dev/null; then
    exec "$@"
fi

# kubectl port-forward s'arrête seul (pod redémarré, connexion coupée) : le relancer.
(
    parent=$$  # dans un sous-shell, $$ reste le PID du script parent
    child=
    trap '[[ -n $child ]] && kill "$child" 2>/dev/null; exit 0' TERM INT HUP
    # S'arrête aussi si le script parent a disparu (SIGKILL : son trap EXIT n'a pas tourné).
    while kill -0 "$parent" 2>/dev/null; do
        kubectl port-forward "svc/base-rw" "$port:5432" >/dev/null 2>&1 &
        child=$!
        wait "$child" || true
        sleep 1
    done
) &
tunnel_pid=$!
trap 'kill "$tunnel_pid" 2>/dev/null || true' EXIT

# Attendre que le tunnel réponde (5 s max) avant de lancer la commande.
for _ in $(seq 1 25); do
    nc -z "$host" "$port" 2>/dev/null && break
    sleep 0.2
done

"$@"
