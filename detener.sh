#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

docker compose down
echo "estudIA está detenida. Los datos se conservaron en el volumen Docker 'estudia-data'."
