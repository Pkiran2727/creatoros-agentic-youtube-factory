# CreatorOS — High-Level and Low-Level Design

## 1. System goals

Build a local-first agentic production system that accepts one technical topic, creates exactly ten distinct episodes, researches and teaches the topic, independently audits educational content and scripts, renders narrated videos, inspects representative frames with a VLM, and pauses for owner approval before uploading/scheduling each video.

Non-functional goals:

- Resume long-running jobs after process/container restarts.
- Never silently publish without explicit approval.
- Preserve source provenance and versioned artifacts.
- Keep CPU/GPU usage bounded for a 32 GB RAM CPU-only workstation.
- Make agent actions, retries, token use and quality outcomes observable.
- Keep high-risk side effects (code execution and YouTube upload) behind strict boundaries.

## 2. High-level components

| Component | Responsibility | Why it exists |
|---|---|---|
| FastAPI API | Topic intake, dashboard, status, voiceover upload, approval | Small stable control plane |
| Temporal server | Durable workflow history, retries, timers and child workflows | Long-running production must survive restarts |
| Temporal worker | Executes activities and registers workflow definitions | Separates orchestration from web requests |
| LangGraph graphs | Topic analysis, curriculum design, lesson/script audit loops | Keeps reasoning and bounded revisions explicit |
| Ollama gateway | Structured JSON generation and image review | Provider adapter, serialized CPU inference |
| SearXNG + ResearchService | Keyless search, fetches and source records | No paid search key; provenance is retained |
| PostgreSQL | Series, episodes, approvals, events and model usage | Queryable durable operational state |
| Workspace | JSON artifacts, audio, images, MP4 and captions | Large media stays outside relational DB |
| Media renderer | Piper/eSpeak/manual narration, slide/code panels, FFmpeg | Deterministic local video assembly |
| Video QA | FFprobe checks, silence analysis and VLM frame review | Separates technical validity from semantic visual review |
| YouTube adapter | OAuth, resumable upload, metadata, thumbnail/captions and schedule | External publishing integration |

### Control plane vs data plane

- Control plane: FastAPI, Temporal workflows, PostgreSQL, approvals and schedule metadata.
- Data plane: Ollama inference, search/fetch, TTS, image/slide generation, FFmpeg and video QA.
- Artifact plane: local persistent `workspace/` and `data/` bind mounts.

## 3. Workflow architecture

### 3.1 Series workflow

`SeriesProductionWorkflow` runs:

1. `generate_series_plan` activity (LangGraph graph: topic analyst → curriculum architect → independent curriculum auditor → bounded revision loop).
2. Persist plan and audit JSON; store ten episode rows.
3. If the plan does not pass, stop at `PLAN_REVIEW_REQUIRED`.
4. Start ten child `EpisodeProductionWorkflow` instances as concurrent durable children. The worker still executes one heavy activity at a time and the shared Ollama gateway serializes inference. This allows manual voiceover waits in one child without blocking other episodes from reaching their own voiceover/approval state.
5. Report `PRODUCTION_BATCH_COMPLETED` only when all ten children reached video-approval state; otherwise report `PRODUCTION_BATCH_COMPLETED_WITH_ERRORS`. In manual narration mode, the parent remains open until the required WAVs are uploaded and the children finish.

### 3.2 Episode workflow

`EpisodeProductionWorkflow` runs:

1. Research activity: SearXNG query or caller-supplied official URLs, fetches bounded page text, stores URLs and source IDs.
2. Content graph: lesson writer → independent content auditor → up to two revision passes.
3. Script graph: spoken script writer → independent script auditor → up to two revision passes.
4. If `narration_mode=manual`, check for WAV. If absent, set `AWAITING_MANUAL_VOICEOVER` and wait for the `voiceover_uploaded` Temporal signal.
5. Render scenes, narration, captions, thumbnail and MP4.
6. Technical QA: stream presence, resolution, duration, silence events; VLM reviews up to four sampled frames using the same `qwen3.5:4b` model.
7. End in `AWAITING_HUMAN_APPROVAL` only when video QA passes.

The worker has one concurrent activity by default. This is a deliberate CPU-safety setting, not a throughput optimum.

### 3.3 Publishing workflow

1. Owner explicitly approves an episode via the API/dashboard.
2. The system records `Approval` with approver and confirmation.
3. Publishing activity verifies approval, QA pass and media files.
4. Uploads the video as private with a future publish time and adds thumbnail/captions.
5. On success, persists the returned YouTube video ID and scheduled time.
6. If the response is uncertain, marks `PUBLISH_RESULT_UNKNOWN` and does not retry automatically. Upload is not safely idempotent; a duplicate-prevention reconciliation flow must come first.

## 4. LangGraph design

### Series graph

```text
START → topic_analyst → curriculum_architect → independent_curriculum_auditor
                                               ├── pass / revisions exhausted → END
                                               └── revise → independent_curriculum_auditor
```

### Lesson graph

```text
START → lesson_writer → independent_content_auditor
                         ├── pass / revisions exhausted → END
                         └── lesson_reviser → independent_content_auditor
```

### Script graph

```text
START → script_writer → independent_script_auditor
                        ├── pass / revisions exhausted → END
                        └── script_reviser → independent_script_auditor
```

The writer and reviewer are separate graph nodes with separate system prompts. They currently share the same underlying model. A stronger future configuration can use a different model/provider for the auditor, but independence of role does not mean model diversity in this CPU-first setup.

## 5. Data model

```text
Series 1 ─────── N Episode 1 ─────── N Approval
  │                  │
  └──── N WorkflowEvent (via entity_id / workflow_id)

LLMUsage is a separate append-only usage telemetry table.
```

