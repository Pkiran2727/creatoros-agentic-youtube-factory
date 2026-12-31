# YouTube AI Content Factory (CreatorOS)

A local-first, durable multi-agent system that turns one topic into a ten-episode technical-video series. The starter implementation includes a LangGraph reasoning layer, Temporal durable workflows, Ollama text + vision, keyless SearXNG research, lesson/script auditing, local narration, slide-based video rendering, sampled-frame VLM QA, human approval, and gated YouTube scheduling.

> **Project status:** runnable local-first starter. CI covers linting, type checking, tests, dependency/secret scans, migrations and a Docker vulnerability scan; the local stack has also been started and health-checked in the development environment. A fresh clone still needs its own Docker and Ollama setup, model download and configuration. YouTube OAuth and production-scale operation need separate setup and validation. See `docs/KNOWN_LIMITATIONS.md` before treating it as production-ready.

## Hardware profile used for defaults

- Ubuntu/Linux host.
- Intel 11th-generation CPU (the exact i5/i7/i9 SKU was not provided; run `lscpu` to confirm).
- 32 GB physical RAM; 32 GB swap.
- No dedicated GPU.
- One shared multimodal Ollama model for text and sampled-frame vision: `qwen3.5:4b`.

The Qwen 3.5 Ollama model family supports text, image input and tools; the `4b` tag is listed at approximately 3.3–4.0 GB. The model is therefore a reasonable CPU-first starting point, not a guarantee of fast inference. Keep concurrency at one and begin with a modest context window. Swap is disk-backed memory, not additional RAM; heavy swapping will make inference very slow. Sources: [Ollama Qwen 3.5 model page](https://registry.ollama.com/library/qwen3.5).

## Architecture

- **FastAPI**: dashboard, authenticated API, status and approval endpoints.
- **Temporal**: durable long-running workflows, activity retries, child workflows, workflow recovery and scheduling. API workflow requests are committed to a PostgreSQL outbox before dispatch, so a Temporal restart does not lose accepted work.
- **LangGraph**: topic analysis, ten-episode curriculum design, independent curriculum audit, lesson writer/auditor/reviser and script writer/auditor/reviser.
- **Ollama**: one shared `qwen3.5:4b` model for text and visual sampled-frame review; calls are serialized. Set `OLLAMA_AUDIT_MODEL` to a different installed model to separate the configured writer and audit model.
- **SearXNG**: self-hosted meta-search; no separate paid search API key is required. Upstream engines can rate-limit or change, so supply official reference URLs if search is unavailable.
- **PostgreSQL + Alembic**: persistent workflow/business state and schema migrations.
- **Local workspace**: source packs, generated lesson/script JSON, voiceovers, rendered MP4s, thumbnails, captions and audit reports.
- **FFmpeg + Pillow + Piper**: local slide-based video rendering and CPU neural TTS. eSpeak NG is an emergency fallback.
- **YouTube Data API v3**: OAuth upload, private scheduled publishing, thumbnail and caption upload. Public scheduling requires an explicit owner approval in the dashboard.

Temporal owns *durable execution*. LangGraph owns *reasoning and bounded agent revision loops*. Do not treat either as a substitute for the other.

## What the first renderer produces

The initial renderer creates narrated 16:9 technical lesson videos from generated scenes, branded slides, optional code panels, subtitles and a thumbnail. It can use a manually recorded WAV or local Piper voice. It does **not yet** create rich motion graphics, live IDE screen recordings, automatic diagrams from arbitrary source code, or scene-level lip-synced avatars. Those are deliberate later production adapters; the current output is an inspectable and auditable baseline, not a claim of broadcast-quality generative video.

### Short output preview

This 18-second excerpt comes from a locally generated Model Context Protocol lesson. It shows the current slide renderer and Piper narration. Click the preview image to open the MP4.

[![CreatorOS generated video preview](docs/assets/creatoros-output-preview.png)](docs/assets/creatoros-output-preview.mp4)

The sample illustrates the current baseline output; it is not a claim of production-ready video quality.

## 1. Host setup (Ubuntu)

Install on the host:

1. Docker Engine and the Docker Compose plugin.
2. Ollama for Linux.
3. FFmpeg is installed inside the application image; you do not need a host FFmpeg for the normal pipeline.

Clone/copy this repository to a local directory and run:

```bash
./scripts/init_local.sh
```

This creates `.env` with random local database/API credentials, materializes a local SearXNG config from the tracked example with a unique instance secret, records your Linux UID/GID for safe bind-mount writes, and applies restrictive file permissions. It does not print the generated secrets. `.env` and the generated `searxng/settings.yml` are git-ignored; only the placeholder example is tracked.

Pull the shared multimodal model on the host:

```bash
ollama pull qwen3.5:4b
ollama list
```

The project uses the same model for text generation and sampled-frame vision to avoid holding two models in RAM. The API calls `OLLAMA_BASE_URL` from the containers. On Linux, `host.docker.internal` is not always present by default; Compose adds the Docker `host-gateway` mapping. Ollama must listen on an interface reachable from the Docker bridge.

Inspect the proposed host binding before applying it:

```bash
./scripts/configure_ollama_docker_access.sh
```

The script **prints** the Docker bridge address and the systemd override to apply; it does not change your system. Configure Ollama to listen on the bridge interface, then restrict port `11434` to the local Docker bridge with your firewall. Do not expose Ollama to the public internet or an untrusted LAN. See [Ollama Linux server configuration](https://github.com/ollama/ollama/blob/main/docs/faq.mdx).

## 2. Neural TTS and your own voice

The Docker image includes `piper-tts` and `espeak-ng`. The default AI narration is local Piper, using an English voice model that you download separately. The helper downloads the voice into the persistent host `data/voices/` directory using the documented Piper Python downloader.

```bash
./scripts/download_piper_voice.sh
```

The default voice name is `en_US-lessac-medium`. Review the voice model card and its license before using it in monetized videos. Piper requires both `.onnx` and `.onnx.json` files. Reference: [Piper installation and voice files](https://github.com/Sebidev/piper-tts).

Narration modes when creating a series:

- `auto`: prefer an uploaded episode WAV if present; otherwise use `VOICE_MODE` from `.env` (default `piper`).
- `manual`: pause after the script is approved and wait for your WAV upload; the active Temporal episode workflow is signalled to resume.
- `piper`: use local neural TTS.
- `espeak`: use the basic offline fallback voice (useful for smoke tests, not preferred for final channel production).

Record a narration file as WAV. The API accepts up to 150 MB. When using manual mode, fetch the episode JSON from `GET /api/v1/episodes/{episode_id}` to read its approved script, record the narration, then upload the WAV from the dashboard. The initial subtitle timing for a single full-length manual recording is estimated proportionally by scene word count; inspect and correct subtitles before publishing.

## 3. Start the stack

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f --tail=150 api worker temporal searxng
```

Open the local dashboard (default `API_HOST_PORT=8000`; override `API_HOST_PORT` in `.env` if port 8000 is already in use):

```text
http://127.0.0.1:8000
```

Paste the locally generated `API_BEARER_TOKEN` from `.env` into the dashboard. The dashboard/API, Temporal UI/API and SearXNG UI are bound to localhost only. Do not change these bindings until you have added real authentication, TLS and network policy.

The API rejects an empty or example-placeholder bearer token. `API_APPROVER_ID` sets the one local operator identity recorded for plan and publishing approvals; this single-token mode is not multi-user authentication. Expensive actions use configurable token/IP limits, and workflow starts return `QUEUED` while the durable outbox dispatches them to Temporal. If thumbnail/caption processing fails after the video upload, use **Resume failed YouTube post-processing** to retry those steps without uploading another video.

Health and metrics:

- `GET /health`
- `GET /api/v1/metrics`
- `GET /api/v1/events`
- Temporal UI: `http://127.0.0.1:8233`
- Local SearXNG: `http://127.0.0.1:8088`

## 4. Create the first series

In the dashboard:

- Topic: `LangChain Tool Calling`
- Videos: fixed at 10
- Channel: `ItsPrasanna`
- Audience: `Beginner to intermediate developers`
- Language: `English`
- Narration mode: choose `auto` for Piper or `manual` for your voice.

If a series finishes with `PLAN_REVIEW_REQUIRED`, inspect its plan and audit through `GET /api/v1/series/{series_id}`, then use **Approve plan after human review** before starting an episode. That action records an explicit owner review; it does not convert an LLM audit into a passing result.

The system generates and audits a ten-episode plan, then starts ten durable child workflows. The Temporal worker and shared Ollama gateway serialize heavy inference/render activities (one at a time by default), while the child workflows remain independently resumable. In manual narration mode, all ten episodes can reach their own voiceover wait without Episode 1 blocking the rest. A child workflow may return a status such as `RESEARCH_BLOCKED`, `CONTENT_REVIEW_REQUIRED`, `SCRIPT_REVIEW_REQUIRED`, `VIDEO_QA_FAILED`, or `AWAITING_HUMAN_APPROVAL`. Failed episodes do not silently pass; inspect the episode object, source pack and audit JSON before retrying.

If SearXNG is unavailable, pass trusted official docs as `reference_urls` when calling `POST /api/v1/series`. The service retains source IDs and URLs and fails closed instead of inventing references. SearXNG is keyless, but depends on upstream search engines and is not guaranteed to be available at all times.

## 5. Review and approve an episode

For each episode:

1. Inspect the generated lesson, source list, content audit, script and script audit.
2. Download the rendered MP4 and thumbnail; inspect the actual video.
3. Check `video_qa` and sampled-frame review.
4. Enter the episode UUID in the dashboard.
5. Click **Approve and schedule publicly** only after you have reviewed it.

No public upload is initiated until this explicit approval. The uploader initially creates a private video with a future `publishAt` time. Default schedule is Tuesday and Friday at 18:00 Asia/Kolkata; change `PUBLISH_DAYS` and `PUBLISH_TIME` in `.env` if needed.

YouTube upload is a non-idempotent external side effect. If the network fails after YouTube accepted an upload but before the API response reaches this system, the episode is marked `PUBLISH_RESULT_UNKNOWN`; the workflow deliberately does not retry automatically. Reconcile the video in YouTube Studio (the description contains a `CreatorFactoryEpisodeId` marker) before deciding whether to retry. This avoids creating duplicates.

## 6. YouTube OAuth setup (only when ready to publish)

1. Create a Google Cloud project and enable YouTube Data API v3.
2. Configure an OAuth consent screen and create OAuth client credentials of type **Desktop app**.
3. Download the client JSON and place it at `secrets/youtube_client_secret.json`.
4. Start the stack and run:

```bash
docker compose exec api python scripts/youtube_auth.py
```

5. Open the URL printed in the terminal in your host browser and complete consent. The refresh token is saved at `data/credentials/youtube_token.json` with restricted file permissions.

The upload helper uses YouTube OAuth scopes and the official Data API. Check current API quota and channel/API eligibility before relying on automated publishing. Reference: [YouTube Data API videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert).

## 7. Useful commands

```bash
# pull/update the configured Ollama models on the host
./scripts/pull_models.sh

# health and resource inspection
./scripts/check_host.sh

docker compose ps
docker compose logs -f worker

# tests inside a local Python environment with dev dependencies installed
pytest -q

# stop services (persistent volumes are retained)
docker compose down

# stop services and delete the local database / Temporal state volumes (DESTRUCTIVE)
docker compose down -v
```

## 8. Security defaults

- `.env`, YouTube client secrets and OAuth tokens are excluded from Git.
- API uses a bearer token; Compose only binds app ports to `127.0.0.1`.
- YouTube credentials are mounted read-only; token storage is on the local `data/` bind mount.
- Research fetches only HTTP(S), rejects local/private IP destinations and does not follow redirects.
- LLM-generated code is syntax-checked but **not automatically executed** in this starter; generated code must not be run on the host. A dedicated isolated code-runner is a required hardening step before enabling arbitrary code execution.
- The initializer generates a unique local SearXNG secret. The supplied SearXNG instance is still a single-machine development service; do not expose it publicly.
- Do not put credentials in topic prompts, agent memory, source documents or generated scripts.

## 9. Current limitations and next engineering milestones

See `docs/KNOWN_LIMITATIONS.md`. Before calling this production-ready for a public-facing multi-user product, implement:

1. A dedicated sandbox service for executing generated code (network disabled, non-root, CPU/memory/process limits, read-only filesystem, short timeout).
2. Rich visual production: controlled diagrams, code playback or screen-capture, motion graphics and frame-by-frame subtitle alignment.
3. Alembic revision discipline, backups/restore tests and Temporal production deployment (the supplied Temporal `start-dev` container is for local development only).
4. Role-based auth, CSRF protection if cookie auth is introduced, secret manager, audit log retention policy, and API rate limits.
5. End-to-end tests on the actual Ubuntu machine with Ollama model latency / memory benchmarks.
6. Golden-set agent evaluations and failure-injection tests before enabling unattended batch production.

This repository is a serious portfolio foundation; a local starter Compose stack is not equivalent to a production SaaS deployment or a hiring/salary guarantee.
