# Known limitations before production use

This is an executable local-first starter, not a finished public SaaS platform.

1. **No arbitrary code execution:** generated Python examples are syntax-checked with AST/compile only. They are not run. Before adding execution, build a dedicated sandbox container/service with no network, non-root UID, read-only root FS, restricted tmpfs, no secrets, CPU/memory/PID limits and a hard timeout.
2. **Video production is slide-led:** it creates branded slides, code panels, narration, captions and MP4s. It does not yet create IDE screen recordings, animated visual explanations or per-word subtitle alignment. Manually review the final MP4.
3. **Manual narration timing:** a single WAV is aligned approximately across scenes by narration word count. It is not a forced-alignment engine.
4. **Local development Temporal:** Compose uses `temporal server start-dev` with a local persistent file. This is not an HA production Temporal cluster.
5. **SearXNG availability:** no paid search key is needed, but public upstream engines can rate-limit, block or change. Official reference URLs are a fallback. If no reliable sources are available, research fails closed.
6. **Qwen CPU throughput:** `qwen3.5:4b` can handle text and images but CPU latency will vary with the exact 11th-generation Intel SKU and context length. Benchmark one episode before starting a full ten-episode batch. 32 GB swap is not a substitute for physical RAM.
7. **Auditor independence:** writer and auditor are distinct roles/nodes but share the configured local model. Add model diversity and golden-set evaluation before treating the audit score as objective truth.
8. **Publishing ambiguity:** a network failure during YouTube upload can make the final result uncertain. The uploader will not automatically retry; inspect YouTube Studio for the per-episode marker before resolving `PUBLISH_RESULT_UNKNOWN`.
9. **No automatic analytics optimisation yet:** the data model and metrics endpoint capture local model and workflow status; a production YouTube analytics ingest and performance-based topic planner are future work.
10. **Migration discipline:** Alembic baseline is included. Future schema changes must be new migration revisions; do not edit an already-applied revision on a machine containing data.
11. **Operational security:** this runs on localhost. Do not expose the API, Temporal or Ollama to a network before adding TLS, robust user authentication, firewall rules and secret management.
12. **Human approval is intentional:** every video requires manual inspection and approval before scheduling. There is no unattended public auto-publishing default.
