#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "No encuentro Docker. Instalá Docker Engine y el complemento Docker Compose y volvé a ejecutar este lanzador." >&2
  echo "Guía oficial: https://docs.docker.com/engine/install/ubuntu/" >&2
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "No encuentro Docker Compose v2 (el comando 'docker compose'). Instalá el complemento docker-compose-plugin." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker está instalado pero no puedo acceder al servicio. Iniciá Docker y verificá los permisos de tu usuario." >&2
  echo "En Ubuntu, puede ser necesario cerrar sesión y volver a entrar después de agregar tu usuario al grupo docker." >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Creé .env desde .env.example. La clave de Gemini es opcional; también podés configurarla desde Ajustes."
fi

echo "Construyendo y arrancando estudIA..."
docker compose up -d --build
APP_ADDRESS="$(docker compose port app 8000)"

echo
echo "estudIA se está iniciando. Abrí: http://${APP_ADDRESS}/ui"
echo "Estado: docker compose ps"
echo "Para detenerla sin borrar tus datos: bash detener.sh"
