# Development Workflow

## Branching

- Keep `main` releasable.
- Create focused branches using `feat/`, `fix/`, `docs/`, or `chore/`.
- Use pull requests for changes; avoid direct commits to `main` for application work.

## Pull request requirements

Every pull request should include:
- problem and user impact,
- scope and non-goals,
- implementation summary,
- test evidence,
- security/privacy implications,
- screenshots or a short recording for user-facing changes where practical.

Do not claim a check passed unless its GitHub Actions run is green. Do not merge with failing required checks or unresolved critical security findings.

## Local backend checks

```bash
cd backend
python -m pip install -e ".[dev]"
ruff format --check .
ruff check .
pytest
```

## Data handling

- Use synthetic data in development, tests, screenshots, and demos unless explicit consent and an approved process permit pilot data.
- Never commit credentials, API keys, private documents, customer financial records, or production exports.
- Keep secrets in GitHub Actions secrets or the selected deployment provider's secret manager.
- Treat logs as potentially sensitive; do not log raw transaction notes or document contents.

## Current implementation status

The initial FastAPI service exposes only `GET /healthz`. It has no authentication, database, ledger, document storage, or AI integration yet. Those capabilities must be implemented and tested in separate milestones.
