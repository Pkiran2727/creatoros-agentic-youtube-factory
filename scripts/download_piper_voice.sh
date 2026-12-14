#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/voices

# Use the same host UID/GID as the API/worker containers so the resulting
# model files remain readable by the non-root application process.
docker compose build api
docker compose run --rm --no-deps --entrypoint sh api -c \
  'cd /data/voices && python -m piper.download_voices en_US-lessac-medium'

chmod 755 data/voices
find data/voices -maxdepth 1 -type f -name 'en_US-lessac-medium*' -exec chmod 644 {} \;
echo "Piper voice files installed in ./data/voices. Review the model card/license before monetized use."
