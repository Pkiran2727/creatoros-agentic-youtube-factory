# Security Policy

## Supported Scope

CreatorOS (`youtube-ai-content-factory`) is currently in **local-first starter / hardening development**. Do not expose the local development Compose stack, Ollama (`11434`), Temporal (`7233`/`8233`), or SearXNG (`8088`) to untrusted networks or the public internet.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities, exposed credentials, SSRF/injection bypasses, or privilege escalation bugs.

Instead:
1. Use GitHub's **Private Vulnerability Reporting** (Security Advisories) if enabled on the repository, or contact the maintainer (`@Pkiran2727`) privately.
2. Include a clear description, affected file/endpoint, reproduction steps, and potential impact.

## Secret Hygiene

- Never commit `.env`, `searxng/settings.yml`, `secrets/youtube_client_secret.json`, or `data/credentials/youtube_token.json`.
- If any secret is accidentally committed, rotate/revoke it immediately before scrubbing history.
