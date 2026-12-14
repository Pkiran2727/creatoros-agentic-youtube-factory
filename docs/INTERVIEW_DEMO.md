# Interview demonstration plan

Use the system to demonstrate engineering decisions, not a slide deck full of agent names.

## Demo 1 — Normal path

1. Submit `LangChain Tool Calling` as the topic.
2. Show the ten-episode curriculum and audit report.
3. Open an episode research pack and show source IDs/URLs.
4. Show the content/script graph audit summaries, bounded revision counts and purpose-level LLM usage metrics.
5. Show generated MP4, captions, thumbnail, FFprobe report and sampled VLM frame checks.
6. Stop at `AWAITING_HUMAN_APPROVAL`; explain that publishing is gated.

## Demo 2 — Durable workflow recovery

1. Start a new episode.
2. Wait until research/content or rendering is running.
3. Restart the worker container: `docker compose restart worker`.
4. Show that Temporal reassigns pending work and workflow history remains available.
5. Explain which completed activities are replayed from Temporal history and which in-flight activities may retry.

Do not claim an in-flight LLM activity is guaranteed exactly-once. If the worker dies before Temporal records completion, the activity can be retried. Add an artifact fingerprint/idempotency cache before making stronger exactly-once claims.

## Demo 3 — Human-in-the-loop voice

1. Create a series in `manual` narration mode.
2. Let episode workflow reach `AWAITING_MANUAL_VOICEOVER`.
3. Read the approved script from the episode endpoint.
4. Upload WAV from the dashboard.
5. Show the workflow signal and automatic continuation to rendering.

## Demo 4 — Failure isolation

1. Stop Ollama and submit a small test topic; show health degradation and bounded retry/failure status.
2. Restore Ollama and retry only the failed stage/episode.
3. Break a Piper model path; show renderer failure rather than generating an empty file.
4. Corrupt a rendered media file and show FFprobe/VLM QA rejection.

## Demo 5 — Side-effect safety

1. Show an episode in `AWAITING_HUMAN_APPROVAL`.
2. Attempt approval without OAuth credentials; show that the system refuses publishing.
3. Configure YouTube OAuth in a test channel.
4. Approve one private scheduled upload and show its YouTube ID and publish timestamp.
5. Explain the `PUBLISH_RESULT_UNKNOWN` state and why external upload is not blindly retried.

## Metrics to capture for an engineering case study

- End-to-end time per episode and per agent stage.
- Prompt and completion tokens, model duration and peak RAM/swap.
- Research source retrieval success and unsupported-claim rate.
- Content/script audit pass rate and average revisions.
- Python code syntax pass rate (not runtime pass rate in this starter).
- Video QA pass rate, frame failures, subtitle review issues.
- Worker restart recovery time and number of regenerated stages.
- Human review edits per video.
- Cost per episode (zero model API spend for Ollama, but include electricity/hardware and upstream API usage if added).

A strong interview story includes the test dataset, before/after results, architecture trade-offs and known limitations. Do not report made-up throughput or accuracy numbers.