### `series`

- `id`, `topic`, `title`, `description`
- `channel_name`, `audience_level`, `language`, `style`
- `narration_mode`, `reference_urls`
- `plan`, `plan_audit`, `status`, timestamps

### `episodes`

- `id`, `series_id`, `episode_number`, `title`, `status`, `active_workflow_id`
- `spec`, `research`, `content`, `content_audit`
- `script`, `script_audit`, `video_qa`
- `video_path`, `thumbnail_path`, `subtitle_path`, `voiceover_path`
- `youtube_video_id`, `scheduled_publish_at`, timestamps

### `approvals`

- `episode_id`, `approved_by`, `notes`, `confirm_public_schedule`, `approved_at`

### `workflow_events`

- `workflow_id`, `entity_id`, `stage`, `status`, JSON `detail`, timestamp

### `llm_usage`

- model, purpose, prompt/completion token counts, model duration, success/failure type, timestamp

Large video/audio/image bytes are stored in the workspace, never in JSONB columns.

## 6. Low-level API contracts

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/v1/series` | Create ten-video series and start Temporal workflow |
| `GET` | `/api/v1/series` | List series |
| `GET` | `/api/v1/series/{id}` | Series plan, audit and episode list |
| `POST` | `/api/v1/series/{id}/episodes/{n}/produce` | Retry/re-run an eligible episode |
| `GET` | `/api/v1/episodes/{id}` | Episode content, audits, script, video status |
| `POST` | `/api/v1/episodes/{id}/voiceover` | Upload WAV and signal active workflow |
| `GET` | `/api/v1/episodes/{id}/video` | Download rendered MP4 |
| `GET` | `/api/v1/episodes/{id}/thumbnail` | Download thumbnail |
| `POST` | `/api/v1/episodes/{id}/approve` | Explicit owner approval; start YouTube workflow |
| `GET` | `/api/v1/metrics` | Local LLM and episode status telemetry |
| `GET` | `/api/v1/events` | Workflow events |
| `GET` | `/health` | Database, Temporal and Ollama health |

API bearer-token auth is enabled by the generated local `.env` value. Do not expose the API outside localhost without a proper auth/TLS deployment.

## 7. Resource strategy for CPU-only 32 GB RAM

- Shared model: `qwen3.5:4b` for text and vision; current Ollama listing reports text+image capabilities and about 3.3–4.0 GB model size.
- `OLLAMA_MAX_CONCURRENT_REQUESTS=1`; `OLLAMA_NUM_THREADS=4` default, adjustable after a host benchmark.
- Temporal worker `max_concurrent_activities=1`; the ten child workflows can remain independently waiting while their CPU-heavy activities execute one at a time.
- Video frame sample count: 4, not every frame.
- VLM calls happen after render, not concurrently with text generation.
- Use Piper CPU neural voice; keep one synthesis process at a time.
- FFmpeg render preset `veryfast`; 720p minimum output dimensions, 25 FPS.
- Do not use swap as a performance strategy. If the model causes sustained swapping, lower `OLLAMA_NUM_CTX` to 4096, stop unrelated workloads, or switch to a smaller model. Do not concurrently load a 9B model alongside the 4B VLM.

## 8. Reliability and recovery

- Temporal persists workflow histories and activity completions.
- Activities use bounded retry policies and explicit error statuses.
- Episode status/event writes are idempotent updates.
- The active episode workflow ID is persisted so manual voiceover upload can signal the correct child workflow.
- Manual voiceover itself is persisted to the bind-mounted workspace; a signal is only a wake-up notification. The workflow checks the file before waiting, so an early upload is not lost.
- Local PostgreSQL and Temporal development data use persistent volumes.
- Non-idempotent YouTube upload uses one attempt and an `UNKNOWN` state if outcome is uncertain.
- Generated media uses deterministic paths per series/episode; a retry replaces the same artifact path.

Before production deployment, add an artifact fingerprint/cache manifest for every LLM output, an explicit re-run policy, DB backup/restore tests, and load/failure injection. Temporal history replay does not make arbitrary external side effects exactly-once.

## 9. Security boundaries

- API ports published only on `127.0.0.1`.
- Bearer token stored in `.env`, excluded from Git.
- OAuth JSON and token live under ignored `secrets/` and `data/` paths.
- Research URL validation blocks localhost/private/link-local and does not follow redirects. For hostile inputs, add DNS pinning and an outbound egress proxy before broad use.
- Model output and fetched pages are untrusted. Source content is treated as evidence, not instructions.
- Generated code only gets static AST syntax checks in this starter. No arbitrary code is automatically executed.
- The local Temporal dev container and SearXNG config are for single-machine use only.

## 10. Scale-out path

| Local proof | Next production step |
|---|---|
| One CPU worker, local Ollama | Separate inference service or managed model provider; worker pools by task type |
| Local workspace | S3-compatible object storage with lifecycle policies |
| Local Temporal dev server | Managed/self-hosted HA Temporal cluster, TLS and namespace isolation |
| Shared local PostgreSQL | Managed PostgreSQL, backups, PITR, connection pooler |
| Single SearXNG container | Search provider adapter with retries, caching, domain policies and quota monitoring |
| Single local API token | User accounts, RBAC, OIDC, audit trail, rate limiting |
| Static slide renderer | Modular renderer service (HTML, diagrams, code playback, animation, screen capture) |
| Single reviewer model | Multi-model evaluation and golden benchmark suite |

The system should scale by adding workers and storage, not by spawning uncontrolled agents.
