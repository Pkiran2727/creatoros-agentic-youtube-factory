#!/usr/bin/env bash
set -euo pipefail

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker is required before configuring host access." >&2
  exit 1
fi
if ! systemctl is-active --quiet ollama; then
  echo "Ollama system service is not active. Start it first: sudo systemctl enable --now ollama" >&2
  exit 1
fi
GATEWAY="$(docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || true)"
if [[ -z "$GATEWAY" ]]; then
  echo "Could not determine the default Docker bridge gateway." >&2
  exit 1
fi
cat <<EOF2
Docker bridge gateway: ${GATEWAY}

To let Compose containers reach host Ollama, configure Ollama to listen on this bridge interface:

  sudo systemctl edit ollama

Add:
  [Service]
  Environment=OLLAMA_HOST=${GATEWAY}:11434

Then run:
  sudo systemctl daemon-reload
  sudo systemctl restart ollama
  curl http://${GATEWAY}:11434/api/tags

Security: do not expose TCP/11434 to the public internet or untrusted LANs. Keep the Ollama port
restricted to the local Docker bridge using your host firewall. The app uses the same bridge gateway
through host.docker.internal. If your Docker gateway changes, update the systemd override and restart.
EOF2
