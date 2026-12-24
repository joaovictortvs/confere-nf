#!/usr/bin/env bash
# Cria o .env com um segredo aleatório, sem alterar um .env que já exista.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  sed "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" .env.example > .env
fi
