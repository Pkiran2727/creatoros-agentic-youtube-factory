# Audit Remediation Tracker

Tracks all repository audit findings (`F-01` through `F-18`) from [CREATOROS_PRODUCT_ENGINEERING_EXECUTION_PLAN.md](CREATOROS_PRODUCT_ENGINEERING_EXECUTION_PLAN.md) against current `HEAD`.
Findings may only be marked `RESOLVED` when verified by tests or reproducible command/CI evidence.

| ID | Area | Code Reference | Target Phase | Status | Evidence / Notes |
|---|---|---|---|---|---|
| F-01 | Auth dependency fail-closed | `app/main.py` (`authorize`) | Phase 1 | `OPEN` | Empty `API_BEARER_TOKEN` currently skips auth. |
| F-02 | Explicit approval default | `app/schemas.py` (`ApprovalRequest`) | Phase 1 | `OPEN` | `confirm_public_schedule` currently defaults to `True`; `approved_by` is free-form. |
| F-03 | Streaming WAV upload | `app/main.py` (`upload_voiceover`) | Phase 1 | `OPEN` | Reads full upload into memory before checking size. |
| F-04 | Atomic publish claim | `app/main.py`, `app/services/youtube.py` | Phase 1 | `OPEN` | No atomic publish-attempt table/claim or deterministic workflow ID for publish. |
| F-05 | Rate limiting & admission control | `app/main.py` | Phase 7 | `OPEN` | No per-principal rate limits or queue depth caps. |
| F-06 | Research SSRF / DNS pinning | `app/services/research.py` | Phase 3 | `OPEN` | DNS check occurs before HTTPX connection resolution. |
| F-07 | API host-port consistency | `compose.yaml`, `.env.example`, `README.md`, `docs/RUNBOOK.md` | Phase 0 | `RESOLVED` | Standardized on `API_HOST_PORT` (default `8000`) across `compose.yaml`, `.env.example`, `README.md`, and `docs/RUNBOOK.md`. |
| F-08 | Visual renderer strategy | `app/media/renderer.py` | Phase 5 | `OPEN` | `visual_type` / `visual_note` do not select distinct visual renderers yet. |
| F-09 | Hard-coded thumbnail branding | `app/media/renderer.py` | Phase 5 | `OPEN` | Thumbnail branding needs topic/channel-driven configuration. |
| F-10 | Specialist coding & isolated sandbox | `app/agents/code_audit.py` | Phase 5 | `OPEN` | Currently AST syntax checks only; no isolated execution sandbox. |
| F-11 | Upstream Vision Strategist | `app/media/qa.py` | Phase 5 | `OPEN` | VLM currently used for post-render frame QA only. |
| F-12 | Explicit Alembic migrations | `migrations/versions/0001_initial.py` | Phase 2 | `OPEN` | Initial migration uses `Base.metadata.create_all()`. |
| F-13 | Continuous Integration (CI) | `.github/workflows/ci.yml` | Phase 0 | `RESOLVED` | All 4 CI jobs (`Lint, Typecheck & Test`, `Docker Build & Trivy Scan`, `Alembic Migration Smoke Test`, `Dependency & Secret Scan`) passed in [run 49224287821](https://github.com/Pkiran2727/creatoros-agentic-youtube-factory/actions/runs/49224287821). |
| F-14 | Production Temporal profile | `compose.yaml` | Phase 8 | `OPEN` | Local Compose uses `temporal server start-dev`. |
| F-15 | Professional CreatorOS UI | `app/templates/index.html` | Phase 10 | `OPEN` | Single HTML control panel; React + TS dashboard scheduled for Phase 10. |
| F-16 | Multi-user identity & RBAC | `app/main.py`, `app/models.py` | Phase 7 | `OPEN` | Local single bearer-token mode only; no RBAC or tenant isolation. |
| F-17 | Artifact storage abstraction | `app/media/renderer.py` | Phase 6 | `OPEN` | Local workspace paths only; `ArtifactStore` interface scheduled for Phase 6. |
| F-18 | Agent evaluation & golden datasets | `app/agents/graphs.py` | Phase 9 | `OPEN` | Writer/auditor share configured model; golden dataset & evaluator harness scheduled for Phase 9. |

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

- **Phase 0 baseline:** `15%` total statement coverage (8 unit tests covering schemas, code AST audit, research SSRF basics, and publish scheduling).
- **Phases 1–2:** Add unit and integration tests for auth, streaming uploads, atomic publish claims, outbox dispatch, and Temporal workflow replay.
- **Phase 3:** Add SSRF/DNS-pinning, redirect, and prompt-injection tests.
- **Phases 4–6:** Add specialist agent contract, SVG/HTML sanitization, and `ProductionManifest` handoff tests.
