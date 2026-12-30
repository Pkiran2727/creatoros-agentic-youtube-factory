# Audit Remediation Tracker

Tracks all repository audit findings (`F-01` through `F-18`) from [CREATOROS_PRODUCT_ENGINEERING_EXECUTION_PLAN.md](CREATOROS_PRODUCT_ENGINEERING_EXECUTION_PLAN.md) against current `HEAD`.
Findings may only be marked `RESOLVED` when verified by tests or reproducible command/CI evidence.

| ID | Area | Code Reference | Target Phase | Status | Evidence / Notes |
|---|---|---|---|---|---|
| F-01 | Auth dependency fail-closed | `app/main.py` (`authorize`) | Phase 1 | `RESOLVED` | Empty and example-placeholder tokens now return 503; bearer scheme/token tests pass. This does not add multi-user identity. |
| F-02 | Explicit approval default | `app/schemas.py` (`ApprovalRequest`), `app/main.py` | Phase 1 | `PARTIAL` | Public-schedule confirmation is required and `approved_by` must match configured `API_APPROVER_ID`; the shared bearer token still represents one local operator rather than verified multi-user identity. |
| F-03 | Streaming WAV upload | `app/main.py` (`upload_voiceover`) | Phase 1 | `PARTIAL` | Reads bounded 1 MiB chunks, enforces 150 MiB total, validates WAV structure/duration/channels, and atomically renames. Route-level upload tests remain to be added. |
| F-04 | Atomic publish claim | `app/main.py`, `app/services/youtube.py`, `app/models.py` | Phase 1 | `PARTIAL` | Workflow starts use a transactional outbox and stable publish ID; episode row locks and PostgreSQL advisory locking serialize slot allocation. Failed thumbnail/caption/schedule work resumes against the stored video ID. Live Temporal/YouTube failure-injection tests remain. |
| F-05 | Rate limiting & admission control | `app/main.py`, `app/config.py` | Phase 7 | `PARTIAL` | Configurable token/IP per-process limits protect expensive API actions, and `WORKFLOW_OUTBOX_MAX_PENDING` caps queued starts under a PostgreSQL advisory lock. Rate windows are not shared across replicas. |
| F-06 | Research SSRF / DNS pinning | `app/services/research.py` | Phase 3 | `PARTIAL` | Research requests connect directly to a validated public IP while retaining TLS hostname checks; tests cover private DNS answers. Socket/TLS integration tests remain. |
| F-07 | API host-port consistency | `compose.yaml`, `.env.example`, `README.md`, `docs/RUNBOOK.md` | Phase 0 | `RESOLVED` | Standardized on `API_HOST_PORT` (default `8000`) across `compose.yaml`, `.env.example`, `README.md`, and `docs/RUNBOOK.md`. |
| F-08 | Visual renderer strategy | `app/media/renderer.py` | Phase 5 | `PARTIAL` | Code panels remain; `comparison` now renders two cards and `diagram` renders connected nodes. These are still static slide layouts, not a full visual strategy system. |
| F-09 | Hard-coded thumbnail branding | `app/media/renderer.py` | Phase 5 | `PARTIAL` | Scene and thumbnail labels now use the configured channel name; visual snapshot/layout regression tests remain. |
| F-10 | Specialist coding & isolated sandbox | `app/agents/code_audit.py` | Phase 5 | `OPEN` | Currently AST syntax checks only; no isolated execution sandbox. |
| F-11 | Upstream Vision Strategist | `app/media/qa.py` | Phase 5 | `OPEN` | VLM currently used for post-render frame QA only. |
| F-12 | Explicit Alembic migrations | `migrations/versions/0001_initial.py` | Phase 2 | `OPEN` | Initial migration uses `Base.metadata.create_all()`. |
| F-13 | Continuous Integration (CI) | `.github/workflows/ci.yml` | Phase 0 | `RESOLVED` | All 4 CI jobs (`Lint, Typecheck & Test`, `Docker Build & Trivy Scan`, `Alembic Migration Smoke Test`, `Dependency & Secret Scan`) passed in [run 49224287821](https://github.com/Pkiran2727/creatoros-agentic-youtube-factory/actions/runs/49224287821). |
| F-14 | Production Temporal profile | `compose.yaml` | Phase 8 | `OPEN` | Local Compose uses `temporal server start-dev`. |
| F-15 | Professional CreatorOS UI | `app/templates/index.html` | Phase 10 | `OPEN` | Single HTML control panel; React + TS dashboard scheduled for Phase 10. |
| F-16 | Multi-user identity & RBAC | `app/main.py`, `app/models.py` | Phase 7 | `OPEN` | Local single bearer-token mode only; no RBAC or tenant isolation. |
| F-17 | Artifact storage abstraction | `app/media/renderer.py` | Phase 6 | `OPEN` | Local workspace paths only; `ArtifactStore` interface scheduled for Phase 6. |
| F-18 | Agent evaluation & golden datasets | `app/agents/graphs.py`, `app/config.py` | Phase 9 | `PARTIAL` | `OLLAMA_AUDIT_MODEL` can route audit calls to a separate model; no golden dataset or evaluator harness exists. |

## Open Governance Note

- `LICENSE`: Intentionally omitted in Phase 0 until the repository owner selects the intended open-source license.

## Mypy Phased Typing Baseline

`mypy app` currently enforces type checking on 20 of 26 source modules. The following 6 legacy modules have `ignore_errors = true` in `pyproject.toml` and will be typed in Phases 1–2 (complete type coverage is **not** claimed while these exclusions remain):

1. `app.activities.tasks`
2. `app.main`
3. `app.media.renderer`
4. `app.services.youtube`
5. `app.worker`
6. `app.workflows.definitions`

## Test Coverage Progressive Strategy

- **Prior baseline:** `15%` total statement coverage (8 unit tests covering schemas, code AST audit, research SSRF basics, and publish scheduling). This branch adds security and pinned-DNS unit tests; coverage has not been recalculated.
- **Phases 1–2:** Add unit and integration tests for auth, streaming uploads, atomic publish claims, outbox dispatch, and Temporal workflow replay.
- **Phase 3:** Add SSRF/DNS-pinning, redirect, and prompt-injection tests.
- **Phases 4–6:** Add specialist agent contract, SVG/HTML sanitization, and `ProductionManifest` handoff tests.
