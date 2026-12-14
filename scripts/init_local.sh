#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
  cp .env.example .env
  DB_PASSWORD="$(openssl rand -hex 24)"
  API_TOKEN="$(openssl rand -hex 32)"
  LOCAL_UID="$(id -u)"
  LOCAL_GID="$(id -g)"
  python -c 'from pathlib import Path; import sys; p=Path(".env"); s=p.read_text(); s=s.replace("CHANGE_ME_DB_PASSWORD", sys.argv[1]).replace("CHANGE_ME_WITH_A_LONG_RANDOM_TOKEN", sys.argv[2]).replace("LOCAL_UID=1000", f"LOCAL_UID={sys.argv[3]}").replace("LOCAL_GID=1000", f"LOCAL_GID={sys.argv[4]}"); p.write_text(s); p.chmod(0o600)' "$DB_PASSWORD" "$API_TOKEN" "$LOCAL_UID" "$LOCAL_GID"
  echo "Created .env with generated local credentials (values were not printed)."
else
  echo ".env already exists; leaving it unchanged."
fi
# Materialize a local SearXNG config from the tracked example, then rotate its secret.
if [[ ! -f searxng/settings.yml ]]; then
  cp searxng/settings.example.yml searxng/settings.yml
fi
if grep -q 'CHANGE_ME_SEARXNG_SECRET_KEY' searxng/settings.yml; then
  SEARXNG_SECRET="$(openssl rand -hex 32)"
  python -c 'from pathlib import Path; import sys; p=Path("searxng/settings.yml"); p.write_text(p.read_text().replace("CHANGE_ME_SEARXNG_SECRET_KEY", sys.argv[1]))' "$SEARXNG_SECRET"
fi
mkdir -p workspace data/credentials data/voices secrets
chmod 700 secrets data/credentials
chmod 755 workspace data data/voices
chmod 600 .env

echo
echo "Next steps:"
echo "  1) Review .env (especially Ollama model and publishing schedule)."
echo "     The generated LOCAL_UID/LOCAL_GID let containers write bind-mounted files as your Linux user."
echo "  2) Install Docker Engine + Compose plugin and install Ollama on the Ubuntu host."
echo "  3) Run: ollama pull qwen3.5:4b"
echo "  4) Run: ./scripts/configure_ollama_docker_access.sh (review output before applying)."
echo "  5) Run: docker compose up -d --build"
echo "  6) Open: http://127.0.0.1:8000"
