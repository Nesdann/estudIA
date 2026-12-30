#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if ! docker compose ps --status running --services | grep -qx app; then
  echo "La app tiene que estar ejecutándose para crear un respaldo. Primero: bash iniciar.sh" >&2
  exit 1
fi

BACKUP_DIR="$ROOT_DIR/respaldo"
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/estudia-$(date +%Y%m%d-%H%M%S).tar.gz"

docker compose exec -T app tar -czf - -C /data . > "$BACKUP_FILE"
echo "Respaldo creado: $BACKUP_FILE"
