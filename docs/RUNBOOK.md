# Local runbook

## First launch

```bash
./scripts/init_local.sh
# Confirm exact host CPU and generated LOCAL_UID / LOCAL_GID in .env
lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core'
ollama pull qwen3.5:4b
./scripts/pull_models.sh
./scripts/download_piper_voice.sh
docker compose up -d --build
docker compose ps
```

## Troubleshooting

### API cannot reach Ollama

```bash
curl http://127.0.0.1:11434/api/tags
./scripts/configure_ollama_docker_access.sh
```

Review and apply the systemd override shown by the helper. Restrict port 11434 to Docker bridge traffic.

### Model is missing

```bash
ollama list
ollama pull qwen3.5:4b
```

Check `.env` values `OLLAMA_TEXT_MODEL` and `OLLAMA_VISION_MODEL`. Both default to `qwen3.5:4b`.

### Search fails

```bash
docker compose logs -f searxng
curl 'http://127.0.0.1:8088/search?q=LangChain+tool+calling&format=json'
```

If upstream search is blocked, pass official documentation URLs in `reference_urls` to `POST /api/v1/series`.

### Inspect one episode

```bash
# Uses API_HOST_PORT from .env (default 8000)
curl -H "Authorization: Bearer $API_BEARER_TOKEN" \
  "http://127.0.0.1:${API_HOST_PORT:-8000}/api/v1/episodes/<EPISODE_UUID>"
```

### Logs and workflow UI

```bash
docker compose logs -f api worker temporal
docker compose restart worker
```

Open Temporal UI at `http://127.0.0.1:8233`.

### Backup

Stop app/worker or use a consistent PostgreSQL backup. Preserve `postgres_data`, `temporal_data`, `workspace/`, `data/` and `secrets/` separately. Never commit OAuth files or `.env` to source control.

### Destructive reset

```bash
docker compose down -v
```

This deletes PostgreSQL and Temporal volumes. Use only when intentionally removing local workflow/database history. It does not delete the bind-mounted workspace/data/secrets folders.
