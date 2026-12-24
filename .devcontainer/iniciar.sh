#!/usr/bin/env bash
# Sobe o sistema depois que o Docker do ambiente estiver pronto.
set -euo pipefail
cd "$(dirname "$0")/.."

esperar_docker() {
  for _ in $(seq 30); do
    docker info > /dev/null 2>&1 && return 0
    sleep 1
  done
  return 1
}

# O instalador do Docker escolhe o iptables antigo, que kernels novos não têm.
if ! sudo iptables -t nat -L -n > /dev/null 2>&1; then
  sudo update-alternatives --set iptables /usr/sbin/iptables-nft
  sudo update-alternatives --set ip6tables /usr/sbin/ip6tables-nft
fi

if ! esperar_docker; then
  # O ambiente já esgotou as próprias tentativas. Tenta mais uma vez.
  /usr/local/share/docker-init.sh true || true
  if ! esperar_docker; then
    echo "O Docker não iniciou. Últimas linhas do log:" >&2
    tail -n 40 /tmp/dockerd.log >&2 || true
    exit 1
  fi
fi

docker compose up -d --build
