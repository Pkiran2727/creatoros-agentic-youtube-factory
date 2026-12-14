# Contributing to CreatorOS

## Development Setup

1. Copy/initialize local configuration without committing secrets:
   ```bash
   ./scripts/init_local.sh
   ```
2. Install Python dependencies reproducibly using `uv`:
   ```bash
   uv sync --frozen --extra dev
   ```
3. Run quality and security checks before opening a PR:
   ```bash
   make lint
   make typecheck
   make test
   make security
   ```

## Branch & Pull Request Workflow

- **Never push or commit directly to `main`.**
- Create a dedicated feature branch (e.g., `feature/creatoros-phase-XX-...`) and open a Pull Request.
- Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat(...)`, `fix(...)`, `chore(...)`, `test(...)`, `docs(...)`).
- Do not mix unrelated phase changes into one PR.

## Recommended GitHub Branch Protection (`main`)

Configure the following repository rules on `main` before accepting external or multi-developer contributions:

1. Require a pull request before merging (at least 1 approving review).
2. Require status checks to pass before merging (`lint-type-test`, `security`, `migration-smoke`, `docker-build-scan`).
3. Require branches to be up to date before merging.
4. Restrict / disable force pushes and branch deletions on `main`.
5. Enable secret scanning and push protection in GitHub repository security settings.
