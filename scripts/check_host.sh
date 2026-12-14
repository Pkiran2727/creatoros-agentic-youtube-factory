#!/usr/bin/env bash
set -euo pipefail

echo "== OS =="
. /etc/os-release || true
printf '%s %s\n' "${PRETTY_NAME:-Linux}" "$(uname -r)"
echo "== CPU =="
lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core|Socket|Architecture' | head -n 12 || true
echo "== Memory =="
free -h
echo "== Docker =="
docker --version
docker compose version
echo "== Ollama =="
ollama --version
curl -fsS http://127.0.0.1:11434/api/tags | python -m json.tool | head -n 60 || true
