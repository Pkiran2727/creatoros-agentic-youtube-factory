# Architecture Decision Records

## ADR-001 — Temporal + LangGraph rather than one framework for everything

**Decision:** Temporal manages durable jobs and long-running orchestration; LangGraph manages LLM reasoning and bounded stateful revision graphs.

**Reason:** A reasoning graph and a durable job engine solve different problems. Separating them makes restart recovery, scheduling and human waits explicit without losing the agent graph's routing logic.

## ADR-002 — One Qwen 3.5 4B model for text and vision

**Decision:** Default both model roles to `qwen3.5:4b`.

**Reason:** CPU-only system with 32 GB physical RAM. A shared multimodal model avoids holding separate text and vision models resident. The frame QA samples only a handful of images and is serialized with text generation.

**Trade-off:** A smaller model may miss subtle technical and visual errors. Audits are advisory quality gates, not a guarantee of correctness.

## ADR-003 — SearXNG keyless research

**Decision:** Run a local SearXNG container and do not require a paid search API key for the starter.

**Reason:** Fits the local-only constraint.

**Trade-off:** Depends on public upstream search engines, which may rate-limit or change. Preserve source URLs and permit caller-supplied official references.

## ADR-004 — Human approval before public YouTube scheduling

**Decision:** Every video must pass technical QA and receive explicit owner approval.

**Reason:** AI-generated scripts, narration and visuals can still contain errors. Publishing is a public external side effect.

## ADR-005 — No automatic execution of LLM-generated code

**Decision:** Static AST/compile check only in this starter.

**Reason:** The worker has access to local media and credentials; executing model-generated code inside it would be an unsafe trust boundary.

**Next:** Isolated code-runner with no network, non-root, resource limits and no secrets.

## ADR-006 — One concurrent worker activity by default

**Decision:** Temporal worker starts with `max_concurrent_activities=1` and Ollama gateway semaphore is one.

**Reason:** Avoid memory pressure and CPU contention on the specified workstation.

**Trade-off:** Ten-video generation is slower. Scale by benchmarking first, then separate task queues/model capacity instead of increasing concurrency blindly.

## ADR-007 — Ambiguous YouTube upload outcome is not automatically retried

**Decision:** Mark `PUBLISH_RESULT_UNKNOWN` if upload outcome cannot be confirmed.

**Reason:** An HTTP timeout may happen after YouTube accepted the upload. Blind retry risks duplicate public videos. Reconcile by marker in YouTube Studio first.
