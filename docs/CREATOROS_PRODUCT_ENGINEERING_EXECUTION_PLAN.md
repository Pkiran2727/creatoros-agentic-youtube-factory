# CreatorOS — Product & Engineering Execution Master Plan

**Document type:** Product requirements + architecture + phased implementation instructions  
**Target repository:** `Pkiran2727/creatoros-agentic-youtube-factory`  
**Prepared:** 16 December 2026  
**Execution mode:** Local-first, GitHub-first, incremental phase delivery, human-reviewed PRs  
**Status:** Proposed target specification; implementation must begin with the repository-state gate below.

---

# PART I — OPERATING INSTRUCTIONS FOR THE CODING AGENT

## 1. Mission

Build CreatorOS into a professional, local-first, configurable, multi-agent video-production intelligence platform. A user must be able to clone the public GitHub repository, set it up on Linux or Windows, open a browser-based interface, configure a video series, provide research sources and creative direction, run independent specialist-agent workflows for each episode, review the resulting production artifacts, and either:

1. hand the production-ready package to the user's existing video pipeline; or
2. render a video through the rendering adapters supported by CreatorOS.

CreatorOS is **not** intended to be a generic prompt-to-MP4 wrapper. Its core value is research intelligence, series planning, content and script development, visual strategy, production-asset/code engineering, evidence traceability, quality assurance, and reliable handoff.

## 2. Mandatory execution rules

1. **Inspect before changing.** Read the complete repository, current branch, open PRs, audit tracker, architecture docs, migrations, CI workflow, current tests, current UI, rendering code, and known limitations before implementation.
2. **Treat this document as the target specification, not permission to rewrite everything.** Map every requirement to existing code. Reuse sound existing components; replace only when a documented technical reason exists.
3. **Preserve working behavior.** Do not casually replace FastAPI, Temporal, LangGraph, Ollama, PostgreSQL, Alembic, SearXNG, Piper, FFmpeg, the current renderer, or the YouTube adapter. Introduce interfaces around them and migrate incrementally.
4. **Do not edit `main` directly.** Each phase gets a dedicated feature branch and pull request. Use meaningful, scoped commits. Never force-push shared branches.
5. **Do not merge any PR.** The repository owner must explicitly approve each merge. A green CI run is necessary, not sufficient, for merging.
6. **Phase gates are mandatory.** Complete, test, document, independently review, and report one phase before beginning the next. Do not silently skip failed acceptance criteria.
7. **No hidden scope expansion.** Do not add unrelated features, cloud dependencies, paid APIs, telemetry services, analytics, or publishing automation unless this specification calls for them and the owner approves the applicable design.
8. **Local-first is a hard requirement.** Ollama must remain a supported first-class provider. No cloud LLM account, API key, hosted model, Hugging Face account, or remote service may be mandatory for local use.
9. **No unsafe generated-code execution.** Never execute LLM-generated Python, JavaScript, shell, Blender, Manim, or other code inside the API process or trusted worker. Execution requires the isolated sandbox described in Phase 5 and must fail closed if the sandbox is unavailable.
10. **Never invent success.** A generated script is not a successful video. A successful render command is not proof of visual quality. A model-generated audit score is not objective proof. Verify artifacts, logs, media, tests, and actual user-visible flows.
11. **Keep code professional.** Do not add promotional comments or source-code claims such as “combining Claude Code and Astra”, “Claude-level”, “Astra-powered”, “AI-generated implementation”, or similar. Do not claim to reproduce or combine proprietary models. Use precise technical names for components and responsibilities.
12. **No credentials in Git.** Keep `.env`, OAuth tokens, local model paths, source documents, generated media, private keys, and user project data out of tracked files.
13. **No automatic public publishing.** Preserve explicit human approval before any YouTube/public publishing side effect. Publishing remains a separate optional integration, not a prerequisite for production-asset generation.
14. **Do not make destructive migrations or resets.** Never delete user data, reset database volumes, overwrite generated assets, or edit an already-applied Alembic migration to change its historical meaning.
15. **Provide evidence in every phase report.** Include commit SHA, PR URL, changed files, exact commands run, test counts and coverage, security scan results, CI run and job results, limitations, and remaining risks.

## 3. Required workflow after receiving this document

The coding agent must execute in this order:

**Step A — Repository reconnaissance (read-only):** verify repository and branch state, read docs and source, run only safe read-only inspections, map current implementation against this specification, and create a gap report. Do not modify code during this step.

**Step B — Phase 0 closure reconciliation:** resolve the documentation and source-of-truth issues listed in Part II. Keep runtime behavior unchanged. Push only to the existing Phase 0 branch and update its existing PR. Wait for the owner to review and merge PR #1. Do not begin Phase 1 until the owner explicitly confirms Phase 0 is accepted/merged.

**Step C — Sequential implementation:** after Phase 0 is owner-approved and merged, work Phase 1 through Phase 10 one phase at a time. Create one branch and one PR per phase. Stop at each phase gate and provide a concise completion report. The owner decides whether the PR is ready to merge and whether the next phase may begin.

**Step D — Final release:** only after all phases and cross-platform validation pass, prepare a tagged release candidate, installation guide, demo recording, and release notes. Do not publish a release or deploy a hosted service without explicit owner approval.

---

# PART II — VERIFIED REPOSITORY BASELINE AND PHASE 0 GATE

## 4. Repository baseline verified on 16 December 2026

Repository: `https://github.com/Pkiran2727/creatoros-agentic-youtube-factory`

