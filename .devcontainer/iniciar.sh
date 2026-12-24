#!/usr/bin/env bash
# Sobe o sistema. O Docker do Codespaces pode levar alguns segundos para ficar pronto.
set -euo pipefail
cd "$(dirname "$0")/.."
for _ in $(seq 60); do
  docker info > /dev/null 2>&1 && break
  sleep 1
done
docker compose up -d --build
