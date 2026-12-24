#!/usr/bin/env bash
# Sobe o sistema depois que o Docker do ambiente estiver pronto.
set -euo pipefail
cd "$(dirname "$0")/.."
for _ in $(seq 60); do
  docker info > /dev/null 2>&1 && break
  sleep 1
done
if ! docker info > /dev/null 2>&1; then
  echo "O Docker não iniciou. Últimas linhas do log:" >&2
  tail -n 40 /tmp/dockerd.log >&2 || true
  exit 1
fi
docker compose up -d --build