| Item | Verified state |
|---|---|
| Default branch | `main` |
| `main` SHA | `efb737b5599826df9c8c052934b315c38733d5db` |
| Phase 0 branch | `feature/creatoros-phase-00-foundation` |
| Phase 0 head SHA | `3e441e669d7713c0f59b2fa7516336b790b70c74` |
| Pull request | [PR #1](https://github.com/Pkiran2727/creatoros-agentic-youtube-factory/pull/1) |
| PR state | Open, not merged |
| Latest verified CI run for the Phase 0 head | [Run 49226288256](https://github.com/Pkiran2727/creatoros-agentic-youtube-factory/actions/runs/49226288256) — success |
| Current implementation | FastAPI + Temporal + LangGraph + Ollama + SearXNG + PostgreSQL/Alembic + Piper/eSpeak + Pillow/FFmpeg + sampled-frame VLM QA + basic HTML dashboard |
| Existing media output | Slide-led narrated 16:9 video; not yet a rich motion-graphics/3D scene engine |
| React/TypeScript UI | Not yet implemented |

The repository's current `README.md`, `docs/HLD_LLD.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/ADRS.md`, `docs/RUNBOOK.md`, `docs/AUDIT_REMEDIATION.md`, `docs/PHASE_0_FINAL_CLOSURE_REPORT.md`, and source files were inspected to establish this baseline.

## 5. Phase 0 discrepancies that must be fixed first

The Phase 0 branch is in good shape and the latest known CI run for its head is green. However, its documentation is not yet a fully consistent source of truth:

1. `docs/PHASE_0_FINAL_CLOSURE_REPORT.md` refers to an earlier commit/run (`0686dbc` / `49224287821`) instead of the currently verified Phase 0 head (`3e441e669d7713c0f59b2fa7516336b790b70c74`) and run (`49226288256`). Reconcile the report without claiming that the old run tested the latest commit.
2. PR #1 refers to `CREATOROS_IMPLEMENTATION_PLAN.md`, but that file was not present in the verified Phase 0 branch tree. Create one canonical product/engineering plan location using this document's content or a checked-in equivalent, then update stale references. Do not leave a broken documentation link.
3. The audit tracker must remain the authoritative status register for F-01 through F-18. Preserve the current finding IDs and historical notes; update statuses only when evidence exists.
4. Clearly distinguish an independent read-only sub-agent recommendation from a formal GitHub PR review. Do not describe an informal sub-agent report as a submitted GitHub APPROVE review.
5. Keep Phase 0 strictly limited to foundation/governance/documentation reconciliation. Do not use the Phase 0 cleanup as an excuse to redesign the dashboard, agent graphs, data model, renderer, or production behavior.
6. Re-run the full Phase 0 CI after the documentation changes. Verify all required jobs on the new exact branch head. Update the closure report to the new exact SHA/run and list the exact verification evidence.

**Phase 0 exit condition:** PR #1 has reconciled documentation, all required CI jobs are green on the latest head, the owner has reviewed it, and the owner explicitly approves merging it. Until then, no Phase 1 implementation branch should be started.

---

# PART III — PRODUCT NORTH STAR AND LOCKED ARCHITECTURE

## 6. Product definition

**CreatorOS is a local-first, configurable, multi-agent intelligence and production-orchestration platform that transforms a topic and a set of references into a researched video series and production-ready episode packages, with optional video rendering through replaceable adapters.**

It must serve different formats without source-code edits: technical explainers, tutorials, documentary-style videos, investigative stories, educational series, product walkthroughs, and other structured video formats.

It should support a series of 1 to a configurable maximum number of videos (default 10), not hardcode every project to exactly ten. Ten remains the common/default scenario.

## 7. Product boundaries

### CreatorOS owns

- Topic intake and project configuration.
- Research-source ingestion, indexing and evidence provenance.
- Series-level planning and episode curriculum.
- Episode-level research, content development and script creation.
- Independent review/critique and bounded revision loops.
- Visual strategy, storyboard and scene-level production specifications.
- Production code/assets generation under strict safety controls.
- Reusable rendering adapter orchestration.
- Artifact versioning, preview, QA, approval, export and handoff.
- Local provider/model configuration, project presets, run history and diagnostics.

### CreatorOS does not own exclusively

- A single mandatory rendering engine.
- A single mandatory model provider.
- A mandatory cloud-hosted backend.
- A mandatory Hugging Face deployment.
- Unattended public publishing.
- A complete video editor replacement.

The user's existing production pipeline must remain usable through an explicit adapter/handoff contract. The current repository's Pillow/FFmpeg renderer must be preserved as a working baseline until an alternative adapter is proven.

## 8. Recommended architecture

| Layer | Primary technology / approach | Responsibility |
|---|---|---|
| Web UI | React + TypeScript | Project creation, customization, research library, agent activity, episode workspace, preview and settings |
| API/control plane | Existing FastAPI | Validated APIs, authentication, project operations, events, approvals |
| Durable orchestration | Existing Temporal | Series/episode lifecycle, retries, waits, cancellation, resume, scheduling |
| Agent reasoning | Existing LangGraph | Bounded, typed reasoning graphs and role-based specialist agents |
| Model gateway | Existing Ollama gateway, generalized behind provider interface | Local model discovery, model routing, structured outputs, timeouts, resource limits |
| Primary local model runtime | Ollama | Local-first inference; model names are discovered/configured, not hardcoded into UI logic |
| Persistence | PostgreSQL + Alembic | Project configuration, workflow state, evidence metadata, approvals, events and usage |
| Research search | SearXNG plus pluggable search/source adapters | Search and source discovery without requiring a paid search key |
| Source ingestion | Dedicated ingestion pipeline | Website, PDF, YouTube/reference metadata and user-uploaded notes, subject to access and rights |
| Artifact layer | Local filesystem behind `ArtifactStore` interface | Versioned scripts, storyboard, assets, audio, renders, QA and manifests |
| Rendering | Renderer adapter interface | Routes scenes to a supported engine without coupling agents to one engine |
| Media assembly | FFmpeg | Audio/video muxing, concatenation, encoding, captions and final technical checks |
| Local TTS | Existing Piper/eSpeak/manual narration paths | Speech generation or user-supplied narration |
| Live UI updates | SSE initially; WebSockets only where justified | Workflow stage, progress, log and status updates |
| Local packaging | Docker Compose plus OS launch/setup scripts | Reproducible Linux/Windows local launch |
| CI | Existing GitHub Actions, expanded over phases | Test, lint, typecheck, migration, security, build and cross-platform checks |

**Important separation:** Temporal manages durable execution; LangGraph manages agent reasoning. Do not collapse them into one framework or use an LLM conversation as the only workflow state store.

## 9. GitHub and Hugging Face distribution decision

- GitHub is the primary source-code, issue, PR, release and documentation platform.
- The product's first supported operating mode is a local web app: the backend and worker execute on the user's machine; the UI is opened in the user's browser.
- Hugging Face Spaces may be considered later as a non-essential public showcase or hosted demo. It must not be the required runtime for local Ollama users.
- A hosted Space cannot be assumed to reach a user's private `localhost:11434` Ollama server. Do not add a public tunnel or expose local Ollama to the internet as a default workaround.
- If a future hosted mode is added, treat it as a separate deployment profile with explicit provider credentials, network isolation, secret handling and clear user consent.

## 10. Renderer strategy — reusable engine, episode-specific assets

Do not generate a brand-new video application for every episode. Use three layers:

**A. Reusable production engine (built and maintained once):** scene composition primitives, typography, transitions, camera helpers, audio handling, caption rendering, rendering orchestration, color/brand tokens, media assembly and quality checks.

**B. Episode-specific production assets:** script, storyboard, scene descriptions, illustrations, SVGs, diagrams, images, code demonstrations, Blender/Manim scene files and selected custom scene code.

**C. Episode-specific production configuration:** ordered scenes, durations, narration references, asset IDs, transition instructions, renderer hints, frame rate, aspect ratio, dimensions and export profile.

Create a stable `RendererAdapter` contract. Preserve the current slide renderer as the initial adapter. Add a Manim adapter for precise technical/diagram animations, a Blender adapter for 3D/cinematic scenes, and FFmpeg as the media assembly layer. Evaluate Remotion as an optional adapter only after checking current maintenance, compatibility, performance and licensing for the intended use. Do not make all renderers mandatory for every installation. Detect available engines and show clear capability/installation status.

The visual strategist selects the appropriate scene treatment. The renderer does not independently invent the creative direction.

---

# PART IV — USER EXPERIENCE AND CONFIGURATION SPECIFICATION

## 11. Main application navigation

The UI should be a polished, responsive application with the following primary areas:

1. **Overview:** recent projects, active series, episode statuses, recent activity, local system/model readiness and quick actions.
2. **Create Series:** guided topic and production-brief wizard.
3. **Research Library:** URLs, PDFs, YouTube references, notes, source processing status, evidence and episode usage.
4. **Series Workspace:** episode list/board, series plan, continuity, project-wide configuration and progress.
5. **Episode Workspace:** tabs for Overview, Research, Content, Script, Storyboard, Assets, Preview, QA and Handoff.
6. **Agent Activity:** active specialist, current stage, input/output artifact, progress, retries, duration, model used and errors.
7. **Settings:** Ollama/provider, model routing, renderer availability, TTS, storage, resource limits, appearance and local diagnostics.
8. **Help / Documentation:** platform-specific setup, user guide, troubleshooting and video tutorial links.

Use real API-backed data. No hardcoded sample metrics, fixed video titles, fake agent states or placeholder channel names in production UI. Demo data must be explicitly labelled and isolated from real projects.

## 12. Create Series wizard — user-configurable options

Use sensible defaults and progressive disclosure. Basic mode must remain simple; advanced options should be available without overwhelming first-time users.

### 12.1 Topic and series

- Topic / working title (required).
- Optional series title and description.
- Number of episodes: configurable integer; default 10; enforce a documented safe maximum.
- Audience: beginner, intermediate, advanced, expert, custom.
- Primary language and optional regional/voice variant.
- Series goal: explain, teach, investigate, compare, document, demonstrate, or custom.
- Include/exclude topics and known prerequisites.

### 12.2 Research settings

- Add multiple website URLs.
- Add YouTube reference URLs where content is legally and technically accessible.
- Upload PDFs and supported documents.
- Add pasted notes and reference text.
- Search mode: supplied sources only, supplied sources plus web search, or discovery-first.
- Source preference: official documentation, academic sources, reputable reporting, standards, user-selected domains.
- Research depth and minimum evidence requirements.
- Allowlist/denylist domains.
- Citation and source-display policy.
- User instructions for source prioritization and exclusions.

Do not assume a direct NotebookLM notebook API. Provide a NotebookLM-inspired source-library workflow. Users may import permitted documents, links and exported notes, but CreatorOS must have its own ingestion/indexing/provenance implementation.

### 12.3 Narrative and script style

- Output format: technical explainer, tutorial, documentary, investigative, storytelling, product walkthrough, interview-style, custom.
- Tone: conversational, professional, cinematic, humorous, serious, beginner-friendly, custom.
- Narration style: concise, detailed, story-driven, question-led, problem-first, custom.
- Duration per episode: user-selected target range.
- Script language and optional language variant.
- Hook/intro and outro preferences.
- CTA preference, optional.
- Technical depth, terminology and example density.
- Words/phrases to include or avoid.
- Free-form style description.

### 12.4 Visual direction and brand

- Visual treatment: clean motion graphics, technical diagrams, 2D, 3D, documentary footage, screen/coding demonstration, mixed media, custom.
- Visual intensity: minimal, balanced, rich, cinematic.
- Scene density and average shot length.
- Camera language: static, push-in/dolly, tracking, pan, orbit, crane, handheld simulation, custom; only use movements supported by the chosen renderer.
- Composition and framing preferences.
- Animation complexity and transition style.
- Color palette, typography, logo, channel branding and lower thirds.
- Aspect ratio: 16:9 default, with other supported formats optional.
- Resolution and FPS presets, subject to host capability.
- Visual exclusions and accessibility options.
- Free-form creative direction.

### 12.5 Voice and audio

- Narration: manual upload, local Piper, eSpeak fallback, or another explicitly configured adapter.
- Voice/model selection based on installed assets.
- Speaking speed and pause preferences.
- Music/SFX policy: disabled by default unless the user supplies or explicitly configures lawful assets.
- Subtitle language, style, safe area, and correction workflow.
- Audio loudness and silence checks.

### 12.6 AI provider and resource configuration

- Ollama base URL, default local endpoint appropriate to the deployment mode.
- Dynamic model listing from the connected server.
- Model per role: planner, researcher, writer, critic/auditor, visual strategist, code/asset engineer, vision QA.
- A shared model may be selected for CPU/RAM-constrained machines.
- Model options: context, temperature, prediction length, timeout and keep-alive within validated bounds.
- Resource profile: conservative, balanced, performance; actual concurrency must still be bounded by measured capacity.
- Show model capability warnings (vision, structured output/tool support) without silently routing unsupported tasks.
- Allow local-only mode; optional remote provider adapters must be explicit opt-ins.

### 12.7 Workflow and review settings

- Series plan approval before episodes start.
- Approval after research/content, script, storyboard, assets, preview, or final QA.
- Per-episode pause/resume/retry/cancel.
- Episode execution concurrency setting subject to global host/model limits.
- Retry budget and revision limits with safe caps.
- Render inside CreatorOS or export/handoff only.
- Public publishing disabled unless explicitly configured and separately approved.

### 12.8 Configuration persistence

- Save a reusable project preset.
- Duplicate an existing series configuration.
- Apply global series settings to all episodes.
- Override settings for one episode without mutating the series defaults.
- Record a versioned immutable snapshot of the configuration used for each run.
- Display which settings are inherited and which are overridden.
- Validate all settings at the API boundary; never trust client-side validation alone.

---

# PART V — AGENT WORKFLOW, ARTIFACT CONTRACTS AND QUALITY

## 13. Series-level workflow

1. User creates a project and submits the configuration plus source references.
2. Source ingestion validates and stores sources; ingestion failures are visible and do not silently disappear.
3. Series Planner analyzes the topic, audience, desired outcome and source coverage.
4. Curriculum Architect creates the episode sequence, learning progression, episode objectives and dependencies.
5. Independent Series Auditor checks coverage, duplication, factual scope, sequence, audience fit and feasibility.
6. A bounded revision loop runs only within a configured limit.
7. If the series plan passes, persist it and create independent episode records/workflows.
8. If configured, pause for human approval before starting episode production.

Series-level QA must detect duplicate episodes, missing prerequisites, inconsistent terminology and gaps in the intended learning arc.

## 14. Episode-level workflow

Each episode runs as an independent, durable child workflow. Failure or retry of one episode must not restart completed sibling episodes.

1. **Research Agent:** gather relevant evidence from selected sources and permitted search results; preserve URL, title, source ID, retrieval time, excerpt/section and factual claims.
2. **Content Architect:** decide the episode's teaching/story structure and key takeaways.
3. **Content Writer:** draft the lesson/content outline.
4. **Content Auditor:** critique correctness, clarity, evidence, gaps and repetition; bounded revision if needed.
5. **Script Writer:** turn approved content into spoken narration with pacing, transitions and scene intent.
6. **Script Auditor:** check factual support, natural speech, structure, duration estimate and audience fit; bounded revision.
7. **Visual Strategist:** translate the approved script into a scene-by-scene visual plan including shot purpose, composition, camera, movement, timing, transitions, style, assets and renderer capabilities.
8. **Asset/Code Engineer:** generate only the specific assets or scene code required by that approved visual plan; prefer reusable templates/components.
9. **Artifact Validator:** validate schemas, file paths, MIME types, size limits, SVG/HTML sanitization, code syntax and renderer compatibility.
10. **Narration/Audio Stage:** synthesize or accept manual audio; align scenes and captions; expose any approximate timing as approximate.
11. **Renderer Adapter:** execute the selected supported production route.
12. **Technical QA:** validate streams, resolution, FPS, duration, audio, silence, frame integrity, missing assets and output paths.
13. **Visual QA:** inspect representative frames or supported frame samples for composition, readability, clipping, contrast, consistency and fidelity to the visual brief.
14. **Content QA:** compare narration/script claims with evidence and flag unsupported assertions.
15. **Human Review:** present script, storyboard, key assets, preview, QA report and source references.
16. **Handoff/Delivery:** package the approved artifacts and production manifest, or invoke an explicitly configured publishing adapter after explicit approval.

Every stage must have a persisted status, input artifact version, output artifact version, start/end timestamps, model/provider, attempt count, logs/diagnostics and typed failure reason.

## 15. Required artifact contracts

Implement versioned Pydantic schemas (or equivalent typed contracts) and persist schema versions. Exact implementation may differ, but the information below must be represented.

### 15.1 `SeriesConfiguration`

- `schema_version`
- `topic`, `series_title`, `description`
- `episode_count`, `duration_target_seconds`
- `audience`, `language`, `format`, `tone`, `narrative_style`
- `research_policy`, `source_ids`, `reference_urls`
- `visual_profile`, `brand_profile`, `audio_profile`
- `provider_profile`, `model_routes`, `resource_profile`
- `review_gates`, `render_mode`, `renderer_preferences`
- `publishing_policy` (disabled by default)

### 15.2 `ResearchSource` and `EvidenceItem`

- Source ID, kind, canonical URL/path, title, domain, author/publisher if known, retrieval timestamp, content hash, processing status, license/access notes, source metadata.
- Evidence item ID, source ID, section/page/timestamp reference where available, excerpt or normalized claim, associated episode(s), relevance, confidence/verification status.
- Keep raw source content in the artifact store, not oversized database rows. Store metadata and references in PostgreSQL.

### 15.3 `EpisodeSpec`

- Episode number, title, objective, audience assumptions, prerequisites, key questions, key takeaways, scope boundaries, source IDs, continuity notes, estimated duration.

### 15.4 `ScriptDocument`

- Version, language, narration blocks, speaker/voice hint, timing estimate, pronunciation notes, scene references, citations/evidence IDs, revision history, approval status.

### 15.5 `StoryboardDocument` / `SceneSpec`

Per scene:
- Stable scene ID and order.
- Narration segment/reference and intended duration.
- Scene goal and key message.
- Visual treatment/type, composition, camera angle, camera movement, motion/animation description, foreground/background, text overlays and typography constraints.
- Required assets and asset-generation instructions.
- Transition in/out.
- Renderer hint and declared capability requirements.
- Accessibility/readability notes and safe areas.
- Review status and revision notes.

### 15.6 `AssetBundle`

- Asset IDs, logical names, media types, file references, hashes, sizes, dimensions/duration, generating agent/tool, prompt or specification reference, license/provenance metadata, validation report and dependency links.

### 15.7 `ProductionManifest`

- Series/episode IDs and versions.
- Approved script/storyboard versions.
- Ordered scenes and asset references.
- Renderer name/version/capabilities and render configuration.
- Audio/voice references.
- Expected outputs (MP4, thumbnail, captions, source list, project/source files where available).
- Build/run metadata, hashes and handoff instructions.

### 15.8 `QAReport`

- Technical checks and measured outputs.
- Visual review findings, with frame/time references.
- Script/evidence audit findings.
- Warnings, blocking errors and remediation suggestions.
- Reviewer/model/tool versions.
- Pass/fail decision and explicit reasons.

Agents must exchange these structured artifacts, not rely on long, untyped chat transcripts as their interface.

## 16. Reuse, regeneration and caching policy

- Generate a new script and scene plan for each episode.
- Generate episode-specific visual assets where the topic requires them.
- Reuse stable engine components, visual templates, transitions, camera helpers, fonts and rendering infrastructure.
- Generate new scene code only when a scene needs a capability not available in existing reusable components.
- Store generated code/assets as versioned episode artifacts; do not modify the trusted core renderer during a normal episode run.
- Add a reusable component to the shared library only through a reviewed engineering change and tests.
- Use content hashes and dependency fingerprints to reuse unchanged assets safely.
- A changed script should invalidate only downstream artifacts that depend on it; it should not automatically re-run all research or all episodes.
- Do not overwrite an approved artifact version. Create a new version and retain lineage.

---

# PART VI — SECURITY, RELIABILITY AND LOCAL OPERATIONS

## 17. Security requirements

1. Authentication must fail closed. An empty/missing token must not bypass protected API routes.
2. Approval must be explicit, authenticated and attributable. Public publishing confirmation must default to false; free-form approver names alone are not sufficient authorization.
3. Voice/file uploads must be streamed with server-side size limits, file-type/content validation, safe filenames and partial-file cleanup.
4. Publishing attempts must be atomically claimed and reconciled. Do not blindly retry an ambiguous external upload.
5. Research URL ingestion must defend against SSRF, DNS rebinding/TOCTOU, redirects to private addresses, unusual IP encodings, local metadata endpoints, oversized responses and decompression bombs. Resolve and validate every redirect/connection destination; use a safe egress policy.
6. Treat all fetched websites, PDFs, transcripts and source text as untrusted data, not instructions. Prompt-injection content must never override system policy or tool permissions.
7. Do not expose credentials to agents or generated-code execution environments.
8. Sanitize SVG, HTML, Markdown and other rendered user/agent content. Prevent script execution and unsafe external resource loading.
9. Isolate generated-code execution: non-root, read-only root filesystem, no network, no secrets, bounded CPU/memory/PIDs, strict timeouts, restricted writable temp/output directory, dependency allowlist, path confinement and cleanup.
10. Validate output files and renderer invocations; never interpolate untrusted strings into shell commands.
11. Local endpoints bind to loopback by default. Do not expose FastAPI, Temporal UI, PostgreSQL, SearXNG or Ollama publicly by default.
12. Add rate limits, queue admission control, upload limits and concurrency controls appropriate to a local single-user profile and later multi-user profile.
13. Keep dependency/container versions pinned and scan dependencies, images and secrets in CI.
14. Do not activate optional LangSmith/cloud tracing by default. Local-only observability must work without sending prompts or source content externally.

## 18. Reliability requirements

- Durable workflows survive API/worker restarts and resume from persisted state.
- Each stage is idempotent or has an explicit duplicate/uncertain-result policy.
- Retries are bounded, classified and observable.
- Episode workflows are independently resumable/cancellable.
- Human approval waits are durable workflow states, not in-memory sleeps.
- Database changes use new Alembic revisions and migration tests.
- Outbox/event dispatch must avoid lost events across database/workflow boundaries where needed.
- Artifact writes use temp-file plus atomic rename where possible; persist hashes and metadata.
- Failed/partial outputs must be clearly marked and must not be mistaken for approved outputs.
- Health checks distinguish database, Temporal, Ollama, search, TTS and renderer readiness.
- Backups/documentation cover database volumes and local artifacts.

## 19. Linux and Windows local launch experience

One application, one UI, one backend design. Only the setup/launch and host-service connectivity differ by OS.

### Linux target UX

- `scripts/setup-linux.sh`
- `scripts/start-linux.sh`
- `scripts/stop-linux.sh`
- `scripts/doctor-linux.sh`

### Windows target UX

- `scripts/setup-windows.ps1`
- `scripts/start-windows.ps1`
- `scripts/stop-windows.ps1`
- `scripts/doctor-windows.ps1`

These are target command names; confirm repository conventions and implementation before documenting them as supported commands.

### First-launch behavior

1. Detect OS/architecture and required dependencies.
2. Verify Docker Engine/Compose (or documented native mode), Python/Node when applicable, disk space and ports.
3. Create local configuration from examples with secure generated secrets and restrictive permissions.
4. Detect Ollama connectivity; display server status and dynamically list installed models.
5. Clearly distinguish “Ollama not installed”, “service not running”, “server unreachable”, “no models installed”, “model missing”, “vision not supported” and “model ready”.
6. Offer a model refresh action; do not assume a model exists or automatically download large models without informed user confirmation.
7. Detect optional Piper voice files, FFmpeg, Blender and Manim; explain which capabilities are ready and which are optional.
8. Run migrations and start services safely.
9. Print and optionally open the local browser URL.
10. Provide useful diagnostics and exact remediation steps on failure.

### Container-to-host Ollama networking

- If the backend runs directly on the host, use the host-local Ollama endpoint by default.
- If the backend runs in Docker, the container's `127.0.0.1` is not the host. Use a documented host-gateway/host service route and OS-specific guidance.
- On Windows, document Docker Desktop/WSL2 networking and host Ollama connectivity.
- On Linux, document the host-gateway mapping and the narrowest safe Ollama bind/firewall configuration required by the chosen deployment.
- Never expose Ollama to the public internet or an untrusted LAN as a setup shortcut.
- Validate custom Ollama URLs; do not let the model gateway become an unrestricted SSRF proxy.

---

# PART VII — PHASE-BY-PHASE IMPLEMENTATION PLAN

## 20. Phase 0 — Foundation, governance and source-of-truth closure

**Current status:** implementation completed on the Phase 0 feature branch; latest verified CI for the current Phase 0 head is green. Documentation reconciliation and owner approval remain the gate.

### Scope

- Reconcile the final closure report to the actual current SHA and successful CI run.
- Add the canonical, checked-in product/engineering execution specification.
- Remove broken or stale references to a missing `CREATOROS_IMPLEMENTATION_PLAN.md`.
- Keep `docs/AUDIT_REMEDIATION.md` as the authoritative F-01..F-18 tracker.
- Clarify reviewer status and record independent review separately from formal GitHub review.
- Keep Phase 0 runtime behavior unchanged.

### Required tests/evidence

- Existing `uv lock --check`, `make lint`, `make typecheck`, `make test`, `make security`, `docker compose config --quiet`.
- CI: all four existing jobs green on the latest commit.
- Links in README/docs resolve to real files.
- `main` has not been modified by the phase branch.

### Exit criteria

- Updated Phase 0 closure report and canonical plan committed.
- Phase 0 CI green on exact head SHA.
- PR #1 updated and reviewable.
- Owner explicitly approves merge.

## 21. Phase 1 — Critical correctness and security hardening

**Goal:** eliminate immediate trust-boundary and high-impact correctness defects before expanding the workflow.

### Scope

Address audit findings:
- F-01: fail-closed API authentication.
- F-02: explicit approval defaults and authenticated approval identity.
- F-03: streaming and validated voiceover upload.
- F-04: atomic publishing claim, deterministic attempt identity and uncertain upload reconciliation.

Also:
- Separate public/readiness health endpoints from authenticated project/operation endpoints.
- Add explicit API request validation and safe error responses.
- Ensure publish scheduling is disabled by default and requires explicit owner approval.
- Preserve private-upload-first behavior and unknown-outcome protection.

### Required tests

- No token configured → protected endpoints reject requests.
- Missing, malformed and wrong token rejected; valid token accepted.
- Approval cannot be recorded by an unauthenticated caller; confirmation default is false.
- Oversized upload is rejected without buffering the entire file; invalid WAV content rejected; partial files cleaned.
- Concurrent publish requests produce only one active publish claim.
- Ambiguous upload result enters an explicit reconciliation state and is not automatically retried.
- Regression tests for existing local workflow and upload/approval behavior.

### Exit criteria

- F-01..F-04 marked RESOLVED only with test/CI evidence.
- Security review finds no critical/high issue.
- All existing CI jobs green plus new security tests.

## 22. Phase 2 — Domain model, configuration contracts and durable workflow state

**Goal:** make projects, settings, evidence, artifacts and episode state explicit, versioned and resumable.

### Scope

- Replace mutable/implicit schema assumptions with explicit Alembic migration revisions; resolve F-12.
- Never use `Base.metadata.create_all()` as the production migration mechanism.
- Design/version `SeriesConfiguration`, `EpisodeSpec`, `ResearchSource`, `EvidenceItem`, stage/agent execution records and artifact metadata.
- Store the configuration snapshot used by each series/episode run.
- Support project-level settings and per-episode overrides.
- Add explicit state-transition rules and validation for series and episode lifecycles.
- Add idempotency keys and deterministic workflow IDs where appropriate.
- Add event/outbox handling for state changes crossing database/workflow boundaries.
- Support cancellation, safe retry, resume and per-stage artifact lineage.
- Keep media bytes outside relational database rows; store references, hashes and metadata.

### Required tests

- Fresh database migration from empty to head.
- Upgrade from the prior supported schema with representative data preserved.
- Configuration schema validation and version compatibility.
- Invalid state transitions rejected.
- Idempotent create/retry behavior.
- Workflow restart/replay tests and outbox retry/no-duplicate tests.
- Series-level configuration inheritance and episode override behavior.

### Exit criteria

- F-12 resolved with explicit migration evidence.
- Versioned domain contracts documented.
- Restart/resume behavior demonstrably works.

## 23. Phase 3 — Research and evidence intelligence

**Goal:** build a trustworthy, source-grounded research layer inspired by NotebookLM's source-library workflow, without assuming a NotebookLM API.

### Scope

- Source ingestion adapters for websites, PDF documents, YouTube reference links where lawful/accessible, and pasted user notes.
- Source normalization, extraction, metadata, content hashes and source status.
- Research indexing/retrieval suitable for local operation; choose embeddings/vector storage only after measuring the need and respecting the existing repository.
- Source/evidence links retained through research notes, episode content and script claims.
- SearXNG search plus supplied reference URLs and official-domain preference.
- SSRF/DNS-rebinding/redirect hardening; resolve/validate every connection target and redirect; enforce time/size/type limits.
- Prompt-injection-resistant source handling: source content is untrusted data, never system instructions.
- Research confidence, conflicting evidence and unsupported-claim reporting.
- User source allowlist/denylist and research policies.

### Required tests

- Private, loopback, link-local and metadata IP targets rejected.
- Redirect chains revalidated at each hop.
- DNS changes/rebinding cases fail safely.
- Oversized, malformed and decompression-bomb-like content safely rejected.
- Prompt injection in source material cannot alter tool permissions or developer/system policy.
- Evidence references resolve to source/page/section/timestamp as available.
- Search unavailable → supplied trusted references still work; no references → fail closed rather than fabricate.

### Exit criteria

- F-06 resolved with redirect/DNS tests and documented egress policy.
- Research outputs preserve provenance.
- Source-library API and processing statuses stable.

## 24. Phase 4 — Multi-agent orchestration and usable MVP web interface

**Goal:** turn the current agent code into explicit specialist workflows and give users an early end-to-end web experience instead of postponing all UI work to the final phase.

### Agent scope

- Series Planner / Topic Analyst.
- Curriculum Architect.
- Independent Series Auditor.
- Research Agent.
- Content Architect / Lesson Writer.
- Content Auditor.
- Script Writer.
- Script Auditor / Reviser.
- Workflow Orchestrator.

Agents must be modular, role-specific, capability-aware and testable. Avoid creating a new sub-agent for every trivial task. Separate role, tool permissions, input contract, output contract, model route and evaluation criteria.

### UI scope — MVP slice

- React + TypeScript application integrated with existing FastAPI backend.
- Local project overview.
- Create Series wizard with topic, episode count, language, audience, target duration, format/tone, source URLs and basic style instructions.
- Series plan review and approval.
- Episode list/status board.
- Episode content/script review.
- Agent activity/progress view with actual workflow states.
- Ollama URL/model status and refresh-model action.
- Responsive desktop/tablet layout, accessible labels and keyboard navigation.

This is an MVP, not the final visual polish. It must still be functional and API-backed; no fake dashboard metrics.

### Required tests

- Agent contract and bounded revision tests.
- Series plan distinctness/continuity tests using fixtures.
- API/UI end-to-end: create project, set configuration, plan, approve, show episode states, refresh model list.
- Browser tests on supported Chromium-based environment.
- Error/loading/empty/retry states.
- SSE event reconnect or polling fallback tests.

### Exit criteria

- User can create and monitor a real series through the browser without direct API calls.
- Ten episode workflows are independent and resumable; episode count is configurable.
- The UI shows true backend state and useful diagnostics.

## 25. Phase 5 — Visual strategist, asset/code engineer and rendering adapters

**Goal:** evolve from slide-led output into deliberate scene-level visual production while preserving the reusable engine and safe execution boundaries.

### Visual Strategist scope

- Consume approved script and project visual profile.
- Produce a structured storyboard with scene purpose, narration span, shot duration, composition, camera angle/movement, subject/background, animation, typography, transitions, sound cues, asset requirements and renderer capabilities.
- Maintain consistent series-wide visual identity and episode-to-episode continuity.
- Choose visual treatment based on concept, not use the same template for every scene.
- Avoid generic slide decks as the default for all content.

### Asset/Code Engineer scope

- Generate topic-specific SVG diagrams, illustrations, HTML/CSS scenes, Manim scenes and Blender scene assets where suitable.
- Prefer reusable components/templates before creating new code.
- Validate output schemas, syntax, dimensions, dependencies and media types.
- Produce previews/thumbnails/contact sheets for review.
- Never execute generated code inside the API or normal Temporal worker.

### Rendering adapter scope

- Define a stable `RendererAdapter` protocol: capability discovery, input manifest, validation, render, progress, cancellation, output manifest and error contract.
- Wrap the current Pillow/FFmpeg slide renderer as the first legacy adapter.
- Add a Manim adapter for mathematical/technical animation.
- Add a Blender headless adapter for 3D/cinematic scenes, with explicit version and resource checks.
- Keep FFmpeg as the assembly/encoding layer.
- Evaluate a Remotion adapter as optional; do not introduce it as a mandatory runtime dependency before a separate compatibility/licensing/performance review.
- Select renderer per scene or per episode using declared capabilities; show fallback/unsupported warnings.

### Sandbox scope

Implement the isolated code-runner before enabling generated-code execution. Requirements include non-root, no network, no secrets, read-only root filesystem, resource/time/PID limits, restricted writable directory, approved base images/dependencies, output validation, path confinement and teardown. If unavailable, generated code may be saved and statically inspected but must not execute.

### QA scope

- Visual review checks actual rendered frames, not only source-code structure.
- Technical QA checks output format, dimensions, duration, audio and frame integrity.
- Script-to-scene coverage checks that required narration has a visual plan.
- Renderer errors must be surfaced without silently substituting a generic slide.

### Required tests

- SceneSpec schema and compatibility tests.
- Renderer adapter contract tests and fake adapter tests.
- Manim and Blender smoke tests when dependencies are available; skip with explicit reason otherwise.
- Generated-code sandbox isolation tests proving no host filesystem/secrets/network access.
- SVG/HTML sanitization tests.
- Visual regression/contact-sheet checks on deterministic golden scenes.
- End-to-end: script → storyboard → assets → renderer → output QA.

### Exit criteria

- F-08, F-09, F-10 and F-11 resolved only with corresponding evidence.
- At least two meaningful scene treatments demonstrated beyond static text slides.
- The existing renderer continues to work as a fallback.
- A failed or unavailable renderer cannot corrupt workflow state or trusted project code.

## 26. Phase 6 — Artifact storage, versioning and external pipeline handoff

**Goal:** make every output portable, traceable and consumable by the user's existing pipeline.

### Scope

- Implement `ArtifactStore` interface; local filesystem implementation first; optional object storage adapter later.
- Store immutable versioned artifacts with content hashes and metadata.
- Implement `ProductionManifest` and a documented export directory/ZIP format.
- Include approved script, storyboard, source/evidence manifest, visual brief, assets, scene code, renderer config, narration/audio, captions, QA report and generation metadata as applicable.
- Include relative paths or explicit portable references; do not leak absolute host paths or secrets.
- Support export-only mode and render-inside-CreatorOS mode.
- Define a stable handoff API/CLI contract for external production systems.
- Add integrity checks and duplicate-safe exports.

### Required tests

- Store/read/delete policy tests and path traversal protection.
- Content hash and artifact immutability tests.
- Partial-write recovery and atomic rename tests.
- Export manifest completeness and import/consumer contract tests.
- No secrets or private environment data in handoff packages.

### Exit criteria

- F-17 resolved.
- A sample episode package can be consumed by an independent test consumer without reading internal database state.

## 27. Phase 7 — Security, quotas, identity and operational controls

**Goal:** harden the platform for shared/team deployments without weakening local-first operation.

### Scope

- Rate limits and admission control (F-05).
- Queue depth caps, per-stage timeouts, upload limits and global resource budgets.
- User identity and RBAC (F-16) if multi-user/team operation is supported; local single-user mode remains simple and secure.
- Tenant/project ownership boundaries where multi-user is enabled.
- Audit trail for approvals, configuration changes, model/provider changes and publishing actions.
- Secret handling, CORS, CSRF where browser authentication requires it, secure headers and origin checks.
- Separate local mode from any remote/team mode; remote mode requires TLS and explicit deployment hardening.

### Required tests

- Rate limits enforce predictable 429/retry behavior.
- Queue saturation rejects or defers work safely.
- Cross-user/project access is denied in multi-user mode.
- Audit trail is append-only or tamper-evident as designed.
- Security scans and adversarial API tests.

### Exit criteria

- F-05 and F-16 resolved if multi-user support is in scope; otherwise documented local-only boundary and deferred design.
- Security review has no critical/high finding.

## 28. Phase 8 — Production operations, scale profiles and resilience

**Goal:** provide reliable local and optional production profiles without turning local setup into a cloud dependency.

### Scope

- Keep a straightforward `local` Docker Compose profile.
- Add a separately documented `production` profile for a production Temporal deployment/service, persistent database, backup/restore, monitoring, secure storage and controlled worker pools.
- Resolve F-14 if production Temporal is required for the declared deployment target.
- Separate resource queues by workload (LLM, TTS, render, research) where measurement demonstrates value.
- Add graceful shutdown, worker drain, recovery and health/readiness probes.
- Add backup/restore runbooks for PostgreSQL, Temporal state where applicable, and artifact data.
- Add deployment configuration validation and capacity guidance.
- Do not force Kubernetes, Redis, S3 or managed cloud services into the local product without a demonstrated need. Add them only behind adapters and an explicit deployment profile.

### Required tests

- Local Compose start/stop/restart and health checks.
- Worker restart while episode waits/executes; verify safe resume.
- Backup/restore smoke test.
- Load/soak tests for configured workload targets.
- Production profile configuration/security checks if shipped.

### Exit criteria

- F-14 resolved if production Temporal is delivered.
- Local profile remains usable without cloud accounts.
- Operational runbooks are tested, not just written.

## 29. Phase 9 — Evaluation, observability and quality engineering

**Goal:** measure the quality and reliability of agent outputs rather than trusting self-reported model scores.

### Scope

- Golden topic/series/episode datasets with expected requirements.
- Evaluators for research coverage, citation validity, factual support, episode distinctness, script quality, narration duration, visual brief completeness and asset validity.
- Independent model/provider evaluators where hardware allows; otherwise use deterministic and human-labelled evaluation alongside the shared local model.
- Regression tests for prompts, models and tool changes.
- Structured logs, metrics, traces and per-agent/per-model usage metrics.
- Local-first telemetry; external tracing disabled unless explicitly enabled.
- Render benchmark suite and reproducibility metadata.
- Human reviewer feedback captured as structured evaluation data with consent and local retention settings.

### Required tests

- Golden-set regression suite.
- Evaluator calibration against human-labelled samples.
- Load/soak tests and resource profile benchmarks.
- Workflow success, failure, retry, latency and cost/resource dashboards.
- Verify telemetry does not leak secrets or raw private source content by default.

### Exit criteria

- F-18 resolved.
- Baseline quality metrics documented and repeatable.
- No claim of objective model quality without measured evaluation evidence.

## 30. Phase 10 — Professional product UI, documentation, onboarding and release

**Goal:** turn the functional platform into a coherent, discoverable product that another developer can clone and run on Linux or Windows.

### UI completion

- Complete React/TypeScript dashboard and design system.
- Refine project creation, research library, series workspace, episode workspace, agent activity, artifact viewer, preview and settings.
- Responsive layouts, accessibility, loading/empty/error states and meaningful user feedback.
- Add visual identity/brand settings without hardcoding a channel name or sample topic.
- Add user-selectable themes only if they improve usability and are tested.
- Remove the old HTML dashboard only after functional parity and migration verification.

### Documentation completion

Create/maintain:

- `README.md` — concise product overview, capability matrix, screenshots, supported OS, quick start, demo link, architecture link and limitations.
- `docs/getting-started/linux.md`
- `docs/getting-started/windows.md`
- `docs/getting-started/configuration.md`
- `docs/user-guide/creating-a-series.md`
- `docs/user-guide/research-sources.md`
- `docs/user-guide/customization.md`
- `docs/user-guide/managing-episodes.md`
- `docs/user-guide/reviewing-production.md`
- `docs/architecture/system-overview.md`
- `docs/architecture/agent-orchestration.md`
- `docs/architecture/artifact-contracts.md`
- `docs/architecture/rendering-adapters.md`
- `docs/security/security-model.md`
- `docs/troubleshooting/linux.md`
- `docs/troubleshooting/windows.md`
- `docs/demo/DEMO_PRODUCTION_PLAN.md`

The exact directory names may be adapted to the existing repository structure, but every topic must be covered and links must resolve.

### Demo/video reference

- Produce a real product walkthrough showing clone/setup, first launch, source input, custom options, series planning, episode agent workflow, storyboard/assets, preview and handoff.
- Record separate installation walkthroughs or chapters for Linux and Windows.
- Host the finished demo on a chosen public video platform or attach an appropriate release asset; add its real URL and a thumbnail to README/docs.
- Do not insert a fake YouTube URL, placeholder video ID, or claim a recording exists before it is produced.
- Do not put large raw production video files in the normal source tree. Use a release asset or external video host and keep lightweight screenshots/GIF previews in the repository.

### Cross-platform release requirements

- Verify setup/start/stop/doctor scripts on supported Linux and Windows environments.
- Provide clean-clone onboarding and test it from a fresh machine or isolated CI runner.
- Document optional renderer dependencies and model requirements.
- Provide a `doctor` diagnostic report with no secrets.
- Provide versioned release notes and known limitations.
- Choose and document a repository license only after owner decision; do not invent a license.

### Required tests

- Full browser end-to-end flows.
- Responsive UI checks and accessibility checks.
- Fresh Linux install and start smoke test.
- Fresh Windows install/start smoke test (or explicitly documented limitation if a dependency cannot be CI-tested).
- Ollama unavailable/running/no-model/missing-model/custom-server scenarios.
- Renderer missing/available scenarios.
- Documentation link checker.
- Full CI/security/build/migration suite.

### Exit criteria

- F-15 resolved with actual React/TypeScript implementation and E2E evidence.
- README/demo links point to real assets.
- Clean clone-to-browser path works on both supported operating systems.
- Release candidate reviewed and explicitly approved by the owner.

---

# PART VIII — REPOSITORY ORGANIZATION, ENGINEERING QUALITY AND RELEASE GOVERNANCE

## 31. Target repository organization

Use this as a logical target, not an instruction to blindly move all current files. Preserve existing package layout where it is already sound.

```text
creatoros-agentic-youtube-factory/
├── README.md
├── LICENSE                         # only after owner chooses a license
├── CONTRIBUTING.md
├── SECURITY.md
├── CODE_OF_CONDUCT.md
├── pyproject.toml
├── uv.lock
├── compose.yaml
├── Dockerfile
├── .env.example
├── .github/
│   ├── workflows/
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── CODEOWNERS
├── app/                             # existing Python backend; evolve incrementally
│   ├── api/
│   ├── agents/
│   ├── workflows/
│   ├── activities/
│   ├── services/
│   ├── research/
│   ├── artifacts/
│   ├── renderers/
│   ├── sandbox/
│   ├── media/
│   └── schemas/
├── frontend/                        # React + TypeScript app
├── migrations/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── workflow/
│   ├── security/
│   ├── e2e/
│   └── evals/
├── scripts/
│   ├── setup-linux.sh
│   ├── start-linux.sh
│   ├── stop-linux.sh
│   ├── doctor-linux.sh
│   ├── setup-windows.ps1
│   ├── start-windows.ps1
│   ├── stop-windows.ps1
│   └── doctor-windows.ps1
├── docs/
│   ├── getting-started/
│   ├── user-guide/
│   ├── architecture/
│   ├── security/
│   ├── production/
│   ├── troubleshooting/
│   └── demo/
├── examples/
│   ├── sample-series/
│   ├── sample-episode/
│   └── style-presets/
├── assets/                          # lightweight screenshots/diagrams only
└── workspace/                       # ignored local generated data, never committed
```

## 32. Code quality standards

- Python: type hints for public functions, explicit models, Ruff, Mypy, Pytest, meaningful exceptions and structured logging.
- Frontend: TypeScript strict mode, reusable components, typed API client, lint/format, unit/component tests and Playwright E2E.
- API: explicit request/response schemas, API versioning, predictable status codes and error models.
- Agent code: typed input/output contracts, bounded loops, tool allowlists, per-role instructions and deterministic fallback behavior.
- Workflow code: durable state, idempotency, bounded retries and replay-safe workflow definitions.
- Database: explicit Alembic migrations, indexes/constraints, transaction boundaries and data retention policy.
- Rendering: adapter contracts, capability checks, reproducible inputs and clear failure reports.
- Documentation: examples must match current CLI/API/UI; no stale commands or invented capabilities.
- Comments: explain non-obvious engineering decisions, invariants and safety constraints. Do not write marketing claims in code comments.

## 33. CI/CD expectations

CI is mandatory on every PR: lint, typecheck, unit/integration tests, migration smoke tests, dependency and secret scans, Docker build and image scan, and frontend build/test after the frontend is introduced. Add platform script checks and Playwright E2E in the appropriate phases.

CD/deployment is separate. Do not claim that CI automatically deploys the application unless an actual deployment workflow exists and has been tested. Local release packaging and GitHub Releases may be added in Phase 10 after approval.

## 34. Branching, commits and PR naming

Suggested branches after Phase 0 is owner-approved:

- `feature/creatoros-phase-01-security`
- `feature/creatoros-phase-02-domain-workflows`
- `feature/creatoros-phase-03-research-evidence`
- `feature/creatoros-phase-04-agents-mvp-ui`
- `feature/creatoros-phase-05-visual-asset-engineering`
- `feature/creatoros-phase-06-artifact-handoff`
- `feature/creatoros-phase-07-access-controls`
- `feature/creatoros-phase-08-operations-resilience`
- `feature/creatoros-phase-09-evaluation-observability`
- `feature/creatoros-phase-10-product-release`

Branch from the latest owner-approved `main`. Do not create a branch from a stale base. If the owner deliberately chooses stacked PRs, state the base branch and merge order explicitly before proceeding.

Commit messages should describe the engineering change, e.g. `feat(research): add source provenance contracts`, `fix(security): reject private redirect targets`, `test(workflows): cover episode resume after worker restart`, `docs(release): add Windows quickstart`.

## 35. Phase completion report template

At each phase end, report:

1. Phase objective and delivered scope.
2. Branch name, exact head SHA and PR URL.
3. Files/modules changed and notable architecture decisions.
4. Database migrations and backward-compatibility impact.
5. Tests run (exact commands), counts, coverage and skipped tests with reasons.
6. Security scan results and threat-model changes.
7. CI run URL and per-job conclusion.
8. Manual verification evidence (screenshots, sample artifacts, render details).
9. Known limitations, unresolved audit IDs and risks.
10. Explicit statement: `main` not merged/unchanged unless owner separately approved a merge.
11. Recommended next step, without starting the next phase automatically.

---

# PART IX — END-TO-END ACCEPTANCE SCENARIO

## 36. The release is not complete until this scenario works

Use a fresh clone on Linux and Windows. No pre-existing local database/workspace may be required.

1. User clones the GitHub repository.
2. User runs the platform-specific setup command.
3. CreatorOS doctor checks dependencies and reports readiness.
4. User starts CreatorOS and opens the local browser UI.
5. User configures their Ollama URL and refreshes models. The UI correctly distinguishes unavailable server, stopped service, empty model list, missing selected model and ready model.
6. User creates a series with a topic and chooses 10 episodes (also verify a different count such as 3).
7. User adds website references, a PDF and a YouTube reference URL where accessible, plus a free-form style description.
8. User selects audience, language, narration style, duration, visual style, brand settings, renderer preferences and approval gates.
9. Series Planner produces a distinct, coherent episode plan with a reviewable rationale and source coverage.
10. User approves the series plan.
11. Episode child workflows execute independently. The UI shows each agent/stage, status, model route, progress and current artifacts.
12. User opens an episode and reviews research, citations, content, script, storyboard and visual assets.
13. User revises/approves a stage; only dependent downstream stages rerun.
14. Visual Strategist produces scene specifications with meaningful composition/camera/motion choices, not only generic text slides.
15. Asset Engineer generates versioned assets/code; unsafe code cannot execute outside the sandbox.
16. CreatorOS renders through the selected available adapter or exports a renderer-independent production package.
17. QA checks the actual media and returns a report with time/frame-specific findings.
18. User can retry one failed episode without restarting successful episodes.
19. User exports a portable production package containing a valid manifest and source/artifact lineage.
20. Public publishing remains disabled unless the user separately configures it and explicitly approves the operation.
21. All configuration and episode states survive application/worker restart.
22. README and docs explain the same workflow, supported limits, dependencies and troubleshooting steps.

## 37. Definition of done

CreatorOS is considered ready for a public v1 release only when:

- The end-to-end scenario above passes on supported Linux and Windows environments.
- All phase gates are signed off by the repository owner.
- CI is green on the release candidate.
- No unresolved critical/high security issues remain.
- Every audit finding is resolved with evidence or explicitly documented as a known limitation with an owner decision.
- Real screenshots and a real demo video are included/referenced.
- No false claims are made about autonomous video quality, model capability or deployment support.
- The clone-to-browser experience is documented and reproducible.

---

# PART X — FINAL MASTER PROMPT TO THE CODING AGENT

You are the senior engineering agent responsible for implementing CreatorOS in the repository `Pkiran2727/creatoros-agentic-youtube-factory`.

Read this entire document before acting. Treat it as the product and engineering acceptance specification. Start with read-only repository reconnaissance. Verify exact `main`, feature-branch, PR and CI state from GitHub; do not assume the baseline in this document is still current if the repository has changed since 16 December 2026. Produce a concise gap analysis first.

Then reconcile Phase 0 documentation on `feature/creatoros-phase-00-foundation` only. Keep runtime behavior unchanged. Add the canonical checked-in execution plan, correct the Phase 0 closure report to the latest verified SHA and successful CI run, fix missing/stale documentation references, and rerun the complete CI suite. Update PR #1; do not merge it. Wait for explicit owner approval of Phase 0 before Phase 1.

After Phase 0 is owner-approved and merged, implement Phases 1–10 strictly in order, each on its own feature branch and PR from the latest approved `main`. Do not start the next phase until the owner accepts the current phase. Never merge, deploy, publish a release, expose a local service publicly, or enable unattended publishing without explicit owner approval.

Preserve and incrementally improve the existing FastAPI, Temporal, LangGraph, Ollama, PostgreSQL/Alembic, SearXNG, narration, FFmpeg, current slide renderer and optional YouTube publishing integration. Build a React + TypeScript web interface. Make Ollama a first-class local provider with dynamic model discovery and role-based model routing. Support configurable series and episode settings, NotebookLM-inspired source-library ingestion, evidence provenance, per-episode independent child workflows, specialist agents, structured script/storyboard/asset/production-manifest contracts, scene-level visual strategy, reusable renderer adapters, safe isolated code execution, preview, QA and external pipeline handoff.

Do not regenerate the whole renderer for every video. Reuse a stable production engine and generate only episode-specific scripts, storyboards, assets, code and configuration. Preserve the existing renderer as a fallback while introducing adapters for Manim, Blender and FFmpeg; evaluate Remotion as optional only after a separate compatibility/licensing/performance check. Support both export/handoff and rendering inside CreatorOS as selectable modes. Keep Hugging Face optional; GitHub is the source of truth and local web app is the primary product mode.

Provide Linux and Windows setup/start/stop/doctor experiences. Ensure Docker-to-host Ollama connectivity is correctly configured for each OS, keep services bound to localhost by default, and never instruct users to expose Ollama publicly. Make all user customizations persist as versioned project configuration, with per-episode overrides.

Use typed contracts between agents. Treat source content as untrusted. Apply SSRF and prompt-injection defenses. Do not execute generated code in trusted processes. Keep human approval before publishing. Test every failure state, retry, resume, cancellation and platform-specific installation path.

At the end of each phase, stop and provide the phase completion report defined in this document. Include exact commits, PR, CI, test and security evidence. Do not claim a feature is complete merely because its files exist. If a requirement cannot be completed safely in its phase, explain the blocker, leave it explicitly open in the audit tracker, and do not mark it resolved.

**Do not start by rewriting the whole repository. Inspect, map, plan, implement incrementally, prove with tests, document, and stop at every owner approval gate.**
