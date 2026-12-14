#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
# Read only the two model settings. Do not `source .env`: APP_NAME contains spaces.
TEXT_MODEL_FROM_FILE="$(sed -n 's/^OLLAMA_TEXT_MODEL=//p' .env 2>/dev/null | tail -n 1)"
VISION_MODEL_FROM_FILE="$(sed -n 's/^OLLAMA_VISION_MODEL=//p' .env 2>/dev/null | tail -n 1)"
TEXT_MODEL="${OLLAMA_TEXT_MODEL:-${TEXT_MODEL_FROM_FILE:-qwen3.5:4b}}"
VISION_MODEL="${OLLAMA_VISION_MODEL:-${VISION_MODEL_FROM_FILE:-qwen3.5:4b}}"

if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama CLI not found. Install Ollama for Linux first: https://ollama.com/download"
  exit 1
fi

if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Ollama server is not reachable at http://127.0.0.1:11434. Start it with: ollama serve"
  exit 1
fi

echo "Pulling the shared multimodal text + vision model: ${TEXT_MODEL}"
ollama pull "${TEXT_MODEL}"
if [[ "${VISION_MODEL}" != "${TEXT_MODEL}" ]]; then
  echo "Pulling separate vision model: ${VISION_MODEL}"
  ollama pull "${VISION_MODEL}"
fi

echo "Installed models:"
ollama list
