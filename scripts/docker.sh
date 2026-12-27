#!/bin/sh
# Creates or updates the Docker container of the studio.
set -eu
cd "$(dirname "$0")/.."

command="${1:-create}"
case "$command" in
  create) ;;
  update) git pull --ff-only ;;
  *) echo "Usage: $0 [create|update]" >&2; exit 2 ;;
esac

# Like the studio itself: a data folder with the old name stays in use.
if [ -z "${CLIPWEAVER_DATA_DIR:-}" ] && ! grep -qs '^ *CLIPWEAVER_DATA_DIR=.' .env \
  && [ -d "$HOME/.musvidgen" ] && [ ! -e "$HOME/.clipweaver" ]; then
  export CLIPWEAVER_DATA_DIR="$HOME/.musvidgen"
fi

# Files in the data folder belong to you, not to root. Docker would create the folder as root.
# Docker on Windows needs no user, and docker.ps1 sets none either.
case "$(uname -s)" in
  Linux | Darwin) export CLIPWEAVER_USER="$(id -u):$(id -g)" ;;
esac
# Docker cannot publish on ::1 without IPv6, and nobody else can listen there then.
if [ "$(uname -s)" = Linux ] && ! grep -qs '^0\{31\}1 ' /proc/net/if_inet6; then
  export CLIPWEAVER_LOOPBACK6=127.0.0.2
fi
config=$(docker compose config --format json)
data_dir=$(printf '%s\n' "$config" | sed -n 's/^ *"source": "\(.*\)",*$/\1/p')
mkdir -p "$data_dir"

if [ "$command" = update ]; then
  docker compose build --pull
else
  docker compose build
fi
docker compose up -d --wait --wait-timeout 60
port=$(printf '%s\n' "$config" | sed -n 's/^ *"CLIPWEAVER_PORT": "\(.*\)",*$/\1/p')
echo "Studio: http://clipweaver.localhost:$port/?token=$(cat "$data_dir/studio-token")"
echo "Data: $data_dir"
